import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    #settings shared by every environment.
    SITE_NAME = "Clinic HMS" #Name modified later
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DATABASE_URL = os.environ.get("DATABASE_URL")
    FERNET_KEY = os.environ.get("FERNET_KEY")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"


class DevelopmentConfig(Config):
    DEBUG = True

class TestingConfig(Config):
    TESTING = True
    DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://localhost/hospital_test")
    SECRET_KEY = "test-only"
    WTF_CSRF_ENABLED = True

class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True

config_by_name = {"development": DevelopmentConfig,
                  "testing": TestingConfig,
                  "production": ProductionConfig}