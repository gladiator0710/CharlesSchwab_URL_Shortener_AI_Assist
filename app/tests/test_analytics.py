from fastapi import status
from unittest.mock import patch
from app.config import settings

def test_analytics_collection(client):
    """
    Tests that visiting a short URL logs proper analytics, which are returned via the API.
    """
    target_url = "https://news.ycombinator.com"
    create_resp = client.post("/api/v1/shorten", json={"original_url": target_url})
    short_code = create_resp.json()["short_code"]

    # Access URL 3 times with different user agents and referrers
    visits = [
        {"user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36", "referer": "https://t.co/some-link"},
        {"user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1", "referer": "https://t.co/some-link"},
        {"user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:109.0) Gecko/20100101 Firefox/115.0", "referer": ""},
    ]

    for visit in visits:
        headers = {}
        if visit["user_agent"]:
            headers["user-agent"] = visit["user_agent"]
        if visit["referer"]:
            headers["referer"] = visit["referer"]
            
        # Call GET
        resp = client.get(f"/r/{short_code}", headers=headers, follow_redirects=False)
        assert resp.status_code == status.HTTP_307_TEMPORARY_REDIRECT

    # Request analytics report
    anal_resp = client.get(f"/api/v1/analytics/{short_code}")
    assert anal_resp.status_code == status.HTTP_200_OK
    
    analytics = anal_resp.json()
    assert analytics["total_clicks"] == 3
    assert analytics["short_code"] == short_code
    assert analytics["original_url"] == target_url
    
    # Check referrer aggregation
    # 'https://t.co/some-link' has hostname 't.co'
    assert analytics["referrers"]["t.co"] == 2
    assert analytics["referrers"]["Direct"] == 1
    
    # Check browser aggregation
    assert analytics["browsers"]["Chrome"] == 1
    assert analytics["browsers"]["Safari"] == 1
    assert analytics["browsers"]["Firefox"] == 1

    # Check OS distribution
    assert analytics["os_distribution"]["Windows 10/11"] == 1
    assert "iOS" in list(analytics["os_distribution"].keys())[0] or "iOS" in list(analytics["os_distribution"].keys())[1] or "iOS" in list(analytics["os_distribution"].keys())[2]
    assert analytics["os_distribution"]["macOS"] == 1


def test_rate_limiting_creation(client):
    """
    Test that sending more than settings.RATE_LIMIT_REQUESTS requests triggers a HTTP 429 response.
    """
    # Use settings limit to determine threshold
    limit = settings.RATE_LIMIT_REQUESTS
    
    # Reset/clear rate limiter state for isolated test (accomplished by using a different IP or mock)
    # Since the client host can be set per request or we can mock/patch host IP:
    for i in range(limit):
        resp = client.post(
            "/api/v1/shorten", 
            json={"original_url": "https://example.com"},
            headers={"x-client-ip": "1.2.3.4"} # TestClient allows setting client IP, or we can mock it
        )
        assert resp.status_code == status.HTTP_201_CREATED
        
    # The limit+1 request should fail
    fail_resp = client.post(
        "/api/v1/shorten",
        json={"original_url": "https://example.com"},
        headers={"x-client-ip": "1.2.3.4"}
    )
    assert fail_resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert "Too many requests" in fail_resp.json()["detail"]
