from fastapi import status

def test_shorten_valid_url(client):
    """
    Test that a valid URL can be successfully shortened.
    """
    payload = {"original_url": "https://www.google.com"}
    response = client.post("/api/v1/shorten", json=payload)
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert "short_code" in data
    assert data["original_url"] == "https://www.google.com"
    assert "short_url" in data
    assert data["short_url"].endswith(data["short_code"])
    assert data["expires_at"] is None

def test_shorten_invalid_url_schema(client):
    """
    Test that inputs without http:// or https:// fail validation.
    """
    payloads = [
        {"original_url": "www.google.com"},
        {"original_url": "ftp://files.example.com"},
        {"original_url": "invalid_url_text"},
    ]
    for payload in payloads:
        response = client.post("/api/v1/shorten", json=payload)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert "detail" in response.json()

def test_redirect_to_original_url(client):
    """
    Test that GET /r/{short_code} successfully redirects with a 307 status code.
    """
    # First create
    target_url = "https://www.wikipedia.org"
    create_resp = client.post("/api/v1/shorten", json={"original_url": target_url})
    short_code = create_resp.json()["short_code"]
    
    # Then access redirect (do not follow redirect automatically to assert redirect headers)
    redirect_resp = client.get(f"/r/{short_code}", follow_redirects=False)
    assert redirect_resp.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert redirect_resp.headers["Location"] == target_url

def test_redirect_not_found(client):
    """
    Test that GET /r/{short_code} with an invalid code returns a 404.
    """
    response = client.get("/r/absent1", follow_redirects=False)
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "detail" in response.json()
