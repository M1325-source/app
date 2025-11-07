import requests
import sys
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import io

# Use the public endpoint
BASE_URL = "https://visionvoice-ai.preview.emergentagent.com/api"

class VisionVoiceAPITester:
    def __init__(self):
        self.base_url = BASE_URL
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.file_id = None

    def log_result(self, test_name, passed, message=""):
        """Log test result"""
        self.tests_run += 1
        if passed:
            self.tests_passed += 1
            status = "✅ PASS"
        else:
            status = "❌ FAIL"
        
        result = f"{status} - {test_name}"
        if message:
            result += f": {message}"
        
        print(result)
        self.test_results.append({
            "test": test_name,
            "passed": passed,
            "message": message
        })
        return passed

    def test_root_endpoint(self):
        """Test GET /api/"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=10)
            passed = response.status_code == 200 and "VisionVoice" in response.json().get("message", "")
            return self.log_result(
                "Root Endpoint",
                passed,
                f"Status: {response.status_code}, Response: {response.json()}"
            )
        except Exception as e:
            return self.log_result("Root Endpoint", False, str(e))

    def test_languages_endpoint(self):
        """Test GET /api/languages"""
        try:
            response = requests.get(f"{self.base_url}/languages", timeout=10)
            if response.status_code != 200:
                return self.log_result("Languages Endpoint", False, f"Status: {response.status_code}")
            
            languages = response.json()
            
            # Check if it's a list
            if not isinstance(languages, list):
                return self.log_result("Languages Endpoint", False, "Response is not a list")
            
            # Check if auto-detect is present
            has_auto = any(lang.get("code") == "auto" for lang in languages)
            
            # Check if we have at least 10 languages (13 expected)
            has_enough = len(languages) >= 10
            
            passed = has_auto and has_enough
            return self.log_result(
                "Languages Endpoint",
                passed,
                f"Found {len(languages)} languages, auto-detect: {has_auto}"
            )
        except Exception as e:
            return self.log_result("Languages Endpoint", False, str(e))

    def test_voices_endpoint(self):
        """Test GET /api/voices"""
        try:
            response = requests.get(f"{self.base_url}/voices", timeout=10)
            if response.status_code != 200:
                return self.log_result("Voices Endpoint", False, f"Status: {response.status_code}")
            
            voices = response.json()
            
            # Check if it's a list
            if not isinstance(voices, list):
                return self.log_result("Voices Endpoint", False, "Response is not a list")
            
            # Check if we have 9 voices
            has_nine = len(voices) == 9
            
            # Check if each voice has required fields
            all_valid = all(
                "id" in voice and "name" in voice and "description" in voice
                for voice in voices
            )
            
            passed = has_nine and all_valid
            return self.log_result(
                "Voices Endpoint",
                passed,
                f"Found {len(voices)} voices, all valid: {all_valid}"
            )
        except Exception as e:
            return self.log_result("Voices Endpoint", False, str(e))

    def create_test_image(self):
        """Create a simple test image with text"""
        try:
            # Create a white image with black text
            img = Image.new('RGB', (400, 200), color='white')
            draw = ImageDraw.Draw(img)
            
            # Use default font
            text = "Hello World\nThis is a test image\nfor VisionVoice OCR"
            
            # Draw text
            draw.text((20, 50), text, fill='black')
            
            # Save to bytes
            img_bytes = io.BytesIO()
            img.save(img_bytes, format='PNG')
            img_bytes.seek(0)
            
            return img_bytes
        except Exception as e:
            print(f"Error creating test image: {str(e)}")
            return None

    def test_upload_endpoint(self):
        """Test POST /api/upload"""
        try:
            # Create test image
            img_bytes = self.create_test_image()
            if not img_bytes:
                return self.log_result("Upload Endpoint", False, "Failed to create test image")
            
            files = {'file': ('test_image.png', img_bytes, 'image/png')}
            response = requests.post(f"{self.base_url}/upload", files=files, timeout=30)
            
            if response.status_code != 200:
                return self.log_result("Upload Endpoint", False, f"Status: {response.status_code}, Response: {response.text}")
            
            data = response.json()
            
            # Check if file_id is present
            if "file_id" not in data:
                return self.log_result("Upload Endpoint", False, "No file_id in response")
            
            self.file_id = data["file_id"]
            
            passed = True
            return self.log_result(
                "Upload Endpoint",
                passed,
                f"File uploaded successfully, file_id: {self.file_id}"
            )
        except Exception as e:
            return self.log_result("Upload Endpoint", False, str(e))

    def test_process_endpoint(self):
        """Test POST /api/process"""
        if not self.file_id:
            return self.log_result("Process Endpoint", False, "No file_id available (upload test failed)")
        
        try:
            # Prepare form data
            form_data = {
                'file_id': self.file_id,
                'source_lang': 'auto',
                'target_lang': 'en',
                'voice': 'alloy',
                'speed': '1.0'
            }
            
            response = requests.post(f"{self.base_url}/process", data=form_data, timeout=60)
            
            if response.status_code != 200:
                return self.log_result("Process Endpoint", False, f"Status: {response.status_code}, Response: {response.text}")
            
            data = response.json()
            
            # Check required fields
            required_fields = ['id', 'extracted_text', 'language_source', 'audio_url', 'confidence']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                return self.log_result("Process Endpoint", False, f"Missing fields: {missing_fields}")
            
            # Check if extracted text is not empty
            if not data['extracted_text'].strip():
                return self.log_result("Process Endpoint", False, "Extracted text is empty")
            
            passed = True
            return self.log_result(
                "Process Endpoint",
                passed,
                f"Processed successfully, extracted: '{data['extracted_text'][:50]}...', confidence: {data['confidence']}"
            )
        except Exception as e:
            return self.log_result("Process Endpoint", False, str(e))

    def test_audio_endpoint(self):
        """Test GET /api/audio/{file_id}"""
        if not self.file_id:
            return self.log_result("Audio Endpoint", False, "No file_id available (upload test failed)")
        
        try:
            response = requests.get(f"{self.base_url}/audio/{self.file_id}", timeout=30)
            
            if response.status_code != 200:
                return self.log_result("Audio Endpoint", False, f"Status: {response.status_code}")
            
            # Check if content type is audio
            content_type = response.headers.get('content-type', '')
            is_audio = 'audio' in content_type.lower()
            
            # Check if content is not empty
            has_content = len(response.content) > 0
            
            passed = is_audio and has_content
            return self.log_result(
                "Audio Endpoint",
                passed,
                f"Content-Type: {content_type}, Size: {len(response.content)} bytes"
            )
        except Exception as e:
            return self.log_result("Audio Endpoint", False, str(e))

    def test_history_endpoint(self):
        """Test GET /api/history"""
        try:
            response = requests.get(f"{self.base_url}/history", timeout=10)
            
            if response.status_code != 200:
                return self.log_result("History Endpoint", False, f"Status: {response.status_code}")
            
            history = response.json()
            
            # Check if it's a list
            if not isinstance(history, list):
                return self.log_result("History Endpoint", False, "Response is not a list")
            
            passed = True
            return self.log_result(
                "History Endpoint",
                passed,
                f"Found {len(history)} documents in history"
            )
        except Exception as e:
            return self.log_result("History Endpoint", False, str(e))

    def run_all_tests(self):
        """Run all tests in sequence"""
        print("=" * 60)
        print("VisionVoice API Testing")
        print(f"Base URL: {self.base_url}")
        print("=" * 60)
        print()
        
        # Test basic endpoints
        print("Testing Basic Endpoints...")
        self.test_root_endpoint()
        self.test_languages_endpoint()
        self.test_voices_endpoint()
        print()
        
        # Test upload and processing workflow
        print("Testing Upload & Processing Workflow...")
        self.test_upload_endpoint()
        self.test_process_endpoint()
        self.test_audio_endpoint()
        print()
        
        # Test history
        print("Testing History...")
        self.test_history_endpoint()
        print()
        
        # Print summary
        print("=" * 60)
        print(f"Tests Passed: {self.tests_passed}/{self.tests_run}")
        success_rate = (self.tests_passed / self.tests_run * 100) if self.tests_run > 0 else 0
        print(f"Success Rate: {success_rate:.1f}%")
        print("=" * 60)
        
        return self.tests_passed == self.tests_run

def main():
    tester = VisionVoiceAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
