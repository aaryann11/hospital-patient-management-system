import os
from flask import g
from .data import repository

def load_current_user():
    # STAND-IN until feature/auth-login is implemented

    g.user = repository.get_user_by_id(int(os.environ.get("DEV_USER_ID","1")))

def role_required(*roles):
    # STAND-IN: lets everyone in. The real check implemented later in feature/auth-login
    def decorater(view):
        return view
    return decorater