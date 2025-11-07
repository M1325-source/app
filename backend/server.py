from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import pytesseract
from PIL import Image
import io
from deep_translator import GoogleTranslator
from emergentintegrations.llm.openai import OpenAITextToSpeech
import asyncio
import re

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Set Tesseract data path
os.environ['TESSDATA_PREFIX'] = os.environ.get('TESSDATA_PREFIX', '/usr/share/tesseract-ocr/5/tessdata')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create directories for file storage
UPLOAD_DIR = ROOT_DIR / 'uploads'
AUDIO_DIR = ROOT_DIR / 'audio_files'
UPLOAD_DIR.mkdir(exist_ok=True)
AUDIO_DIR.mkdir(exist_ok=True)

# Initialize TTS
tts = OpenAITextToSpeech(api_key=os.environ.get('EMERGENT_LLM_KEY'))

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class ProcessedDocument(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    original_filename: str
    extracted_text: str
    translated_text: Optional[str] = None
    language_source: str
    language_target: Optional[str] = None
    audio_path: Optional[str] = None
    ssml: Optional[str] = None
    confidence: float
    voice: str = "alloy"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class LanguageInfo(BaseModel):
    code: str
    name: str

class ProcessRequest(BaseModel):
    file_id: str
    source_lang: str = "auto"
    target_lang: Optional[str] = None
    voice: str = "alloy"
    speed: float = 1.0

# Language support
SUPPORTED_LANGUAGES = [
    {"code": "auto", "name": "Auto Detect"},
    {"code": "en", "name": "English"},
    {"code": "es", "name": "Spanish"},
    {"code": "fr", "name": "French"},
    {"code": "de", "name": "German"},
    {"code": "hi", "name": "Hindi"},
    {"code": "ar", "name": "Arabic"},
    {"code": "zh-CN", "name": "Chinese (Simplified)"},
    {"code": "ja", "name": "Japanese"},
    {"code": "ko", "name": "Korean"},
    {"code": "pt", "name": "Portuguese"},
    {"code": "ru", "name": "Russian"},
    {"code": "it", "name": "Italian"},
]

VOICES = [
    {"id": "alloy", "name": "Alloy", "description": "Neutral, balanced"},
    {"id": "ash", "name": "Ash", "description": "Clear, articulate"},
    {"id": "coral", "name": "Coral", "description": "Warm, friendly"},
    {"id": "echo", "name": "Echo", "description": "Smooth, calm"},
    {"id": "fable", "name": "Fable", "description": "Expressive, storytelling"},
    {"id": "nova", "name": "Nova", "description": "Energetic, upbeat"},
    {"id": "onyx", "name": "Onyx", "description": "Deep, authoritative"},
    {"id": "sage", "name": "Sage", "description": "Wise, measured"},
    {"id": "shimmer", "name": "Shimmer", "description": "Bright, cheerful"},
]

def strip_exif_data(image: Image.Image) -> Image.Image:
    """Remove EXIF metadata from image for privacy"""
    data = list(image.getdata())
    image_without_exif = Image.new(image.mode, image.size)
    image_without_exif.putdata(data)
    return image_without_exif

def detect_language(text: str) -> str:
    """Simple language detection based on character sets"""
    if re.search(r'[\u0600-\u06FF]', text):
        return "ar"
    elif re.search(r'[\u4e00-\u9fff]', text):
        return "zh-CN"
    elif re.search(r'[\u0900-\u097F]', text):
        return "hi"
    elif re.search(r'[\u3040-\u309f\u30a0-\u30ff]', text):
        return "ja"
    elif re.search(r'[\uac00-\ud7af]', text):
        return "ko"
    else:
        return "en"

def generate_ssml(text: str) -> str:
    """Generate SSML markup for better TTS output"""
    # Split into paragraphs
    paragraphs = text.split('\n\n')
    ssml_parts = []
    
    for para in paragraphs:
        if para.strip():
            # Add pauses between paragraphs
            ssml_parts.append(f'<p>{para.strip()}</p>')
    
    ssml = '<speak>' + '<break time="0.5s"/>'.join(ssml_parts) + '</speak>'
    return ssml

def clean_text(text: str) -> str:
    """Clean and normalize OCR output"""
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    # Fix common OCR errors
    text = text.replace('|', 'I')
    text = text.replace('0', 'O') if text.count('0') < text.count('O') / 2 else text
    return text.strip()

@api_router.get("/")
async def root():
    return {"message": "VisionVoice API", "version": "1.0.0"}

@api_router.get("/languages", response_model=List[LanguageInfo])
async def get_languages():
    return SUPPORTED_LANGUAGES

@api_router.get("/voices")
async def get_voices():
    return VOICES

@api_router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload an image or PDF file"""
    try:
        # Validate file type
        if not file.content_type or not file.content_type.startswith(('image/', 'application/pdf')):
            raise HTTPException(status_code=400, detail="Only image and PDF files are supported")
        
        # Generate unique file ID
        file_id = str(uuid.uuid4())
        file_extension = Path(file.filename).suffix
        file_path = UPLOAD_DIR / f"{file_id}{file_extension}"
        
        # Save file
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        return {
            "file_id": file_id,
            "filename": file.filename,
            "content_type": file.content_type,
            "size": len(content)
        }
    except Exception as e:
        logging.error(f"Upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/process")
async def process_document(
    file_id: str = Form(...),
    source_lang: str = Form("auto"),
    target_lang: Optional[str] = Form(None),
    voice: str = Form("alloy"),
    speed: float = Form(1.0)
):
    """Process uploaded file: OCR, translate, and generate audio"""
    try:
        # Find uploaded file
        file_path = None
        for ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.pdf']:
            potential_path = UPLOAD_DIR / f"{file_id}{ext}"
            if potential_path.exists():
                file_path = potential_path
                break
        
        if not file_path:
            raise HTTPException(status_code=404, detail="File not found")
        
        # Perform OCR
        logging.info(f"Processing file: {file_path}")
        
        if file_path.suffix.lower() == '.pdf':
            # For PDF, we'll use simple image extraction (first page only for MVP)
            raise HTTPException(status_code=400, detail="PDF processing requires additional setup. Please use image files.")
        else:
            # Process image
            image = Image.open(file_path)
            # Strip EXIF data for privacy
            image = strip_exif_data(image)
            
            # Perform OCR
            # Map language codes to Tesseract language codes
            lang_map = {
                'en': 'eng',
                'es': 'spa',
                'fr': 'fra',
                'de': 'deu',
                'hi': 'hin',
                'ar': 'ara'
            }
            
            if source_lang == "auto":
                extracted_text = pytesseract.image_to_string(image, lang='eng')
                detected_lang = detect_language(extracted_text)
            else:
                tess_lang = lang_map.get(source_lang[:2], 'eng')
                extracted_text = pytesseract.image_to_string(image, lang=tess_lang)
                detected_lang = source_lang
        
        # Clean the extracted text
        extracted_text = clean_text(extracted_text)
        
        if not extracted_text.strip():
            raise HTTPException(status_code=400, detail="No text could be extracted from the image")
        
        # Calculate confidence (simple heuristic)
        confidence = min(0.95, 0.7 + (len(extracted_text.split()) / 100))
        
        # Translation
        translated_text = None
        if target_lang and target_lang != detected_lang:
            try:
                translator = GoogleTranslator(source=detected_lang, target=target_lang)
                # Handle long text by chunking
                max_length = 4000
                if len(extracted_text) > max_length:
                    chunks = [extracted_text[i:i+max_length] for i in range(0, len(extracted_text), max_length)]
                    translated_chunks = [translator.translate(chunk) for chunk in chunks]
                    translated_text = ' '.join(translated_chunks)
                else:
                    translated_text = translator.translate(extracted_text)
            except Exception as e:
                logging.warning(f"Translation error: {str(e)}")
                translated_text = extracted_text
        else:
            translated_text = extracted_text
        
        # Generate SSML
        ssml = generate_ssml(translated_text)
        
        # Generate audio using OpenAI TTS
        text_for_audio = translated_text if translated_text else extracted_text
        
        # Split text if too long (OpenAI limit is 4096 chars)
        max_tts_length = 4000
        audio_chunks = []
        
        if len(text_for_audio) > max_tts_length:
            # Split by sentences
            sentences = re.split(r'(?<=[.!?])\s+', text_for_audio)
            current_chunk = ""
            
            for sentence in sentences:
                if len(current_chunk) + len(sentence) < max_tts_length:
                    current_chunk += sentence + " "
                else:
                    if current_chunk:
                        audio_chunks.append(current_chunk.strip())
                    current_chunk = sentence + " "
            
            if current_chunk:
                audio_chunks.append(current_chunk.strip())
        else:
            audio_chunks = [text_for_audio]
        
        # Generate audio for each chunk
        audio_parts = []
        for chunk in audio_chunks:
            audio_bytes = await tts.generate_speech(
                text=chunk,
                model="tts-1",
                voice=voice,
                speed=speed
            )
            audio_parts.append(audio_bytes)
        
        # Combine audio parts (simple concatenation for MP3)
        combined_audio = b''.join(audio_parts)
        
        # Save audio file
        audio_filename = f"{file_id}.mp3"
        audio_path = AUDIO_DIR / audio_filename
        with open(audio_path, "wb") as f:
            f.write(combined_audio)
        
        # Save to database
        doc = ProcessedDocument(
            id=file_id,
            original_filename=file_path.name,
            extracted_text=extracted_text,
            translated_text=translated_text,
            language_source=detected_lang,
            language_target=target_lang,
            audio_path=audio_filename,
            ssml=ssml,
            confidence=confidence,
            voice=voice
        )
        
        doc_dict = doc.model_dump()
        doc_dict['created_at'] = doc_dict['created_at'].isoformat()
        await db.documents.insert_one(doc_dict)
        
        return {
            "id": file_id,
            "extracted_text": extracted_text,
            "translated_text": translated_text,
            "language_source": detected_lang,
            "language_target": target_lang,
            "audio_url": f"/api/audio/{file_id}",
            "ssml": ssml,
            "confidence": confidence,
            "voice": voice
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

@api_router.get("/audio/{file_id}")
async def get_audio(file_id: str):
    """Download generated audio file"""
    audio_path = AUDIO_DIR / f"{file_id}.mp3"
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")
    
    return FileResponse(
        audio_path,
        media_type="audio/mpeg",
        filename=f"visionvoice_{file_id}.mp3"
    )

@api_router.get("/history", response_model=List[ProcessedDocument])
async def get_history():
    """Get processing history"""
    docs = await db.documents.find({}, {"_id": 0}).sort("created_at", -1).limit(50).to_list(50)
    
    for doc in docs:
        if isinstance(doc.get('created_at'), str):
            doc['created_at'] = datetime.fromisoformat(doc['created_at'])
    
    return docs

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
