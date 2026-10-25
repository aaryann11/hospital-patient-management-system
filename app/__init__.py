import os
from flask import Flask
from config import config_by_name

def create_app(config_name=None):
    config_name = config_name or os.environ.get("APP_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY missing: copy .env.example to .env")

    @app.route("/")
    def hello():
        return "HIEEEEE"

    return app

