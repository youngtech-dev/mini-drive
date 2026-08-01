# ---------- IMPORTS ---------- #

from datetime import timedelta
from pathlib import Path
import os

from dotenv import load_dotenv

# Import the .env file.
load_dotenv()

# ---------- CONSTANTS ---------- #

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------- CONFIG ---------- #

class Config:
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=7)

    env_upload_dir = os.environ.get("UPLOAD_DIR")
    if env_upload_dir:
        UPLOAD_FOLDER = Path(env_upload_dir)
    else:
        UPLOAD_FOLDER = BASE_DIR / "uploads"
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

    MAX_CONTENT_LENGTH = 1 * 1024 * 1024 * 1024

    NANOID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    NANOID_SIZE = 12

    ALLOWED_EXTENSIONS = {
        ".txt", ".pdf",
        ".csv", ".json",
        ".jpg", ".jpeg", ".png", ".gif", ".svg",
        ".mp3", ".mp4",
        ".zip",
        ".py", ".html", ".css", ".js", ".md", ".gitignore"
    }

# ---------- DEV CONFIG ---------- #

class DevelopmentConfig(Config):
    DEBUG = True
    SECRET_KEY = "dev-super-secret-flask-key-1234567890"
    JWT_SECRET_KEY = "dev-super-secret-jwt-key-1234567890"
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{BASE_DIR / 'instance' / 'local_dev.db'}"

# ---------- PRODUCTION CONFIG ---------- #

class ProductionConfig(Config):
    DEBUG = False
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-env-variables")
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'change-me-in-production-env-variables')
    JWT_COOKIE_SECURE = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
