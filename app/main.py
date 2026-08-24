from fastapi import FastAPI, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy.orm import Session
import datetime

from app import models, schemas, crud, database, config, rate_limiter, engineering
from app.ai_client import AIClient, AIConfigurationError, AIProviderError, get_ai_client
from app.database import engine, get_db

# Initialize database tables on startup
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=config.settings.PROJECT_NAME,
    version="1.0.0",
    description="A highly performant, production-grade URL Shortener service with click analytics and rate limiting."
)

@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """
    Translates ValueErrors (e.g. invalid custom code, invalid original URL format)
    into standard HTTP 400 Bad Request responses.
    """
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)}
    )

@app.exception_handler(RuntimeError)
async def runtime_error_handler(request: Request, exc: RuntimeError):
    """
    Translates RuntimeErrors (e.g., custom code collision retries exhausted)
    into standard HTTP 500 Internal Server Error responses.
    """
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": str(exc)}
    )


# --- Core APIs ---

@app.post(
    "/api/v1/shorten",
    response_model=schemas.URLResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limiter.RateLimiter())],
    summary="Shorten a URL",
    description="Accepts a long URL, validates its structure, and returns a shortened URL code. Optional custom slug and expiration settings are supported."
)
def shorten_url(url_in: schemas.URLCreate, db: Session = Depends(get_db)):
    db_url = crud.create_url(db=db, url_in=url_in)
    
    # Compute absolute URL for convenience
    short_url = f"{config.settings.BASE_URL.rstrip('/')}/r/{db_url.short_code}"
    
    return schemas.URLResponse(
        short_code=db_url.short_code,
        original_url=db_url.original_url,
        short_url=short_url,
        created_at=db_url.created_at,
        expires_at=db_url.expires_at
    )


@app.get(
    "/api/v1/analytics/{short_code}",
    response_model=schemas.AnalyticsResponse,
    summary="Get URL click analytics",
    description="Returns detailed access metrics for the given short URL code, including total clicks, browser/OS configurations, referring sources, and click timelines."
)
def get_url_analytics(short_code: str, db: Session = Depends(get_db)):
    db_url = crud.get_url_by_code(db=db, short_code=short_code)
    if not db_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"URL with code '{short_code}' not found."
        )
        
    return crud.get_analytics(db=db, url=db_url)


@app.post(
    "/api/v1/prune",
    summary="Garbage collect expired URLs",
    description="Forces a database pruning sequence to remove all expired URLs and cascade-delete their associated click history. Returns the count of deleted URLs."
)
def prune_expired_urls(db: Session = Depends(get_db)):
    deleted_count = crud.prune_expired_urls(db=db)
    return {"pruned_count": deleted_count}

# --- AI-assisted engineering workflow ---
@app.post("/engineering/analyze", response_model=schemas.EngineeringAnalysisResponse, status_code=status.HTTP_201_CREATED)
def analyze_engineering_requirement(request: schemas.EngineeringAnalyzeRequest, db: Session = Depends(get_db), client: AIClient = Depends(get_ai_client)):
    """Generate a reviewable engineering plan; no application changes are made."""
    try:
        return engineering.analyze_requirement(db, request.requirement, client)
    except (AIConfigurationError, AIProviderError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

@app.get("/engineering/runs/{run_id}", response_model=schemas.EngineeringRunResponse)
def get_engineering_run(run_id: int, db: Session = Depends(get_db)):
    run = crud.get_engineering_run(db, run_id)
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Engineering run not found.")
    return run

@app.post("/engineering/runs/{run_id}/review", response_model=schemas.EngineeringRunResponse)
def review_engineering_run(run_id: int, review: schemas.EngineeringReviewRequest, db: Session = Depends(get_db)):
    run = crud.get_engineering_run(db, run_id)
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Engineering run not found.")
    return crud.update_engineering_run_status(db, run, review.status)


# --- Redirection Endpoint ---

@app.get(
    "/r/{short_code}",
    summary="Redirect short code to destination",
    description="Resolves a short code, tracks referrer metadata asynchronously, and redirects the requester to the original destination."
)
def redirect_to_url(
    short_code: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    db_url = crud.get_url_by_code(db=db, short_code=short_code)
    if not db_url:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Short code '{short_code}' is invalid or has been removed."
        )
        
    # Check if URL is expired
    if crud.is_url_expired(db_url):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This short link has expired and is no longer accessible."
        )
        
    # Asynchronously record click stats to keep redirect response times instant
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    referrer = request.headers.get("referer") # HTTP header is spelled 'referer'
    
    background_tasks.add_task(
        crud.record_click,
        db=db,
        url_id=db_url.id,
        ip_address=client_ip,
        user_agent=user_agent,
        referrer=referrer
    )
    
    # HTTP 307 prevents browser caching to guarantee every click hits this handler
    return RedirectResponse(url=db_url.original_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
