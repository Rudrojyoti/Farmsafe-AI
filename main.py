import json
import os
import secrets
import hashlib
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import numpy as np
try:
    import tensorflow as tf
except ImportError:
    tf = None
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, UnidentifiedImageError
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import ConnectionFailure, DuplicateKeyError, PyMongoError, ServerSelectionTimeoutError


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "leaf_disease_pred.h5"
LABELS_PATH = BASE_DIR / "model_labels.json"
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
LOGIN_USERNAME = os.getenv("FARMSAFE_USERNAME", "admin")
LOGIN_PASSWORD = os.getenv("FARMSAFE_PASSWORD", "farmsafe123")
SESSION_COOKIE_NAME = "farmsafe_session"
SESSION_TOKEN = os.getenv("FARMSAFE_SESSION_TOKEN", "farmsafe-local-session")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "farmsafe_ai")
MONGO_USERS_COLLECTION = os.getenv("MONGO_USERS_COLLECTION", "users")
MONGO_TIMEOUT_MS = 3000

if tf is not None:
    MODEL = tf.keras.models.load_model(MODEL_PATH)
    MODEL_INPUT_SHAPE = MODEL.input_shape
else:
    print("WARNING: tensorflow not found. Running in frontend-only mode.")
    class MockModel:
        @property
        def input_shape(self):
            return (None, 224, 224, 3)
        @property
        def output_shape(self):
            try:
                with open(LABELS_PATH, "r") as f:
                    return (None, len(json.load(f).get("labels", [])))
            except Exception:
                return (None, 10)
        def predict(self, *args, **kwargs):
            return [np.random.rand(self.output_shape[-1])]
    MODEL = MockModel()
    MODEL_INPUT_SHAPE = MODEL.input_shape


def load_labels() -> list[dict[str, str]]:
    if not LABELS_PATH.exists():
        return [
            {
                "label": f"class_{index}",
                "plant": "Unknown crop",
                "disease": f"Class {index}",
            }
            for index in range(int(MODEL.output_shape[-1]))
        ]

    with LABELS_PATH.open("r", encoding="utf-8") as file:
        data = json.load(file)

    labels = data.get("labels", [])
    if not isinstance(labels, list) or not labels:
        raise ValueError("model_labels.json must contain a non-empty 'labels' list")

    normalized: list[dict[str, str]] = []
    for index, item in enumerate(labels):
        if not isinstance(item, dict):
            raise ValueError(f"Label entry at index {index} must be an object")

        normalized.append(
            {
                "label": str(item.get("label", f"class_{index}")),
                "plant": str(item.get("plant", "Unknown crop")),
                "disease": str(item.get("disease", f"Class {index}")),
            }
        )

    return normalized


CLASS_LABELS = load_labels()
if len(CLASS_LABELS) != int(MODEL.output_shape[-1]):
    raise ValueError(
        "The number of entries in model_labels.json does not match the model output size"
    )


def get_users_collection() -> Collection:
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=MONGO_TIMEOUT_MS)
        client.admin.command("ping")
    except (ConnectionFailure, ServerSelectionTimeoutError) as exc:
        raise HTTPException(
            status_code=503,
            detail="MongoDB is not connected. Start MongoDB and try again.",
        ) from exc

    collection = client[MONGO_DB_NAME][MONGO_USERS_COLLECTION]
    collection.create_index("username", unique=True)
    return collection


def hash_password(password: str, salt: str | None = None) -> dict[str, str]:
    password_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt.encode("utf-8"),
        100_000,
    ).hex()

    return {"salt": password_salt, "password_hash": digest}


def verify_registered_user(username: str, password: str) -> bool:
    user_data = get_users_collection().find_one({"username": username})
    if not user_data:
        return False

    salt = str(user_data.get("salt", ""))
    expected_hash = str(user_data.get("password_hash", ""))
    if not salt or not expected_hash:
        return False

    candidate_hash = hash_password(password, salt)["password_hash"]
    return secrets.compare_digest(candidate_hash, expected_hash)


def username_exists(username: str) -> bool:
    if username == LOGIN_USERNAME:
        return True

    return get_users_collection().find_one({"username": username}) is not None


def create_registered_user(username: str, password: str) -> None:
    password_data = hash_password(password)
    try:
        get_users_collection().insert_one(
            {
                "username": username,
                "salt": password_data["salt"],
                "password_hash": password_data["password_hash"],
            }
        )
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="This username is already registered.") from exc
    except PyMongoError as exc:
        raise HTTPException(status_code=503, detail="Could not save user in MongoDB.") from exc


def _model_dimensions() -> tuple[int, int, int]:
    _, height, width, channels = MODEL_INPUT_SHAPE
    return int(height), int(width), int(channels)


def _image_mode(channels: int) -> str:
    if channels == 1:
        return "L"
    if channels == 3:
        return "RGB"
    if channels == 4:
        return "RGBA"
    raise ValueError(f"Unsupported channel count: {channels}")


def preprocess_image(data: bytes) -> np.ndarray:
    try:
        image = Image.open(BytesIO(data))
    except UnidentifiedImageError as exc:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image") from exc

    height, width, channels = _model_dimensions()
    image = image.convert(_image_mode(channels))
    image = image.resize((width, height))

    image_array = np.asarray(image, dtype=np.float32) / 255.0
    if channels == 1:
        image_array = np.expand_dims(image_array, axis=-1)

    return np.expand_dims(image_array, axis=0)


def predict_image(image_batch: np.ndarray) -> dict[str, Any]:
    predictions = MODEL.predict(image_batch, verbose=0)[0]
    best_index = int(np.argmax(predictions))
    best_label = CLASS_LABELS[best_index]

    top_indexes = np.argsort(predictions)[::-1][:3]
    top_predictions = [
        {
            "class_index": int(index),
            "label": CLASS_LABELS[int(index)]["label"],
            "plant": CLASS_LABELS[int(index)]["plant"],
            "disease": CLASS_LABELS[int(index)]["disease"],
            "confidence": round(float(predictions[int(index)]), 4),
        }
        for index in top_indexes
    ]

    height, width, channels = _model_dimensions()
    return {
        "class_index": best_index,
        "label": best_label["label"],
        "plant": best_label["plant"],
        "disease": best_label["disease"],
        "confidence": round(float(predictions[best_index]), 4),
        "top_predictions": top_predictions,
        "model_input_shape": {
            "height": height,
            "width": width,
            "channels": channels,
        },
    }


async def fetch_weather(city: str) -> dict[str, Any]:
    if not OPENWEATHER_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="OPENWEATHER_API_KEY is not configured on the server",
        )

    params = {"q": city, "appid": OPENWEATHER_API_KEY, "units": "metric"}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(OPENWEATHER_URL, params=params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Weather provider request failed") from exc

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail=f"City '{city}' was not found")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Weather provider returned an error")

    data = response.json()
    weather = data["weather"][0]

    return {
        "city": data["name"],
        "country": data["sys"]["country"],
        "temperature_c": round(float(data["main"]["temp"]), 1),
        "description": weather["description"],
        "condition": weather["main"],
        "humidity": int(data["main"]["humidity"]),
        "wind_speed_mps": float(data["wind"]["speed"]),
        "pressure_hpa": int(data["main"]["pressure"]),
        "visibility_km": round(float(data.get("visibility", 0)) / 1000, 1),
    }


app = FastAPI(title="Farmsafe AI", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def is_authenticated(request: Request) -> bool:
    session_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    return secrets.compare_digest(session_token, SESSION_TOKEN)


def require_login(request: Request) -> None:
    if not is_authenticated(request):
        raise HTTPException(status_code=401, detail="Please log in to continue")


@app.get("/")
async def index(request: Request):
    if not is_authenticated(request):
        return RedirectResponse(url="/login", status_code=303)

    return templates.TemplateResponse(request=request, name="index.html", context={"request": request})


@app.get("/login")
async def login_page(request: Request):
    if is_authenticated(request):
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        request=request, name="login.html",
        context={"request": request, "error": None, "username": ""},
    )


@app.get("/login.html")
async def login_html_redirect():
    return RedirectResponse(url="/login", status_code=303)


@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
):
    default_user_matches = secrets.compare_digest(username, LOGIN_USERNAME)
    default_password_matches = secrets.compare_digest(password, LOGIN_PASSWORD)
    default_login_valid = default_user_matches and default_password_matches
    try:
        registered_login_valid = verify_registered_user(username, password)
    except HTTPException as exc:
        registered_login_valid = False
        database_error = exc.detail
    else:
        database_error = None

    if not default_login_valid and not registered_login_valid:
        return templates.TemplateResponse(
            request=request, name="login.html",
            context={
                "request": request,
                "error": database_error or "Invalid username or password.",
                "username": username,
            },
            status_code=503 if database_error else 401,
        )

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=SESSION_TOKEN,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 8,
    )
    return response


@app.get("/register")
async def register_page(request: Request):
    if is_authenticated(request):
        return RedirectResponse(url="/", status_code=303)

    return templates.TemplateResponse(
        request=request, name="register.html",
        context={"request": request, "error": None, "username": ""},
    )


@app.get("/register.html")
async def register_html_redirect():
    return RedirectResponse(url="/register", status_code=303)


@app.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
):
    clean_username = username.strip()

    if len(clean_username) < 3:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": "Username must be at least 3 characters.",
                "username": clean_username,
            },
            status_code=400,
        )

    if len(password) < 6:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": "Password must be at least 6 characters.",
                "username": clean_username,
            },
            status_code=400,
        )

    if password != confirm_password:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": "Passwords do not match.",
                "username": clean_username,
            },
            status_code=400,
        )

    try:
        username_already_exists = username_exists(clean_username)
    except HTTPException as exc:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": exc.detail,
                "username": clean_username,
            },
            status_code=exc.status_code,
        )

    if username_already_exists:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": "This username is already registered.",
                "username": clean_username,
            },
            status_code=409,
        )

    try:
        create_registered_user(clean_username, password)
    except HTTPException as exc:
        return templates.TemplateResponse(
            request=request, name="register.html",
            context={
                "request": request,
                "error": exc.detail,
                "username": clean_username,
            },
            status_code=exc.status_code,
        )

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=SESSION_TOKEN,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 8,
    )
    return response


@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


@app.get("/health")
async def health():
    height, width, channels = _model_dimensions()
    return {
        "status": "ok",
        "model_loaded": True,
        "model_path": MODEL_PATH.name,
        "class_count": len(CLASS_LABELS),
        "model_input_shape": {
            "height": height,
            "width": width,
            "channels": channels,
        },
    }


@app.get("/api/weather")
async def get_weather(
    request: Request,
    city: str = Query(..., min_length=2, max_length=80),
):
    require_login(request)
    return await fetch_weather(city)


@app.post("/api/predict-disease")
async def predict_disease(request: Request, file: UploadFile = File(...)):
    require_login(request)

    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    image_batch = preprocess_image(image_bytes)
    return await run_in_threadpool(predict_image, image_batch)


@app.post("/predict")
async def legacy_predict(request: Request, file: UploadFile = File(...)):
    result = await predict_disease(request, file)
    return {
        "plant": result["plant"],
        "disease": result["disease"],
        "confidence": f"{result['confidence'] * 100:.2f}%",
        "class_index": result["class_index"],
        "label": result["label"],
        "top_predictions": result["top_predictions"],
    }


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
