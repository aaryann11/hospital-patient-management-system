from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect()  # created here, attached to the app in create_app()
