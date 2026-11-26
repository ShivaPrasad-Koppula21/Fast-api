"""
Database Initialization & Connection Test Utility
Reads DATABASE_URL from .env or takes credentials to initialize MySQL database and tables.
"""
import sys
import os
from sqlalchemy import create_engine, text
from urllib.parse import urlparse, urlunparse

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.core.config import settings
from app.database.base import Base
import app.models  # Register all 8 models


def init_database():
    db_url = settings.DATABASE_URL
    print(f"Reading configuration from .env...")

    if "YOUR_MYSQL_PASSWORD_HERE" in db_url:
        print("[ERROR] Please replace 'YOUR_MYSQL_PASSWORD_HERE' in your .env file with your actual MySQL password first.")
        return False

    parsed = urlparse(db_url)
    db_name = parsed.path.lstrip("/")

    # Build server URL without database name to ensure the schema exists first
    server_parsed = parsed._replace(path="/")
    server_url = urlunparse(server_parsed)

    print(f"Connecting to MySQL server at {parsed.hostname}:{parsed.port or 3306} as '{parsed.username}'...")
    try:
        server_engine = create_engine(server_url)
        with server_engine.connect() as conn:
            conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"))
            conn.commit()
            print(f"[OK] Database '{db_name}' verified / created.")
    except Exception as e:
        print(f"[ERROR] Failed to connect to MySQL server: {e}")
        print("Tip: Check that MySQL is running and the password in .env is correct.")
        return False

    # Connect to the database and generate tables
    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            print("[OK] Connected to target database.")
            Base.metadata.create_all(bind=engine)
            print("[OK] All 8 relational tables and constraints verified/created successfully.")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to create tables: {e}")
        return False


if __name__ == "__main__":
    success = init_database()
    sys.exit(0 if success else 1)
