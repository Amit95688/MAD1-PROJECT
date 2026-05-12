import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///placement_portal.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@institute.edu")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", "static/resumes")
