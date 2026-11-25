import re

import pytest

PUBLIC_PAGES = ["/","/about","/departments","/doctors","/contact"]

#once per URL
@pytest.mark.parametrize("url", PUBLIC_PAGES)
def test_public_page_loads(client, url):
    assert client.get(url).status_code == 200

def test_base_layout_is_used(client):
    html = client.get("/about").get_data(as_text=True)
    assert 'id="header"' in html and 'id="footer"' in html

def test_contact_form_redirects_with_message(client):
    response = client.post("/contact", data = {"name":"Test"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Demo submission received. No message was sent or saved." in response.data

def test_contact_form_enforces_csrf(app, client):
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.post("/contact", data={"name": "Test"}).status_code == 400
    assert client.post("/contact", data={"name": "Test", "csrf_token": "invalid"}).status_code == 400
    page = client.get("/contact")
    token = re.search(rb'name="csrf_token" value="([^\"]+)"', page.data)
    assert token is not None
    response = client.post("/contact", data={"name": "Test", "csrf_token": token.group(1).decode()}, follow_redirects=True)
    assert response.status_code == 200
    assert b"Demo submission received. No message was sent or saved." in response.data

def test_unknown_page_is_404(client):
    assert client.get("/does-not-exist").status_code == 404