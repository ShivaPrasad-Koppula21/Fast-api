import os
from pydantic import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "Project & Task Management System"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "mysql+pymysql://root:password@localhost:3306/project_management"
    
    # JWT & Security
    JWT_SECRET_KEY: str = "supersecretjwtkey_for_development_and_testing_1234567890"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # File Uploads
    UPLOAD_DIRECTORY: str = "uploads"
    MAX_FILE_SIZE: int = 5242880  # 5 MB
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()

# Ensure uploads directory exists
os.makedirs(settings.UPLOAD_DIRECTORY, exist_ok=True)
