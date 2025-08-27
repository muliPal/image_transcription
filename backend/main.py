# Import necessary Python modules that we'll use throughout the code
#
# For operating system interactions like file paths and environment variables
import os
#
# For creating temporary files safely
import tempfile
#
# For logging messages to track what's happening in the application
import logging
#
# For adding delays and timing operations
import time
#
# For generating unique identifiers
import uuid
#
# Garbage collector for memory management
import gc
#
# For type hints to make code clearer
from typing import Optional
#
# For modern path handling (better than os.path)
from pathlib import Path
#
#
# Import FastAPI components for building our web API
# FastAPI core components
from fastapi import FastAPI, UploadFile, File, HTTPException
#
# For handling cross-origin requests
from fastapi.middleware.cors import CORSMiddleware
#
# For returning JSON responses
from fastapi.responses import JSONResponse
#
# Google's AI library for image transcription
import google.generativeai as genai
#
# Python Imaging Library for image processing
from PIL import Image
#
# For loading environment variables from .env file
from dotenv import load_dotenv
#
# Load environment variables from .env file FIRST - this must happen before we try to use any environment variables
load_dotenv()
#
# Set up logging configuration - this determines how and where log messages will be displayed
# Set logging level to INFO (can be DEBUG, INFO, WARNING, ERROR, CRITICAL)
logging.basicConfig(level=logging.INFO)
#
# Create a logger object with the current module's name
logger = logging.getLogger(__name__)
#
# Get API key from environment variable - this is more secure than hardcoding the key
# os.getenv() returns None if the variable doesn't exist
API_KEY = os.getenv("GOOGLE_AI_API_KEY")
#
# Log whether we successfully loaded an API key
logger.info(f"API key loaded: {bool(API_KEY)}")
#
# Check if we have a valid API key and configure Google AI if we do
if API_KEY:
    try:
        #
        # Configure the Google AI library with our API key
        genai.configure(api_key=API_KEY)
        #
        # Create a model instance for the Gemini 1.5 Flash model
        model = genai.GenerativeModel('gemini-1.5-flash')
        #
        # Log success message
        logger.info("✅ Google AI configured successfully")
    except Exception as e:
        #
        # Log error if configuration fails
        logger.error(f"❌ Failed to configure Google AI: {e}")
        #
        # Set model to None if configuration fails
        model = None
else:
    #
    # Warning if no API key
    logger.warning("⚠️ Google AI API key not found in environment variables - using mock mode")
    #
    # Set model to None if no API key is available
    model = None
#
# Initialize FastAPI app AFTER loading environment variables - order matters!
#
# Create FastAPI application instance
app = FastAPI(title="Image Transcription API", version="1.0.0")
#
# Add CORS middleware - this allows our API to be called from web browsers on different domains
app.add_middleware(
    CORSMiddleware,
    #
    # Allow requests from any origin (in production, you'd restrict this)
    allow_origins=["*"],
    #
    # Allow cookies and authentication
    allow_credentials=True,
    #
    # Allow all HTTP methods (GET, POST, etc.)
    allow_methods=["*"],
    #
    # Allow all HTTP headers
    allow_headers=["*"],
)
#
# Define a class for safe temporary file handling, especially important on Windows
class WindowsSafeTempFile:
    """Windows-safe temporary file handler"""
    #
    # Constructor with default file suffix
    def __init__(self, suffix='.jpg'):
        #
        # Store the file extension
        self.suffix = suffix
        #
        # Initialize path to None
        self.temp_file_path = None
    #
    # This method is called when entering a 'with' block
    def __enter__(self):
        #
        # Get the system's temporary directory
        temp_dir = Path(tempfile.gettempdir())
        #
        # Generate a unique filename
        unique_name = f"transcribe_{uuid.uuid4().hex}{self.suffix}"
        #
        # Create full path to temp file
        self.temp_file_path = str(temp_dir / unique_name)
        #
        # Log the created file path
        logger.info(f"Created temp file: {self.temp_file_path}")
        #
        # Return the path so it can be used in the 'with' block
        return self.temp_file_path
    #
    # This method is called when exiting a 'with' block
    def __exit__(self, exc_type, exc_val, exc_tb):
        #
        # Check if file exists
        if self.temp_file_path and os.path.exists(self.temp_file_path):
            #
            # Multiple cleanup strategies with retries
            #
            # Try up to 3 times to delete the file
            for attempt in range(3):
                try:
                    #
                    # If not first attempt
                    if attempt > 0:
                        #
                        # Wait longer with each attempt
                        time.sleep(0.1 * attempt)
                        #
                        # Try to delete the file
                    os.remove(self.temp_file_path)
                    #
                    # Log success
                    logger.info(f"✅ Cleaned up temp file: {self.temp_file_path}")
                    #
                    # Exit the method if successful
                    return
                #
                # Handle permission errors (common on Windows)
                except PermissionError as e:
                    #
                    # Log a warning message when temporary file cleanup fails, showing attempt number and error details
                    logger.warning(f"Attempt {attempt + 1}: Could not remove {self.temp_file_path}: {e}")
                    #
                    # If this was the last attempt
                    if attempt == 2:
                        #
                        # Log failure
                        logger.error(f"⚠️ Deferred cleanup for: {self.temp_file_path}")
                        #
                        # Handle any other unexpected errors
                except Exception as e:
                    #
                    # Log the error
                    logger.error(f"Unexpected cleanup error: {e}")
                    #
                    # Exit the loop on unexpected errors
                    break
#
# Function to validate uploaded image files
def validate_image_file(file: UploadFile) -> None:
    """Validate uploaded file"""
    #
    # Check if filename is provided
    if not file.filename:
        #
        # Raise error if no filename
        raise HTTPException(status_code=400, detail="No filename provided")
    #
    # Set of allowed file extensions
    allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
    #
    # Extract and lowercase the file extension
    file_ext = Path(file.filename).suffix.lower()
    #
    # Check if extension is in allowed set
    if file_ext not in allowed_extensions:
        #
        # Raise error if file type is not supported
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file_ext}. Allowed: {', '.join(allowed_extensions)}"
        )


# Main function that does the actual image transcription
def transcribe_image_real(image_path: str, prompt: str) -> str:
    """Real transcription using Google AI"""
    #
    # If we don't have a valid model (mock mode)
    if not model:
        return f"MOCK MODE: Would transcribe {os.path.basename(image_path)} with prompt: '{prompt}'"
    #
    # Initialize variable to hold the image
    pil_image = None
    try:
        #
        # Open and process image using PIL (Python Imaging Library)
        # Open the image file
        pil_image = Image.open(image_path)
        #
        # Log image details
        logger.info(f"Processing image: {pil_image.size} pixels, mode: {pil_image.mode}")
        #
        # Create copy to avoid file handle issues - this is important for clean resource management
        # Create a copy of the image
        image_copy = pil_image.copy()
        #
        # Generate content with Google AI - send both the prompt and the image to the model
        # Get response from AI model
        response = model.generate_content([prompt, image_copy])
        #
        # Check if we got any text back
        if not response.text:
            #
            # Return message if no text found
            return "No text detected in the image"
        #
        # Return the cleaned up text response
        return response.text.strip()
    #
    # Catch any errors during processing
    except Exception as e:
        #
        # Log the error
        logger.error(f"Transcription failed: {e}")
        #
        # Raise HTTP error
        raise HTTPException(status_code=500, detail=f"Transcription error: {str(e)}")
    #
    # This block always runs, whether there was an error or not
    finally:
        #
        # Clean up PIL resources to prevent memory leaks
        # If we have an image object
        if pil_image:
            #
            # Close the image to free resources
            pil_image.close()
            #
            # Force garbage collection to clean up memory
        gc.collect()
#
# Define a root endpoint that returns basic API information
# This creates a GET endpoint at the root path "/"
@app.get("/")
#
# Async function to handle the request
async def root():
    #
    # Return a JSON response with API information
    return {
        "message": "🖼️ Image Transcription API",
        "version": "1.0.0",
        "status": "running",
        #
        # Show if Google AI is enabled
        "google_ai_enabled": model is not None,
        #
        # List available endpoints
        "endpoints": {
            "transcribe": "/transcribe",
            "health": "/health",
            #
            # Auto-generated API documentation
            "docs": "/docs"
        }
    }
#
# Define a health check endpoint to verify the API is working
# GET endpoint at "/health"
@app.get("/health")
#
# Async function for health check
async def health_check():
    #
    # Return health status information
    return {
        "status": "healthy",
        "google_ai_configured": model is not None,  # Whether Google AI is configured
        "temp_directory": tempfile.gettempdir(),  # Show temp directory path
        "platform": os.name,  # Show operating system (nt for Windows, posix for Linux/Mac)
        "mode": "production" if model else "mock"  # Show if we're in production or mock mode
    }


# Define the main transcription endpoint
@app.post("/transcribe")  # POST endpoint at "/transcribe"
async def transcribe_image(  # Async function to handle transcription requests
        file: UploadFile = File(...),  # Required file upload parameter
        prompt: Optional[str] = "Extract all text from this image accurately. Preserve formatting and structure."
        # Optional prompt with default
):
    """Transcribe text from uploaded image"""  # This docstring appears in the API documentation

    logger.info(f"📸 Processing: {file.filename}")  # Log the filename being processed

    try:
        # Validate file - check if it's a supported image type
        validate_image_file(file)

        # Read file content - read the uploaded file into memory
        file_content = await file.read()  # await because this is an async operation
        if len(file_content) == 0:  # Check if file is empty
            raise HTTPException(status_code=400, detail="Empty file uploaded")  # Raise error if empty
        #
        # Log the file size
        logger.info(f"File size: {len(file_content)} bytes")

        # Process with safe temp file handling using our WindowsSafeTempFile class
        # This creates and automatically cleans up a temp file
        with WindowsSafeTempFile() as temp_path:
            #
            # Save file safely to the temporary location
            # Open the temp file for writing binary data
            with open(temp_path, 'wb') as f:
                #
                # Write the file content
                f.write(file_content)
                #
                # Ensure all data is written to disk
                f.flush()
            #
            # Small delay for Windows file system - helps avoid file locking issues
            time.sleep(0.1)
            #
            # Transcribe image using our main transcription function
            extracted_text = transcribe_image_real(temp_path, prompt)
            #
            # Log success
            logger.info("✅ Transcription completed")
            #
            # Return successful response with all the relevant information
            return {
                "success": True,
                "filename": file.filename,
                "text": extracted_text,
                "file_size": len(file_content),
                #
                # Indicate if we used real AI or mock
                "mode": "production" if model else "mock",
                #
                # Indicate if Google AI was available
                "google_ai_enabled": model is not None
            }
    #
    # Catch HTTP exceptions we raised ourselves
    except HTTPException:
        #
        # Re-raise them to let FastAPI handle them properly
        raise
    #
    # Catch any other unexpected errors
    except Exception as e:
        #
        # Log the error
        logger.error(f"❌ Error: {e}")
        #
        # Return a JSON response with error details
        return JSONResponse(
            #
            # HTTP 500 Internal Server Error
            status_code=500,
            content={
                "success": False,
                #
                # Include the error message
                "error": str(e),
                #
                # General failure message
                "message": "Transcription failed"
            }
        )
#
# Global exception handler to prevent server crashes from unhandled exceptions
# Handle all exceptions
@app.exception_handler(Exception)
#
# Async function for exception handling
async def global_exception_handler(request, exc):
    #
    # Docstring for the handler
    """Prevent server crashes"""
    # Log the unhandled exception
    logger.error(f"Unhandled exception: {exc}")
    #
    # Return a JSON error response
    return JSONResponse(
        #
        # HTTP 500 Internal Server Error
        status_code=500,
        content={
            "success": False,
            #
            # Generic error message for security
            "error": "Internal server error",
            #
            # Include exception details
            "detail": str(exc)
        }
    )
#
# This block only runs if we execute this file directly (not when imported as a module)
if __name__ == "__main__":
    #
    # Import Uvicorn here to avoid importing it unnecessarily
    import uvicorn
    #
    # Display startup banner
    print("🖼️ IMAGE TRANSCRIPTION API SERVER")
    print("=" * 50)
    #
    # Check if we have a valid model
    if model:
        #
        # Show that real AI is enabled
        print("✅ Google AI: ENABLED")
        print("🔍 Real transcription ready!")
    else:
        #
        # Show that we're in mock mode
        print("⚠️ Google AI: NOT CONFIGURED")
        print("📝 Running in mock mode")
        #
        # Provide helpful instructions
        print("\n💡 To enable real transcription:")
        print("   1. Make sure GOOGLE_AI_API_KEY is set in your .env file")
        print("   2. Restart the server")

    print("=" * 50)
    print("🚀 Starting server...")
    #
    # Run the server directly without the reload issue
    # uvicorn.run() starts the ASGI server
    #
    # Run on localhost port 8001
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="info")