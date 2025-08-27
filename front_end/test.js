//
// Defines the base URL for the backend server
const SERVER_URL = 'http://localhost:8001';
//
// Preview uploaded image
// Listens for when a user selects a file in the file input
document.getElementById('imageFile').addEventListener('change', function(event) {
    //
    // Gets the first file from the selected files
    const file = event.target.files[0];
    //
    // Gets reference to the preview div
    const previewDiv = document.getElementById('imagePreview');
    //
    // If a file was selected
    if (file) {
        //
        // Creates a FileReader object to read the file contents
        const reader = new FileReader();
        //
        // Defines what happens when the file is loaded
        reader.onload = function(e) {
            //
            // Inserts an img tag with the file data as source
            previewDiv.innerHTML = `<img src="${e.target.result}" class="image-preview" alt="Preview">`;
        };
        //
        // Reads the file as a Data URL (base64 encoded)
        reader.readAsDataURL(file);
        //
    } else {
        //
            // If no file, clears the preview area
        previewDiv.innerHTML = '';

    }
});
//
// Async function to test connection to the backend server
async function test_connection() {
    //
    // Gets reference to the status div
    const statusDiv = document.getElementById('status');
    //
    // Shows a testing message
    statusDiv.innerHTML = '<div class="status info">Testing server connection...</div>';
    //
    // Try block for error handling
    try {
        //
        // Sends a GET request to the server's health endpoint
        const response = await fetch(`${SERVER_URL}/health`);
        //
            // If the response is successful (status 200-299)
        if (response.ok) {
            //
            // Parses the JSON response
            // Shows success message with server status
            const data = await response.json();
            statusDiv.innerHTML = `
                <div class="status success">
                    ✅ Server is running successfully!<br>
                    Google AI: ${data.google_ai_configured ? 'Configured' : 'Not configured'}
                </div>`;
        } else {
            //
            // Shows error message with HTTP status code
            statusDiv.innerHTML = `<div class="status error">❌ Server responded with status: ${response.status}</div>`;
        }
        //
        // Catches any network or other errors
        // Shows connection error with instructions
    } catch (error) {
        statusDiv.innerHTML = `
            <div class="status error">
                ❌ Cannot connect to server: ${error.message}<br><br>
                <strong>Make sure your server is running:</strong><br>
                <code>python your_server_file.py</code>
            </div>`;
    }
}
//
// Main function to handle image transcription
async function transcribe_image() {
    //
    // Gets reference to the file input
    const fileInput = document.getElementById('imageFile');
    //
    // Gets reference to the custom prompt textarea
    const customPrompt = document.getElementById('customPrompt');
    //
    // Gets reference to the status div
    const statusDiv = document.getElementById('status');
    //
    // Gets reference to the results div
    const resultsDiv = document.getElementById('results');
    //
    // Gets reference to the transcribe button
    const transcribeBtn = document.getElementById('transcribeBtn');
    //
    // Clear previous results
    resultsDiv.innerHTML = '';
    //
    // Validate file selection
    // Checks if no file was selected
    if (!fileInput.files[0]) {
        //
        // Shows error message
        statusDiv.innerHTML = '<div class="status error">❌ Please select an image first</div>';
        //
        // Exits the function early
        return;
    }
    //
    // Disable button and show progress
    //
    // Disables the button to prevent multiple clicks
    transcribeBtn.disabled = true;
    //
    // Changes button text to indicate processing
    transcribeBtn.textContent = '🔄 Processing...';
    //
    // Shows processing status message
    statusDiv.innerHTML = '<div class="status info">📤 Uploading and processing image...</div>';
    //
    // Try block for error handling during transcription
    try {
        //
        // Prepare form data
        // Creates a FormData object for multipart form submission
        const formData = new FormData();
        //
        // Appends the selected file to the form data
        formData.append('file', fileInput.files[0]);
        //
        // Add custom prompt if provided
        // Gets and trims the custom prompt text
        const prompt = customPrompt.value.trim();
        //
        // Appends the prompt to the form data if not empty
        if (prompt) {
            formData.append('prompt', prompt);
        }
        //
        // Records the start time for performance measurement
        const startTime = Date.now();
        //
        // Sends a POST request to the server's transcribe endpoint
        const response = await fetch(`${SERVER_URL}/transcribe`, {
            //
            // Sends the form data as the request body
            method: 'POST',
            body: formData
        });
        //
        // Records the end time
        const endTime = Date.now();
        //
        // Calculates the duration in seconds with 2 decimal places
        const duration = ((endTime - startTime) / 1000).toFixed(2);
        //
        // If the response is successful
        if (response.ok) {
            //
            // Parses the JSON response
            const result = await response.json();
            //
            // If the server indicates success
            if (result.success) {
                //
                // Shows success message with performance metrics
                statusDiv.innerHTML = `
                    <div class="status success">
                        ✅ Transcription completed in ${duration} seconds<br>
                        File: ${result.filename} (${result.file_size} bytes)
                    </div>`;
                //
                // Displays the extracted text or a fallback message
                resultsDiv.innerHTML = `
                    <h3>📝 Extracted Text:</h3>
                    <div class="result-text">${result.text || 'No text detected in image'}</div>`;
            //
            // Throws an error if the server indicates failure
            } else {
                throw new Error(result.error || 'Unknown error');
            }
            //
            // Tries to parse error response
        } else {
            const errorData = await response.json();
            //
            // Throws an error with server response details
            throw new Error(errorData.detail || `Server error: ${response.status}`);
        }
        //
        // Catches any errors during the transcription process
    } catch (error) {
        //
        // Shows error message
        statusDiv.innerHTML = `
            <div class="status error">
                ❌ Transcription failed: ${error.message}
            </div>`;
        //
        // Finally block runs regardless of success or failure
    } finally {
        //
        // Re-enable button
        // Re-enables the transcribe button
        transcribeBtn.disabled = false;
        //
        // Resets the button text
        transcribeBtn.textContent = '🔍 Transcribe Image';
    }
}