import os
from flask import Flask, g, url_for
from config import config_by_name
from .extensions import csrf
from . import db


def create_app(config_name=None):
    config_name = config_name or os.environ.get("APP_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY missing: copy .env.example to .env")

    csrf.init_app(app)
    db.init_app(app)
    from .security import load_current_user
    app.before_request(load_current_user)
    app.context_processor(home_link)
    register_blueprints(app)
    return app


def home_link():
    user = g.get("user")
    role = user["role"] if user else None
    if role in ("admin", "doctor", "patient"):
        return {"home_url": url_for(f"{role}.dashboard"), "home_label": "Dashboard"}
    return {"home_url": url_for("public.index"), "home_label": "Home"}


def register_blueprints(app):
    from .routes.public import bp as public_bp
    from .routes.admin import bp as admin_bp
    from .routes.doctor import bp as doctor_bp
    from .routes.patient import bp as patient_bp
    from .routes.auth import bp as auth_bp
    from .routes.records import bp as records_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(doctor_bp, url_prefix="/doctor")
    app.register_blueprint(patient_bp, url_prefix="/patient")
    app.register_blueprint(records_bp, url_prefix="/admin/records")
