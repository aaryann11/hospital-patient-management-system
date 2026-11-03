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
    assert b"Thanks! Message received." in response.data

def test_unknown_page_is_404(client):
    assert client.get("/does-not-exist").status_code == 404