// Declare an asynchronous function named 'uploadImage'
// The 'async' keyword allows us to use 'await' inside the function
async function uploadImage() {
  
  // Create a new FormData object
  // FormData is a Web API interface for constructing key/value pairs
  // representing form fields and their values, which can be sent via fetch
  const formData = new FormData();
  
  // Append the selected image file to the FormData object
  // - 'image' is the field name that the server will expect
  // - document.getElementById('imageInput') gets the file input element
  // - .files[0] accesses the first file from the input's file list
  // - This adds the file to the form data under the key 'image'
  formData.append('image', document.getElementById('imageInput').files[0]);
  
  // Send a POST request to the server and wait for the response
  // - await pauses execution until the Promise from fetch() resolves
  // - fetch() sends an HTTP request to the specified URL
  // - {method: 'POST', body: formData} is the options object configuring:
  //   * method: HTTP method set to POST for sending data
  //   * body: the FormData object containing our image file
  // - The browser automatically sets the correct Content-Type header
  //   (multipart/form-data) when sending FormData
  const response = await fetch('http://localhost:8001/upload', {method: 'POST', body: formData});
  
  // Parse the response body as JSON and wait for it to complete
  // - response.json() returns a Promise that resolves with the result
  //   of parsing the response body text as JSON
  // - await waits for this parsing to complete
  // - The result is a JavaScript object or array
  const result = await response.json();
  
  // Display the result in the HTML div element
  // - document.getElementById('resultDiv') gets the target div element
  // - JSON.stringify(result, null, 2) converts the JavaScript object to a
  //   formatted JSON string with 2 spaces of indentation for readability
  // - textContent sets the text content of the div to this formatted JSON string
  document.getElementById('resultDiv').textContent = JSON.stringify(result, null, 2);
}