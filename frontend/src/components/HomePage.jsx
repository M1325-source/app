import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Upload, Volume2, Download, Languages, Eye, Mic, FileText, Sparkles, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { Progress } from '@/components/ui/progress';
import { toast } from 'sonner';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const HomePage = () => {
  const [file, setFile] = useState(null);
  const [filePreview, setFilePreview] = useState(null);
  const [languages, setLanguages] = useState([]);
  const [voices, setVoices] = useState([]);
  const [sourceLang, setSourceLang] = useState('auto');
  const [targetLang, setTargetLang] = useState('');
  const [voice, setVoice] = useState('alloy');
  const [speed, setSpeed] = useState(1.0);
  const [processing, setProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [result, setResult] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);
  const audioRef = useRef(null);

  useEffect(() => {
    fetchLanguages();
    fetchVoices();
  }, []);

  const fetchLanguages = async () => {
    try {
      const response = await axios.get(`${API}/languages`);
      setLanguages(response.data);
    } catch (error) {
      toast.error('Failed to load languages');
    }
  };

  const fetchVoices = async () => {
    try {
      const response = await axios.get(`${API}/voices`);
      setVoices(response.data);
    } catch (error) {
      toast.error('Failed to load voices');
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const droppedFile = e.dataTransfer.files[0];
    if (droppedFile && droppedFile.type.startsWith('image/')) {
      handleFileSelect(droppedFile);
    } else {
      toast.error('Please upload an image file');
    }
  };

  const handleFileSelect = (selectedFile) => {
    setFile(selectedFile);
    setResult(null);
    
    // Create preview
    const reader = new FileReader();
    reader.onload = (e) => {
      setFilePreview(e.target.result);
    };
    reader.readAsDataURL(selectedFile);
    
    toast.success('Image selected! Configure settings and click Process.');
  };

  const handleFileInputChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      handleFileSelect(selectedFile);
    }
  };

  const handleProcess = async () => {
    if (!file) {
      toast.error('Please select an image first');
      return;
    }

    if (!targetLang) {
      toast.error('Please select a target language');
      return;
    }

    setProcessing(true);
    setUploadProgress(10);

    try {
      // Step 1: Upload file
      const formData = new FormData();
      formData.append('file', file);

      const uploadResponse = await axios.post(`${API}/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          const progress = Math.round((progressEvent.loaded * 40) / progressEvent.total);
          setUploadProgress(10 + progress);
        },
      });

      const fileId = uploadResponse.data.file_id;
      setUploadProgress(60);
      toast.success('Image uploaded! Processing...');

      // Step 2: Process the file
      const processFormData = new FormData();
      processFormData.append('file_id', fileId);
      processFormData.append('source_lang', sourceLang);
      processFormData.append('target_lang', targetLang);
      processFormData.append('voice', voice);
      processFormData.append('speed', speed.toString());

      const processResponse = await axios.post(`${API}/process`, processFormData);
      setUploadProgress(100);
      
      setResult(processResponse.data);
      toast.success('Processing complete! Audio ready to play.');
    } catch (error) {
      console.error('Processing error:', error);
      toast.error(error.response?.data?.detail || 'Processing failed. Please try again.');
    } finally {
      setProcessing(false);
      setUploadProgress(0);
    }
  };

  const handleDownloadAudio = () => {
    if (result?.audio_url) {
      window.open(`${BACKEND_URL}${result.audio_url}`, '_blank');
      toast.success('Audio download started');
    }
  };

  const handleDownloadText = () => {
    if (result) {
      const text = `Original Text (${result.language_source}):\n${result.extracted_text}\n\n${result.translated_text ? `Translated Text (${result.language_target}):\n${result.translated_text}` : ''}`;
      const blob = new Blob([text], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'visionvoice_transcript.txt';
      a.click();
      toast.success('Text transcript downloaded');
    }
  };

  return (
    <div className="min-h-screen p-4 sm:p-6 lg:p-8">
      {/* Header */}
      <div className="max-w-7xl mx-auto mb-8 fade-in-up">
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-3 mb-4">
            <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-cyan-400 rounded-xl flex items-center justify-center shadow-lg">
              <Eye className="w-7 h-7 text-white" />
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold bg-gradient-to-r from-blue-600 via-cyan-500 to-blue-600 bg-clip-text text-transparent">
              VisionVoice
            </h1>
          </div>
          <p className="text-base sm:text-lg text-gray-600 max-w-2xl mx-auto">
            AI-powered accessibility assistant that transforms images into spoken words in any language
          </p>
        </div>

        {/* Features */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
          {[
            { icon: Eye, title: 'Smart OCR', desc: 'Extract text with 95%+ accuracy' },
            { icon: Languages, title: 'Multi-language', desc: 'Translate to 13+ languages' },
            { icon: Volume2, title: 'Natural Speech', desc: '9 premium AI voices' },
          ].map((feature, idx) => (
            <div
              key={idx}
              className="glass-effect rounded-2xl p-5 hover:shadow-xl transition-all duration-300 hover:-translate-y-1"
              style={{ animationDelay: `${idx * 100}ms` }}
            >
              <feature.icon className="w-8 h-8 text-blue-500 mb-3" />
              <h3 className="font-semibold text-gray-800 mb-1">{feature.title}</h3>
              <p className="text-sm text-gray-600">{feature.desc}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column - Upload & Settings */}
        <div className="space-y-6">
          {/* Upload Area */}
          <Card className="glass-effect border-2 border-white shadow-xl">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Upload className="w-5 h-5 text-blue-500" />
                Upload Image
              </CardTitle>
              <CardDescription>Drag & drop or click to select an image file</CardDescription>
            </CardHeader>
            <CardContent>
              <div
                data-testid="upload-dropzone"
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-3 border-dashed rounded-2xl p-8 text-center cursor-pointer transition-all duration-300 ${
                  isDragging
                    ? 'border-blue-500 bg-blue-50 scale-105'
                    : 'border-gray-300 hover:border-blue-400 hover:bg-blue-50/50'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  onChange={handleFileInputChange}
                  className="hidden"
                  data-testid="file-input"
                />
                {filePreview ? (
                  <div className="space-y-4">
                    <img
                      src={filePreview}
                      alt="Preview"
                      className="max-h-64 mx-auto rounded-xl shadow-lg object-contain"
                      data-testid="image-preview"
                    />
                    <p className="text-sm text-gray-600 font-medium">{file?.name}</p>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={(e) => {
                        e.stopPropagation();
                        setFile(null);
                        setFilePreview(null);
                        setResult(null);
                      }}
                      data-testid="change-image-btn"
                    >
                      Change Image
                    </Button>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <div className="w-20 h-20 mx-auto bg-gradient-to-br from-blue-400 to-cyan-300 rounded-full flex items-center justify-center shadow-lg">
                      <Upload className="w-10 h-10 text-white" />
                    </div>
                    <div>
                      <p className="text-lg font-medium text-gray-700 mb-1">
                        Drop your image here
                      </p>
                      <p className="text-sm text-gray-500">or click to browse</p>
                    </div>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Settings */}
          <Card className="glass-effect border-2 border-white shadow-xl">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-blue-500" />
                Processing Settings
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">
                  Source Language
                </label>
                <Select value={sourceLang} onValueChange={setSourceLang}>
                  <SelectTrigger data-testid="source-lang-select">
                    <SelectValue placeholder="Select source language" />
                  </SelectTrigger>
                  <SelectContent>
                    {languages.map((lang) => (
                      <SelectItem key={lang.code} value={lang.code}>
                        {lang.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">
                  Target Language *
                </label>
                <Select value={targetLang} onValueChange={setTargetLang}>
                  <SelectTrigger data-testid="target-lang-select">
                    <SelectValue placeholder="Select target language" />
                  </SelectTrigger>
                  <SelectContent>
                    {languages.filter(l => l.code !== 'auto').map((lang) => (
                      <SelectItem key={lang.code} value={lang.code}>
                        {lang.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">
                  Voice
                </label>
                <Select value={voice} onValueChange={setVoice}>
                  <SelectTrigger data-testid="voice-select">
                    <SelectValue placeholder="Select voice" />
                  </SelectTrigger>
                  <SelectContent>
                    {voices.map((v) => (
                      <SelectItem key={v.id} value={v.id}>
                        {v.name} - {v.description}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="text-sm font-medium text-gray-700 mb-2 block">
                  Speed: {speed}x
                </label>
                <input
                  type="range"
                  min="0.5"
                  max="2"
                  step="0.1"
                  value={speed}
                  onChange={(e) => setSpeed(parseFloat(e.target.value))}
                  className="w-full h-2 bg-blue-200 rounded-lg appearance-none cursor-pointer accent-blue-500"
                  data-testid="speed-slider"
                />
              </div>

              <Button
                onClick={handleProcess}
                disabled={!file || processing || !targetLang}
                className="w-full bg-gradient-to-r from-blue-500 to-cyan-400 hover:from-blue-600 hover:to-cyan-500 text-white font-semibold py-6 rounded-xl shadow-lg hover:shadow-xl transition-all duration-300"
                data-testid="process-btn"
              >
                {processing ? (
                  <>
                    <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                    Processing...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-5 h-5 mr-2" />
                    Process Image
                  </>
                )}
              </Button>

              {processing && (
                <div className="space-y-2">
                  <Progress value={uploadProgress} className="h-2" />
                  <p className="text-sm text-center text-gray-600">
                    {uploadProgress < 50 ? 'Uploading...' : uploadProgress < 80 ? 'Extracting text...' : 'Generating audio...'}
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right Column - Results */}
        <div className="space-y-6">
          {result ? (
            <>
              {/* Audio Player */}
              <Card className="glass-effect border-2 border-white shadow-xl">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Volume2 className="w-5 h-5 text-green-500" />
                    Audio Output
                  </CardTitle>
                  <CardDescription className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-green-500" />
                    Generated with {result.voice} voice
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="bg-gradient-to-br from-green-50 to-emerald-50 rounded-xl p-6 border border-green-200">
                    <audio
                      ref={audioRef}
                      controls
                      className="w-full"
                      src={`${BACKEND_URL}${result.audio_url}`}
                      data-testid="audio-player"
                    >
                      Your browser does not support audio playback.
                    </audio>
                  </div>
                  <div className="flex gap-3">
                    <Button
                      onClick={handleDownloadAudio}
                      variant="outline"
                      className="flex-1 hover:bg-green-50 hover:border-green-300 transition-colors"
                      data-testid="download-audio-btn"
                    >
                      <Download className="w-4 h-4 mr-2" />
                      Download Audio
                    </Button>
                    <Button
                      onClick={handleDownloadText}
                      variant="outline"
                      className="flex-1 hover:bg-blue-50 hover:border-blue-300 transition-colors"
                      data-testid="download-text-btn"
                    >
                      <FileText className="w-4 h-4 mr-2" />
                      Download Text
                    </Button>
                  </div>
                  <div className="text-sm text-gray-600 flex items-center gap-2">
                    <AlertCircle className="w-4 h-4" />
                    Confidence: {(result.confidence * 100).toFixed(1)}%
                  </div>
                </CardContent>
              </Card>

              {/* Extracted Text */}
              <Card className="glass-effect border-2 border-white shadow-xl">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <FileText className="w-5 h-5 text-blue-500" />
                    Extracted Text ({result.language_source})
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <Textarea
                    value={result.extracted_text}
                    readOnly
                    className="min-h-[150px] bg-white/50 font-mono text-sm"
                    data-testid="extracted-text"
                  />
                </CardContent>
              </Card>

              {/* Translated Text */}
              {result.translated_text && result.translated_text !== result.extracted_text && (
                <Card className="glass-effect border-2 border-white shadow-xl">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Languages className="w-5 h-5 text-purple-500" />
                      Translated Text ({result.language_target})
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <Textarea
                      value={result.translated_text}
                      readOnly
                      className="min-h-[150px] bg-white/50 font-mono text-sm"
                      data-testid="translated-text"
                    />
                  </CardContent>
                </Card>
              )}
            </>
          ) : (
            <Card className="glass-effect border-2 border-white shadow-xl h-full flex items-center justify-center">
              <CardContent className="text-center py-16">
                <div className="w-24 h-24 mx-auto mb-6 bg-gradient-to-br from-gray-200 to-gray-300 rounded-full flex items-center justify-center opacity-50">
                  <Mic className="w-12 h-12 text-gray-400" />
                </div>
                <p className="text-gray-500 text-lg">
                  Upload an image and click Process to see results
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      {/* Footer */}
      <div className="max-w-7xl mx-auto mt-12 text-center">
        <div className="glass-effect rounded-2xl p-6 inline-block">
          <p className="text-sm text-gray-600">
            <strong className="text-blue-600">Privacy First:</strong> All processing is secure. EXIF metadata is automatically removed.
          </p>
        </div>
      </div>
    </div>
  );
};

export default HomePage;
