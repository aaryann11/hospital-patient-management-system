import subprocess
import pytest
from app import create_app

@pytest.fixture(scope="session", autouse=True)
def fresh_test_database():
    """Rebuild hospital_test (schema + demo data) once, before any test runs."""
    subprocess.run(["sh", "db/reset.sh", "hospital_test"], check=True, capture_output=True)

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
