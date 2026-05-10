const imageUpload = document.getElementById('imageUpload');
const predictButton = document.getElementById('predictButton');

imageUpload.addEventListener('change', function(event) {
    const file = event.target.files[0];
    if (!file) {
        return;
    }

    const reader = new FileReader();
    reader.onload = function() {
        const output = document.getElementById('uploadedImage');
        output.src = reader.result;
        output.style.display = 'block';
    };
    reader.readAsDataURL(file);
});

predictButton.addEventListener('click', async function() {
    const file = imageUpload.files[0];
    if (!file) {
        alert('Please upload an image first.');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    predictButton.disabled = true;
    predictButton.innerText = 'Analyzing...';

    try {
        const response = await fetch('/predict', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || 'Prediction failed.');
        }

        document.getElementById('plantName').innerText = data.plant;
        document.getElementById('diseaseName').innerText = data.disease;
        document.getElementById('confidence').innerText = data.confidence;
        document.getElementById('result').style.display = 'block';
    } catch (error) {
        console.error('Prediction error:', error);
        alert(error.message || 'Something went wrong communicating with the server.');
    } finally {
        predictButton.disabled = false;
        predictButton.innerHTML = 'Analyze Plant <i class="fas fa-search"></i>';
    }
});
