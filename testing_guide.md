# API Testing Guide - URL Shortener Service

This helper document provides ready-to-run commands and payloads to test all endpoints of the URL Shortener Service.

Ensure the server is running before executing these commands:
```powershell
python -m uvicorn app.main:app --reload
```

---

## 1. Shorten a URL (Core Greenfield Flow)

This endpoint validates the destination URL, generates a secure random 6-character short code, and registers it.

- **Endpoint**: `POST http://127.0.0.1:8000/api/v1/shorten`
- **Request Body JSON**:
  ```json
  {
    "original_url": "https://news.ycombinator.com"
  }
  ```

### Run in PowerShell:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/shorten" `
                  -Method Post `
                  -ContentType "application/json" `
                  -Body '{"original_url": "https://news.ycombinator.com"}'
```

### Run in Cmd/Bash (curl):
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/shorten" \
     -H "Content-Type: application/json" \
     -d "{\"original_url\": \"https://news.ycombinator.com\"}"
```

### Expected Response (`201 Created`):
```json
{
  "short_code": "aB3dE2",
  "original_url": "https://news.ycombinator.com",
  "short_url": "http://localhost:8000/r/aB3dE2",
  "created_at": "2026-08-22T14:45:00.123456Z",
  "expires_at": null
}
```

---

## 2. Shorten a URL with a Custom Slug (Ambiguous Flow)

This allows clients to request a custom back-half (between 3-30 characters, alphanumeric and `-` or `_`).

- **Endpoint**: `POST http://127.0.0.1:8000/api/v1/shorten`
- **Request Body JSON**:
  ```json
  {
    "original_url": "https://github.com",
    "custom_code": "my-github-profile"
  }
  ```

### Run in PowerShell:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/shorten" `
                  -Method Post `
                  -ContentType "application/json" `
                  -Body '{"original_url": "https://github.com", "custom_code": "my-github-profile"}'
```

### Run in Cmd/Bash (curl):
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/shorten" \
     -H "Content-Type: application/json" \
     -d "{\"original_url\": \"https://github.com\", \"custom_code\": \"my-github-profile\"}"
```

---

## 3. Shorten a URL with Expiration (Ambiguous Flow)

You can specify a lifetime in minutes, or a fixed ISO 8601 timestamp in UTC.

### Option A: Relative Expiration (e.g. Expires in 10 minutes)
- **Request Body JSON**:
  ```json
  {
    "original_url": "https://wikipedia.org",
    "expires_in_minutes": 10
  }
  ```
- **PowerShell**:
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/shorten" `
                    -Method Post `
                    -ContentType "application/json" `
                    -Body '{"original_url": "https://wikipedia.org", "expires_in_minutes": 10}'
  ```

### Option B: Absolute Expiration (e.g. Expired Link check)
- **Request Body JSON**:
  ```json
  {
    "original_url": "https://wikipedia.org",
    "expires_at": "2026-08-22T08:00:00Z"
  }
  ```
- **PowerShell**:
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/shorten" `
                    -Method Post `
                    -ContentType "application/json" `
                    -Body '{"original_url": "https://wikipedia.org", "expires_at": "2026-08-22T08:00:00Z"}'
  ```

---

## 4. Redirecting / Accessing the Short URL

Accessing the redirection URL increments the click count and updates analytics metadata. 

- **Endpoint**: `GET http://127.0.0.1:8000/r/{short_code}`

### Run in Browser:
Simply copy-paste your shortened URL (e.g. `http://localhost:8000/r/my-github-profile`) directly into your browser address bar.

### Run in PowerShell (checks HTTP 307 headers without following):
```powershell
# -MaximumRedirection 0 prevents PowerShell from following the redirect
$resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/r/my-github-profile" -MaximumRedirection 0 -ErrorAction SilentlyContinue
$resp.Headers.Location
```

### Error Scenarios:
- **Expired link** (Option B created above): Returns `HTTP 410 Gone` with `{"detail": "This short link has expired and is no longer accessible."}`.
- **Missing link**: Returns `HTTP 404 Not Found` with `{"detail": "Short code 'xxxx' is invalid or has been removed."}`.

---

## 5. Get Analytics Report (Brownfield Flow)

Compiles a JSON report detailing total clicks, daily click time-series, referring hostnames, browser counts, and OS breakdown.

- **Endpoint**: `GET http://127.0.0.1:8000/api/v1/analytics/{short_code}`

### Run in PowerShell:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/analytics/my-github-profile" -Method Get
```

### Run in Cmd/Bash (curl):
```bash
curl -X GET "http://127.0.0.1:8000/api/v1/analytics/my-github-profile"
```

### Expected Response (`200 OK`):
```json
{
  "short_code": "my-github-profile",
  "original_url": "https://github.com",
  "total_clicks": 1,
  "clicks_over_time": [
    { "date": "2026-08-22", "clicks": 1 }
  ],
  "referrers": {
    "Direct": 1
  },
  "browsers": {
    "Chrome": 1
  },
  "os_distribution": {
    "Windows 10/11": 1
  }
}
```

---

## 6. Prune Expired Links

Clears all expired records from the SQLite database. Cascade operations automatically delete associated click analytics records.

- **Endpoint**: `POST http://127.0.0.1:8000/api/v1/prune`

### Run in PowerShell:
```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/prune" -Method Post
```

### Run in Cmd/Bash (curl):
```bash
curl -X POST "http://127.0.0.1:8000/api/v1/prune"
```

### Expected Response (`200 OK`):
```json
{
  "pruned_count": 1
}
```

---

## 7. Rate Limiter Validation (Security Check)

URL creations are throttled if a threshold is exceeded (default: 10 creation requests per minute).

### Run in PowerShell (executes 11 quick requests):
```powershell
for ($i=1; $i -le 11; $i++) {
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/shorten" `
                              -Method Post `
                              -ContentType "application/json" `
                              -Body '{"original_url": "https://example.com"}' `
                              -Headers @{"X-Forwarded-For"="9.9.9.9"} # Lock to a specific mock IP
        Write-Host "Request $i: Success -> Code $($r.short_code)"
    } catch {
        Write-Host "Request $i: Failed -> Status Code: $($_.Exception.Response.StatusCode.value__) - $($_.Exception.Message)"
    }
}
```

On the 11th iteration, you should observe the `429 Too Many Requests` error.
