import pytest
from conftest import login

PASSWORD = "demo1234"
USERS = {
    "admin": ("admin@hms.local", "/admin/"),
    "doctor": ("john.smith@gmail.com", "/doctor/"),
    "patient": ("mark.hamil@example.com", "/patient/"),
}


def test_visitor_sees_log_in_and_public_home(client):
    html = client.get("/about").get_data(as_text=True)
    assert 'href="/login"' in html
    assert "Log out" not in html


@pytest.mark.parametrize("role", USERS)
def test_logged_in_user_sees_own_dashboard_and_log_out(client, role):
    email, dashboard = USERS[role]
    login(client, email, PASSWORD)
    html = client.get("/about").get_data(as_text=True)   # even on a public page
    assert f'href="{dashboard}"' in html
    assert "Log out" in html
    assert 'href="/login"' not in html


def test_log_out_button_logs_out(client):
    login(client, "john.smith@gmail.com", PASSWORD)
    client.post("/logout")
    assert client.get("/doctor/").status_code == 302

def test_home_page_has_no_title_banner(client):
    html = client.get("/").get_data(as_text=True)
    assert 'class="page-title"' not in html


def test_breadcrumb_home_goes_to_own_dashboard(client):
    login(client, "admin@hms.local", PASSWORD)
    html = client.get("/admin/doctors").get_data(as_text=True)
    assert '<li><a href="/admin/">Dashboard</a></li>' in html.split('class="breadcrumbs"')[1]


def test_dashboard_has_no_breadcrumb(client):
    login(client, "john.smith@gmail.com", PASSWORD)
    assert 'class="breadcrumbs"' not in client.get("/doctor/").get_data(as_text=True)