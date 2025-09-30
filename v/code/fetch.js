async function upload_image() {
    const form_data = new FormData();
    form_data.append('file', document.getElementById('image_input').files[0]);
    const response = await fetch('http://localhost:8001/transcribe', {method: 'POST', body: form_data});
    const result = await response.json();
    document.getElementById('result').textContent = result.text;
}