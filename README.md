# URL Shortener API Service

A highly performant, production-ready, and thread-safe **URL Shortener Service** built using **Python, FastAPI, and SQLite (via SQLAlchemy)**. 

This project was built using disciplined AI-assisted software engineering practices, incorporating architectural clean principles, rate limiting, and visitor analytics.

---

## 1. Architectural Overview

The service utilizes a decoupled, layered design to separate concerns and ensure maintainability:

```
[ Clients / HTTP Request ]
          │
          ▼
┌─────────────────────────────────┐
│     FastAPI Routers & API       │   <-- main.py (Entrypoint)
└────────────────┬────────────────┘
                 │ (Type checking & payload parsing via Pydantic schemas.py)
                 ▼
┌─────────────────────────────────┐
│     Business & Storage Logic    │   <-- crud.py (Queries & operations)
└────────────────┬────────────────┘
                 │ (In-memory Rate Limiter interface: rate_limiter.py)
                 ▼
┌─────────────────────────────────┐
│        SQLAlchemy ORM           │   <-- models.py (DB models mapping)
└────────────────┬────────────────┘
                 │ (Get DB helper: database.py / config.py settings)
                 ▼
     ┌───────────────────────┐
     │  SQLite Database File │
     └───────────────────────┘
```

### Key Components
- **`app/main.py`**: Declares routes, FastAPI dependencies, and global error translations.
- **`app/config.py`**: System configurations (e.g., base URL, rate limits, DB URL).
- **`app/database.py`**: SQLite database engine connection and session pools.
- **`app/models.py`**: DB tables `urls` and `clicks` mapping relationships and cascade options.
- **`app/schemas.py`**: Pydantic input models (with custom regex / URL constraints) and output models.
- **`app/crud.py`**: Isolated repository pattern for data mutations, metrics compilation, and expiration pruning.
- **`app/rate_limiter.py`**: Thread-safe, sliding-window rate limiting dependency.
- **`app/utils.py`**: Helper functions for cryptographically secure slug generation and lightweight browser/OS user agent parsing.

---

## 2. Three Scenario Implementations

### Greenfield: Core URL Shortening & Redirects
- **Task Decomposition**: Validate incoming long URLs (prevent loops or invalid formats); generate unique 6-character short codes; support redirection to original locations.
- **Execution**:
  - Implemented strong syntax checks checking for `http://` or `https://` schemes.
  - Used Python's `secrets.choice` to pick alphanumeric codes from a Base62 alphabet (62^6 = 56.8 billion possibilities).
  - Configured `HTTP 307 Temporary Redirect` responses. This bypasses client browser caching, ensuring that *every* link click contacts our server to record analytics.
- **Validation**: Added unit tests in `test_core.py` verifying redirection headers and standard `422 Unprocessable Entity` outcomes for invalid schemas.

### Brownfield: Real-time Analytics & Rate Limiting
- **Task Decomposition**: Log details for every redirect event (Browser, OS, Client IP, Referrer); aggregate statistics for reporting; implement rate limiting on shortening APIs.
- **Execution**:
  - **Analytics**: To optimize latency, visitor click events are tracked asynchronously as FastAPI `BackgroundTasks`. The client is redirected immediately, while DB log writes run in the background.
  - **User-Agent Parser**: Created a lightweight, regex-based user-agent parser in `utils.py` to extract Browser and OS configurations without bloating dependencies.
  - **Rate Limiter**: Created a thread-safe sliding window rate limiter in `rate_limiter.py` using `threading.Lock`. The rate limiter parses standard proxies (`X-Forwarded-For`/`X-Real-IP`) so it remains functional behind reverse proxies (Nginx/Cloudflare).
- **Validation**: Added tests in `test_analytics.py` verifying click counting, browser/OS distribution logic, and triggering of `HTTP 429 Too Many Requests`.

### Ambiguous: Custom Slugs & URL Expirations
- **Requirement Clarification & Design Decisions**:
  - *Custom Slugs*: Resolved by adding an optional `custom_code` input. Validated for alphanumeric + hyphens/underscores, between 3 and 30 characters, and verified for database uniqueness.
  - *Expiration Times*: Resolved by introducing an optional relative offset (`expires_in_minutes`) or an absolute UTC timestamp (`expires_at`). Expired codes return `410 Gone` on redirect.
  - *GC Pruning*: Added a cleanup endpoint `POST /api/v1/prune` to clear expired URLs and cascade-delete their clicks.
- **Validation**: Added tests in `test_advanced.py` ensuring custom slug regex matches, duplicate slug rejections, HTTP 410 returns for expired links, and successful pruning behavior.

---

## 3. Getting Started & Setup Instructions

### Prerequisites
- Python 3.10+ installed on your local machine.

### Installation
1. **Clone the repository** (or navigate to the workspace folder).
2. **Create and activate a virtual environment**:
   ```powershell
   # Windows PowerShell
   python -m venv venv
   .\venv\Scripts\activate
   ```
3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

### Running the Server
Start the ASGI server using Uvicorn:
```powershell
uvicorn app.main:app --reload
```
The server will start at `http://127.0.0.1:8000`.

### Interacting with APIs
FastAPI automatically generates interactive Swagger API documentation. Open your browser and navigate to:
👉 **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**

---

## 4. API Documentation

### 1. Create a Short URL
- **Endpoint**: `POST /api/v1/shorten`
- **Request Body**:
  ```json
  {
    "original_url": "https://www.google.com",
    "custom_code": "google-home",         // Optional (3-30 alphanumeric characters)
    "expires_in_minutes": 60              // Optional (Mutually exclusive with expires_at)
  }
  ```
- **Response (`201 Created`)**:
  ```json
  {
    "short_code": "google-home",
    "original_url": "https://www.google.com",
    "short_url": "http://localhost:8000/r/google-home",
    "created_at": "2026-08-22T14:30:00.000Z",
    "expires_at": "2026-08-22T15:30:00.000Z"
  }
  ```

### 2. Redirect to Original URL
- **Endpoint**: `GET /r/{short_code}`
- **Response**: `307 Temporary Redirect` to the original URL.
- **Error Cases**:
  - `404 Not Found` if short code doesn't exist.
  - `410 Gone` if short code has expired.

### 3. Get Analytics
- **Endpoint**: `GET /api/v1/analytics/{short_code}`
- **Response (`200 OK`)**:
  ```json
  {
    "short_code": "google-home",
    "original_url": "https://www.google.com",
    "total_clicks": 1,
    "clicks_over_time": [
      { "date": "2026-08-22", "clicks": 1 }
    ],
    "referrers": {
      "t.co": 1
    },
    "browsers": {
      "Chrome": 1
    },
    "os_distribution": {
      "Windows 10/11": 1
    }
  }
  ```

### 4. Prune Expired Links
- **Endpoint**: `POST /api/v1/prune`
- **Response (`200 OK`)**:
  ```json
  {
    "pruned_count": 1
  }
  ```

---

## 5. Testing & Quality Gates

Our test suite uses `pytest` and evaluates all components in an in-memory database to avoid contaminating filesystem data.

### Running Tests
Execute the tests using:
```powershell
python -m pytest -v
```

---

## 6. AI-Assisted Engineering Workflow

This deliberately small, engineer-led workflow does **not** modify URLs or make autonomous application changes.

```
Requirement -> POST /engineering/analyze -> AIClient -> quality gate -> EngineeringRun
                                                        |                    |
                                                        +-> engineer reviews -+-> REVIEWED / REJECTED
```

`AIClient` is the application boundary and `GeminiAIClient` is a tiny Gemini REST adapter. Tests inject a deterministic fake client, so they never call Gemini.

### Optional provider configuration

The URL shortener and its tests need no API key. To enable Gemini for requirement analysis:

```bash
export GEMINI_API_KEY="your-key"
export GEMINI_MODEL="gemini-3.7-flash" # optional; choose a currently supported model
```

`gemini-3.7-flash` is the current configurable Flash default and supports structured JSON output. Without configuration, `POST /engineering/analyze` returns `503`; this keeps offline development deterministic. Gemini assists only with the requirement analysis—the engineer remains responsible for review and approval, and the system is not autonomous.

### Example

```bash
curl -X POST http://127.0.0.1:8000/engineering/analyze -H "Content-Type: application/json" \
  -d '{"requirement":"Build a URL shortener with analytics and rate limiting"}'
```

Representative response: `{"run_id":1,"status":"GENERATED","analysis":{"normalized_requirement":"Build a URL shortener with analytics and rate limiting.","tasks":[{"title":"Inspect routes","description":"Confirm API behavior."}],"acceptance_criteria":["Existing tests pass"],"risks_tradeoffs":["In-memory limits are process-local"]}}`. Each run stores the original requirement, result, timestamp, and `GENERATED` status. An engineer can mark it `REVIEWED` or `REJECTED` via `POST /engineering/runs/{run_id}/review`.

### Assignment fit and limitations

This demonstrates requirement understanding, task decomposition, prompt discipline, validation, testable AI integration, traceability, and explicit engineer ownership. It intentionally omits autonomous agents, workflow engines, vector stores, and retries. The minimal provider adapter is appropriate for an interview demo, not provider-level resiliency or a full audit platform.

---

## 6. Engineering Trade-offs & Limitations

1. **In-Memory Rate Limiting**:
   - *Trade-off*: We use a thread-safe in-memory sliding window counter. This guarantees zero-setup runnability for reviewers.
   - *Limitation*: If the server runs under multiple worker processes (e.g. gunicorn with multiple uvicorn workers) or in a distributed cluster, each process maintains its own rate limit counts.
   - *Production Solution*: Swap the implementation of `RateLimiterInterface` with a Redis backend (`redis-py`) using sorted sets (`ZADD` / `ZREMRANGEBYSCORE`).

2. **User-Agent Parsing**:
   - *Trade-off*: We wrote a custom regex-based parser in `utils.py` to keep the code fast and free of external library bloat.
   - *Limitation*: Extremely niche/custom User-Agent strings might fall back to "Unknown".
   - *Production Solution*: Integrate a mature parser like `ua-parser` or `user-agents` if comprehensive parsing is required.

3. **Pruning Method**:
   - *Trade-off*: Expirations are checked lazily on-access, and a clean-up API endpoint `POST /api/v1/prune` is provided for batch maintenance.
   - *Production Solution*: Run the pruning routine inside a cron task, a background daemon (like Celery Beat), or a serverless worker (AWS EventBridge + Lambda).
