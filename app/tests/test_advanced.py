import datetime
from fastapi import status

def test_custom_slug_creation_and_redirection(client):
    """
    Test that a URL can be shortened with a valid custom slug.
    """
    payload = {
        "original_url": "https://www.google.com",
        "custom_code": "google-search"
    }
    response = client.post("/api/v1/shorten", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["short_code"] == "google-search"
    
    # Redirection check
    redir = client.get("/r/google-search", follow_redirects=False)
    assert redir.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert redir.headers["Location"] == "https://www.google.com"

def test_custom_slug_validation(client):
    """
    Test that invalid custom slugs fail with HTTP 422 Unprocessable Entity.
    """
    # Too short
    resp = client.post("/api/v1/shorten", json={"original_url": "https://example.com", "custom_code": "ab"})
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "between 3 and 30 characters" in resp.json()["detail"][0]["msg"]

    # Too long
    resp = client.post("/api/v1/shorten", json={"original_url": "https://example.com", "custom_code": "a" * 31})
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "between 3 and 30 characters" in resp.json()["detail"][0]["msg"]

    # Invalid characters
    resp = client.post("/api/v1/shorten", json={"original_url": "https://example.com", "custom_code": "slug$123"})
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "letters, numbers, hyphens" in resp.json()["detail"][0]["msg"]

def test_custom_slug_uniqueness(client):
    """
    Test that custom slugs must be unique.
    """
    payload = {"original_url": "https://example.com", "custom_code": "my-slug"}
    
    # First creation succeeds
    resp1 = client.post("/api/v1/shorten", json=payload)
    assert resp1.status_code == status.HTTP_201_CREATED
    
    # Second creation with same slug fails
    resp2 = client.post("/api/v1/shorten", json={"original_url": "https://other.com", "custom_code": "my-slug"})
    assert resp2.status_code == status.HTTP_400_BAD_REQUEST
    assert "already taken" in resp2.json()["detail"]

def test_url_expiration_past(client):
    """
    Test that a URL with an expiration date in the past returns HTTP 410 Gone on access.
    """
    past_time = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).isoformat()
    payload = {
        "original_url": "https://www.wikipedia.org",
        "expires_at": past_time
    }
    
    # Creation succeeds even for past dates (represented as saved data)
    create_resp = client.post("/api/v1/shorten", json=payload)
    assert create_resp.status_code == status.HTTP_201_CREATED
    short_code = create_resp.json()["short_code"]
    
    # Redirection fails with 410 Gone
    redir = client.get(f"/r/{short_code}", follow_redirects=False)
    assert redir.status_code == status.HTTP_410_GONE
    assert "expired" in redir.json()["detail"]

def test_url_expiration_relative(client):
    """
    Test creation with relative expiration (expires_in_minutes).
    """
    payload = {
        "original_url": "https://github.com",
        "expires_in_minutes": 30
    }
    create_resp = client.post("/api/v1/shorten", json=payload)
    assert create_resp.status_code == status.HTTP_201_CREATED
    data = create_resp.json()
    assert data["expires_at"] is not None
    
    # Parse and verify it is indeed in the future
    expires_at = datetime.datetime.fromisoformat(data["expires_at"])
    now = datetime.datetime.now(datetime.timezone.utc)
    # Ensure expires_at is timezone-aware
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.timezone.utc)
        
    assert expires_at > now
    assert expires_at < now + datetime.timedelta(minutes=31)

def test_expired_url_pruning(client):
    """
    Test database pruning deletes expired URLs while keeping active ones.
    """
    # Create an active URL
    client.post("/api/v1/shorten", json={"original_url": "https://active.com"})
    
    # Create an expired URL
    past_time = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=10)).isoformat()
    expired_resp = client.post("/api/v1/shorten", json={"original_url": "https://expired.com", "expires_at": past_time})
    expired_code = expired_resp.json()["short_code"]
    
    # Run Prune
    prune_resp = client.post("/api/v1/prune")
    assert prune_resp.status_code == status.HTTP_200_OK
    assert prune_resp.json()["pruned_count"] == 1
    
    # Retrieve analytics on active/expired urls to verify deletion
    # Active URL analytics should work
    # We can just look up expired_code and it should return 404 since it was pruned
    anal_resp = client.get(f"/api/v1/analytics/{expired_code}")
    assert anal_resp.status_code == status.HTTP_404_NOT_FOUND
