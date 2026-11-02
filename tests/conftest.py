import pytest
from app import create_app

@pytest.fixture
def app():
    app = create_app("testing")
    app.config["WTF_CSRF_ENABLED"] = False
    return app

@pytest.fixture
def client(app):
    return app.test_client()

def login(client, email, password):
    return client.post("/login", data={"email":email, "password":password})
