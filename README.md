# Farmsafe AI

Farmsafe AI is a smart agriculture web application that helps farmers and growers identify plant leaf diseases and check live weather conditions from one place. The app uses a TensorFlow/Keras image classification model for disease prediction and a FastAPI backend to serve the web interface, prediction API, and weather API.

## What This Project Does

- Detects plant leaf disease from an uploaded image.
- Shows the predicted plant, disease name, and confidence score.
- Returns the top model predictions through the API.
- Provides real-time weather data for a searched city.
- Serves a browser-based interface for disease detection, weather, and feature overview.
- Includes a legacy `/predict` endpoint for the current frontend and a structured `/api/predict-disease` endpoint for future integrations.

## Tech Stack

- **Backend:** FastAPI, Uvicorn
- **Machine Learning:** TensorFlow/Keras
- **Image Processing:** Pillow, NumPy
- **Frontend:** HTML, CSS, JavaScript, Jinja2 templates
- **Weather Data:** OpenWeather API through `httpx`
- **Database:** MongoDB with PyMongo
- **Model File:** `leaf_disease_pred.h5`
- **Class Metadata:** `model_labels.json`

## Project Structure

```text
Farmsafe AI/
|-- main.py
|-- leaf_disease_pred.h5
|-- model_labels.json
|-- requirements.txt
|-- README.md
|-- templates/
|   |-- index.html
|   |-- login.html
|   `-- register.html
`-- static/
    |-- css/
    |   `-- style.css
    |-- js/
    |   |-- auth.js
    |   |-- script.js
    |   `-- weather.js
    `-- images/
        |-- farm.jpg
        |-- farmer.jpg
        `-- wp.jpg
```

## Important Files

### `main.py`

This is the main FastAPI application. It:

- Loads the trained model from `leaf_disease_pred.h5`.
- Loads readable class labels from `model_labels.json`.
- Preprocesses uploaded leaf images to match the model input shape.
- Runs predictions with TensorFlow.
- Handles login, logout, and session-cookie protection.
- Stores newly registered users in MongoDB with salted password hashes.
- Serves the frontend from `templates/index.html`.
- Serves static files from the `static/` folder.
- Connects to OpenWeather when `OPENWEATHER_API_KEY` is configured.

### `leaf_disease_pred.h5`

This is the trained Keras model used for leaf disease classification. The app loads it at startup, so this file must stay in the project root unless `MODEL_PATH` in `main.py` is changed.

### `model_labels.json`

This maps model output indexes to readable labels. The current classes are:

- Apple: Apple Scab
- Apple: Black Rot
- Corn: Common Rust
- Potato: Early Blight
- Potato: Late Blight
- Tomato: Bacterial Spot
- Tomato: Early Blight
- Tomato: Late Blight
- Tomato: Leaf Mold
- Unknown: Healthy

The number of labels must match the number of model output classes. If the model output size changes, update this file too.

### `templates/index.html`

This is the main user interface. It contains:

- Navigation for key features, disease detection, and weather.
- Leaf image upload form.
- Prediction result section.
- City search section for weather.
- Logout link.

### `templates/login.html`

This is the login page shown before the main dashboard. The default local credentials are:

```text
Username: admin
Password: farmsafe123
```

For a safer setup, change these values through environment variables.

### `templates/register.html`

This page lets a new user create an account. Registered users are saved in MongoDB with salted password hashes.

### `static/js/script.js`

Handles the disease detection frontend behavior:

- Shows uploaded image preview.
- Sends image files to `/predict`.
- Displays plant, disease, and confidence results.

### `static/js/auth.js`

Handles login/register page navigation and hides login errors when the user starts typing again.

### `static/js/weather.js`

Handles the weather frontend behavior:

- Sends city search requests to `/api/weather`.
- Displays temperature, humidity, wind speed, pressure, and visibility.
- Updates the current date and time in the browser.

## Setup Instructions

### 1. Open the project folder

```powershell
cd "C:\Users\sayak\OneDrive\Desktop\SAYAK  PROGRAMING\Farmsafe AI"
```

### 2. Create a virtual environment

```powershell
python -m venv venv
```

### 3. Activate the virtual environment

```powershell
.\venv\Scripts\activate
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Start MongoDB

Registration and registered-user login require MongoDB.

If MongoDB is installed locally, start the MongoDB service and use the default connection:

```text
mongodb://localhost:27017
```

To use a different MongoDB server or MongoDB Atlas connection string:

```powershell
$env:MONGO_URI="your_mongodb_connection_string"
$env:MONGO_DB_NAME="farmsafe_ai"
$env:MONGO_USERS_COLLECTION="users"
```

### 6. Configure weather API key

The disease prediction feature works without a weather key, but the weather feature needs OpenWeather.

```powershell
$env:OPENWEATHER_API_KEY="your_openweather_api_key_here"
```

For a permanent setup, add the variable to your system environment variables.

### 7. Configure login credentials

The app includes a simple login page. For local development, the default admin login is `admin` / `farmsafe123`. Registered users are checked from MongoDB.

To customize it before starting the server:

```powershell
$env:FARMSAFE_USERNAME="your_username"
$env:FARMSAFE_PASSWORD="your_password"
$env:FARMSAFE_SESSION_TOKEN="change_this_to_a_random_secret"
```

### 8. Run the application

```powershell
python main.py
```

Or run it directly with Uvicorn:

```powershell
uvicorn main:app --reload
```

Then open:

```text
http://127.0.0.1:8000
```

You will be redirected to:

```text
http://127.0.0.1:8000/login
```

New users can create an account at:

```text
http://127.0.0.1:8000/register
```

## API Endpoints

### `GET /`

Serves the protected main web interface. Unauthenticated users are redirected to `/login`.

### `GET /login`

Serves the login page.

### `POST /login`

Checks the submitted username and password against MongoDB users or the default local admin account, then creates a session cookie.

### `GET /register`

Serves the account registration page.

### `POST /register`

Creates a user account in MongoDB, stores a salted password hash, and signs the new user in.

### `GET /logout`

Clears the login session and redirects back to `/login`.

### `GET /health`

Checks whether the app and model are loaded.

Example response:

```json
{
  "status": "ok",
  "model_loaded": true,
  "model_path": "leaf_disease_pred.h5",
  "class_count": 10,
  "model_input_shape": {
    "height": 224,
    "width": 224,
    "channels": 3
  }
}
```

The exact input shape depends on the saved model.

### `POST /api/predict-disease`

Accepts an uploaded image file and returns a structured prediction response.

Form field:

```text
file
```

Returns:

- Best class index
- Internal label
- Plant name
- Disease name
- Confidence score
- Top 3 predictions
- Model input shape

### `POST /predict`

Legacy prediction endpoint used by the current frontend. It returns the plant, disease, confidence percentage, class index, label, and top predictions.

### `GET /api/weather?city=CityName`

Returns live weather data for the requested city.

Requires:

```text
OPENWEATHER_API_KEY
```

## How Prediction Works

1. The user uploads a leaf image in the browser.
2. JavaScript sends the image to the backend as multipart form data.
3. FastAPI validates that the uploaded file is an image.
4. Pillow opens the image and converts it to the channel format expected by the model.
5. The image is resized to the model input width and height.
6. Pixel values are normalized from `0-255` to `0-1`.
7. TensorFlow runs the model prediction.
8. The highest-confidence class is matched with `model_labels.json`.
9. The frontend displays the final result.

## GitHub Commit Roadmap

Your current local folder is not a git repository yet because it does not contain a `.git` folder. Since you already uploaded the project to GitHub, use one of these two safe paths.

### Recommended Path: Clone Your GitHub Repo Fresh

Use this if the GitHub repository already exists and you want clean commits.

```powershell
cd "C:\Users\sayak\OneDrive\Desktop\SAYAK  PROGRAMING"
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY_NAME.git "Farmsafe AI GitHub"
```

Then copy your changed project files into the cloned folder, excluding `venv/` and `__pycache__/`.

After copying:

```powershell
cd "C:\Users\sayak\OneDrive\Desktop\SAYAK  PROGRAMING\Farmsafe AI GitHub"
git status
git add .
git commit -m "Document Farmsafe AI project"
git push origin main
```

If your GitHub branch is named `master`, use:

```powershell
git push origin master
```

### Alternative Path: Connect This Folder to GitHub

Use this if you want this exact folder to become the git repository.

```powershell
cd "C:\Users\sayak\OneDrive\Desktop\SAYAK  PROGRAMING\Farmsafe AI"
git init
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY_NAME.git
git branch -M main
git add .
git commit -m "Document Farmsafe AI project"
git pull origin main --allow-unrelated-histories
git push -u origin main
```

If Git reports conflicts during `git pull`, resolve the conflicting files, then run:

```powershell
git add .
git commit
git push -u origin main
```

## Files You Should Usually Not Commit

Before committing, make sure these are ignored:

```text
venv/
__pycache__/
*.pyc
.env
```

The model file `leaf_disease_pred.h5` is large compared with normal source code. If GitHub rejects it because of file size, use Git LFS:

```powershell
git lfs install
git lfs track "*.h5"
git add .gitattributes leaf_disease_pred.h5
git commit -m "Track model file with Git LFS"
git push
```

## Suggested `.gitignore`

Create a `.gitignore` file with:

```gitignore
venv/
__pycache__/
*.pyc
.env
.DS_Store
Thumbs.db
```

## Troubleshooting

### App fails at startup

Check that these files exist in the project root:

- `main.py`
- `leaf_disease_pred.h5`
- `model_labels.json`

Also confirm that the number of labels in `model_labels.json` matches the model output size.

### Weather API returns an error

Set the OpenWeather API key before running the app:

```powershell
$env:OPENWEATHER_API_KEY="your_openweather_api_key_here"
python main.py
```

### Registration or login says MongoDB is not connected

Start MongoDB locally or set `MONGO_URI` to your MongoDB Atlas connection string before running the app:

```powershell
$env:MONGO_URI="mongodb://localhost:27017"
python main.py
```

### Prediction says uploaded file is invalid

Upload a real image file such as `.jpg`, `.jpeg`, or `.png`. The backend rejects empty files and non-image uploads.

### TensorFlow installation is slow or fails

Use a supported Python version for TensorFlow and install dependencies inside a virtual environment. If needed, upgrade pip first:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Future Improvements

- Add disease treatment recommendations for each predicted class.
- Add more crop and disease labels.
- Add image quality checks before prediction.
- Store prediction history for users.
- Add authentication for personalized farmer dashboards.
- Add forecast-based farming alerts.
- Add unit tests for image preprocessing, labels loading, and API endpoints.
- Add deployment configuration for Render, Railway, or Docker.

## Project Status

The app currently supports local development and browser-based use. It is ready for documentation and GitHub cleanup. Before public deployment, add a `.gitignore`, confirm the model file strategy, and configure environment variables securely.
