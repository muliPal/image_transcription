# Import FastAPI framework components
from fastapi import FastAPI, UploadFile, File, HTTPException
# Import CORS middleware to allow cross-origin requests from frontend
from fastapi.middleware.cors import CORSMiddleware
# Import Google's Generative AI library for Gemini integration
import google.generativeai as genai
# Import Python Imaging Library for image processing
from PIL import Image
# Import os module for operating system interface (environment variables, file operations)
import os
# Import tempfile for creating temporary files safely
import tempfile
# Import dotenv to load environment variables from .env file
from dotenv import load_dotenv
# Import BytesIO for handling bytes in memory instead of files
from io import BytesIO

# Load environment variables from .env file into the application
# This reads your .env file and makes GEMINI_API_KEY available via os.getenv()
load_dotenv()  # Will look for .env in same directory as main_1.py

# Debug: Check if API key is loaded properly
api_key = os.getenv('GEMINI_API_KEY')
print("=" * 50)
print("🔧 DEBUG INFORMATION")
print("=" * 50)
print(f"Current working directory: {os.getcwd()}")
print(f"Looking for .env at: {os.path.abspath('.env')}")
print(f".env file exists: {os.path.exists('.env')}")
print(f"API Key loaded: {'Yes' if api_key else 'No'}")
if api_key:
    print(f"API Key preview: {api_key[:15]}...")
else:
    print("❌ API Key is missing!")
print("=" * 50)

# Create FastAPI application instance
# title parameter sets the API documentation title
app = FastAPI(title="Gemini Image Transcription API")

# Add CORS (Cross-Origin Resource Sharing) middleware
# This allows your frontend (running on different port) to make requests to this server
app.add_middleware(
    CORSMiddleware,
    # Allow requests from multiple localhost variations
    # This covers different ways of accessing localhost
    allow_origins=[
        "http://localhost:3000",  # React dev server
        "http://localhost:8080",  # Vue dev server
        "http://localhost",  # Basic localhost (no port)
        "http://127.0.0.1",  # IP version of localhost
        "file://",  # For opening HTML files directly
    ],
    # Allow all HTTP methods (GET, POST, PUT, DELETE, etc.)
    allow_methods=["*"],
    # Allow all HTTP headers in requests
    allow_headers=["*"],
)

# Configure Google Generative AI with your API key
# Gets the API key from environment variable (loaded from .env file)
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
# Create a Gemini model instance for vision tasks (can process images + text)
# Updated to use the current model name
model = genai.GenerativeModel('gemini-1.5-flash')


# Define POST endpoint at /transcribe path
# async = this function can handle multiple requests simultaneously
@app.post("/transcribe")
async def transcribe_image(file: UploadFile = File(...)):
    """
    Endpoint to transcribe text from uploaded images using Gemini AI

    Args:
        file: UploadFile object containing the image data
        File(...) means this parameter is required

    Returns:
        JSON response with transcription or error message
    """

    # Start try-catch block to handle any errors that might occur
    try:
        # Validate that uploaded file is actually an image
        # content_type contains MIME type like 'image/jpeg', 'image/png', etc.
        if not file.content_type.startswith('image/'):
            # Raise HTTP 400 Bad Request error if not an image
            raise HTTPException(status_code=400, detail="File must be an image")

        # Create a temporary file to store the uploaded image
        # delete=False means file won't be auto-deleted when closed
        # suffix='.jpg' gives the temp file a proper extension
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_file:
            # Read all bytes from the uploaded file
            # await is needed because file reading is asynchronous
            content = await file.read()
            # Write the image data to temporary file
            temp_file.write(content)
            # Store the temporary file path for later use
            temp_file_path = temp_file.name

        # Open the image using PIL (Python Imaging Library)
        # This validates the image and prepares it for Gemini
        image = Image.open(temp_file_path)

        # Send image to Gemini AI for processing
        # First parameter is the prompt/instruction to Gemini
        # Second parameter is the image to analyze
        response = model.generate_content(["Transcribe any text in this image:", image])

        # Clean up: delete the temporary file from disk
        # os.unlink() removes/deletes the file
        os.unlink(temp_file_path)

        # Return successful response as JSON
        # FastAPI automatically converts dict to JSON
        return {"transcription": response.text, "status": "success"}

    # Catch any exception that occurred during processing
    except Exception as e:
        # Return error response with the error message
        # str(e) converts exception object to readable string
        return {"error": str(e), "status": "error"}


# Define GET endpoint at root path "/"
# This is a simple health check endpoint
@app.get("/")
def root():
    """
    Root endpoint - simple health check
    Returns basic API information
    """
    return {"message": "Gemini Image Transcription API"}


# This block only runs when script is executed directly (not imported)
if __name__ == "__main__":
    # Import uvicorn server to run the FastAPI app
    import uvicorn

    # Start the server
    # app: the FastAPI application instance
    # host="0.0.0.0": listen on all network interfaces (not just localhost)
    # port=8001: serve the API on port 8001 (changed from 8000 to avoid conflicts)
    uvicorn.run(app, host="0.0.0.0", port=8001)