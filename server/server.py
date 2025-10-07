# Import necessary Python modules
import os
import tempfile
import logging
import time
import uuid
import gc
from typing import Optional
from pathlib import Path

# Import FastAPI components
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Google's AI library for image transcription
import google.generativeai as genai

# Python Imaging Library for image processing
from PIL import Image

# For loading environment variables from .env file
from dotenv import load_dotenv

# Load environment variables from .env file FIRST
load_dotenv()

# Set up logging configuration
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get API key from environment variable
API_KEY = os.getenv("GOOGLE_AI_API_KEY")
logger.info(f"API key loaded: {bool(API_KEY)}")

# Configure Google AI if we have an API key
if API_KEY:
    try:
        genai.configure(api_key=API_KEY)
        model = genai.GenerativeModel('gemini-2.5-pro')
        logger.info("✅ Google AI configured successfully")
    except Exception as e:
        logger.error(f"❌ Failed to configure Google AI: {e}")
        model = None
else:
    logger.warning("⚠️ Google AI API key not found in environment variables - using mock mode")
    model = None

# Initialize FastAPI app
app = FastAPI(title="Image Transcription API", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Windows-safe temporary file handler
class WindowsSafeTempFile:
    """Windows-safe temporary file handler"""

    def __init__(self, suffix='.jpg'):
        self.suffix = suffix
        self.temp_file_path = None

    def __enter__(self):
        temp_dir = Path(tempfile.gettempdir())
        unique_name = f"transcribe_{uuid.uuid4().hex}{self.suffix}"
        self.temp_file_path = str(temp_dir / unique_name)
        logger.info(f"Created temp file: {self.temp_file_path}")
        return self.temp_file_path

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.temp_file_path and os.path.exists(self.temp_file_path):
            for attempt in range(3):
                try:
                    if attempt > 0:
                        time.sleep(0.1 * attempt)
                    os.remove(self.temp_file_path)
                    logger.info(f"✅ Cleaned up temp file: {self.temp_file_path}")
                    return
                except PermissionError as e:
                    logger.warning(f"Attempt {attempt + 1}: Could not remove {self.temp_file_path}: {e}")
                    if attempt == 2:
                        logger.error(f"⚠️ Deferred cleanup for: {self.temp_file_path}")
                except Exception as e:
                    logger.error(f"Unexpected cleanup error: {e}")
                    break


# Validate uploaded image files
def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded file"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
    file_ext = Path(file.filename).suffix.lower()

    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_ext}. Allowed: {', '.join(allowed_extensions)}"
        )


# Root endpoint
@app.get("/")
async def root():
    """Return basic API information"""
    return {
        "message": "🖼️ Image Transcription API",
        "version": "1.0.0",
        "status": "running",
        "google_ai_enabled": model is not None,
        "endpoints": {
            "transcribe": "/transcribe",
            "health": "/health",
            "docs": "/docs"
        }
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """Verify the API is working"""
    return {
        "status": "healthy",
        "google_ai_configured": model is not None,
        "temp_directory": tempfile.gettempdir(),
        "platform": os.name,
        "mode": "production" if model else "mock"
    }


# UNIFIED TRANSCRIPTION ENDPOINT - Now handles everything in one place!
@app.post("/transcribe")
async def transcribe_image(
        file: UploadFile = File(...),
        prompt: Optional[str] = "Extract all text from this image accurately. Preserve formatting and structure."
):
    """
    Transcribe text from uploaded image.
    This unified function handles file upload, validation, AI processing, and cleanup.
    """
    logger.info(f"📸 Processing: {file.filename}")

    # For cleanup in finally block
    pil_image = None

    try:
        # Step 1: Validate the uploaded file
        validate_image_file(file)

        # Step 2: Read file content into memory
        file_content = await file.read()
        if len(file_content) == 0:
            raise HTTPException(status_code=400, detail="Empty file uploaded")

        logger.info(f"File size: {len(file_content)} bytes")

        # Step 3: Handle mock mode (no AI configured)
        if not model:
            logger.info("Running in mock mode")
            return {
                "success": True,
                "filename": file.filename,
                "text": f"MOCK MODE: Would transcribe {file.filename} with prompt: '{prompt}'",
                "file_size": len(file_content),
                "mode": "mock",
                "google_ai_enabled": False
            }

        # Step 4: Create temporary file and process with AI
        with WindowsSafeTempFile() as temp_path:
            # Save uploaded file to disk
            with open(temp_path, 'wb') as f:
                f.write(file_content)
                f.flush()

            # Windows file system delay
            time.sleep(0.1)

            # Step 5: Open image with PIL
            pil_image = Image.open(temp_path)
            logger.info(f"Processing image: {pil_image.size} pixels, mode: {pil_image.mode}")

            # Step 6: Create copy to avoid file handle issues
            image_copy = pil_image.copy()

            # Step 7: Send to Google AI for transcription
            response = model.generate_content([prompt, image_copy])

            # Step 8: Check if we got any text back
            if not response.text:
                extracted_text = "No text detected in the image"
            else:
                extracted_text = response.text.strip()

            # Step 9: Log success
            logger.info("✅ Transcription completed")

            # Step 10: Return successful response
            return {
                "success": True,
                "filename": file.filename,
                "text": extracted_text,
                "file_size": len(file_content),
                "mode": "production",
                "google_ai_enabled": True
            }

    except HTTPException:
        # Re-raise HTTP exceptions (validation errors, etc.)
        raise

    except Exception as e:
        # Catch all other errors
        logger.error(f"❌ Error: {e}")
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e),
                "message": "Transcription failed"
            }
        )

    finally:
        # ALWAYS clean up resources, even if error occurred
        if pil_image:
            pil_image.close()
        gc.collect()


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Prevent server crashes from unhandled exceptions"""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc)
        }
    )


# Run the server
if __name__ == "__main__":
    import uvicorn

    print("🖼️ IMAGE TRANSCRIPTION API SERVER")
    print("=" * 50)

    if model:
        print("✅ Google AI: ENABLED")
        print("🔍 Real transcription ready!")
    else:
        print("⚠️ Google AI: NOT CONFIGURED")
        print("📝 Running in mock mode")
        print("\n💡 To enable real transcription:")
        print("   1. Make sure GOOGLE_AI_API_KEY is set in your .env file")
        print("   2. Restart the server")

    print("=" * 50)
    print("🚀 Starting server...")

    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="info")