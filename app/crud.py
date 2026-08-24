from sqlalchemy.orm import Session
from sqlalchemy import func
import datetime
from typing import Optional, Dict, Any, List
from app import models, schemas, utils

def get_url_by_code(db: Session, short_code: str) -> Optional[models.URL]:
    """
    Retrieves the URL model instance matching the short_code.
    """
    return db.query(models.URL).filter(models.URL.short_code == short_code).first()

def is_url_expired(url: models.URL) -> bool:
    """
    Checks if a URL has expired.
    """
    if url.expires_at:
        # Normalize to offset-aware UTC if the expires_at is timezone-aware
        now = datetime.datetime.now(datetime.timezone.utc)
        expires_at_utc = url.expires_at
        if expires_at_utc.tzinfo is None:
            # If naive, assume it's stored in UTC
            expires_at_utc = expires_at_utc.replace(tzinfo=datetime.timezone.utc)
        return now > expires_at_utc
    return False

def create_url(db: Session, url_in: schemas.URLCreate) -> models.URL:
    """
    Creates a new short URL entry in the database.
    If custom_code is provided, verifies its uniqueness.
    Otherwise, generates a secure random code and handles collision retries.
    """
    # Calculate expiration time
    expires_at = None
    if url_in.expires_at:
        expires_at = url_in.expires_at
    elif url_in.expires_in_minutes:
        expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=url_in.expires_in_minutes)

    # Handle custom slug
    if url_in.custom_code:
        # Check if already exists
        existing = get_url_by_code(db, url_in.custom_code)
        if existing:
            raise ValueError(f"Custom code '{url_in.custom_code}' is already taken.")
        
        db_url = models.URL(
            original_url=url_in.original_url,
            short_code=url_in.custom_code,
            expires_at=expires_at,
            is_custom=True
        )
        db.add(db_url)
        db.commit()
        db.refresh(db_url)
        return db_url

    # Generate random code with collision resolution loop
    max_retries = 5
    for attempt in range(max_retries):
        code = utils.generate_random_code(length=6)
        existing = get_url_by_code(db, code)
        if not existing:
            db_url = models.URL(
                original_url=url_in.original_url,
                short_code=code,
                expires_at=expires_at,
                is_custom=False
            )
            db.add(db_url)
            db.commit()
            db.refresh(db_url)
            return db_url
            
    raise RuntimeError("Failed to generate a unique short code. Please try again.")

def record_click(db: Session, url_id: int, ip_address: Optional[str], user_agent: Optional[str], referrer: Optional[str]) -> models.Click:
    """
    Logs a redirection event in the database for analytics.
    """
    browser, os = utils.parse_user_agent(user_agent)
    
    # Normalize referrer
    normalized_referrer = "Direct"
    if referrer:
        referrer_stripped = referrer.strip()
        if referrer_stripped:
            # Extract domain if it looks like a URL
            domain_match = func.coalesce(referrer_stripped) # placeholder-like check
            # We can extract domain in python to keep database operations simple
            from urllib.parse import urlparse
            parsed = urlparse(referrer_stripped)
            if parsed.netloc:
                normalized_referrer = parsed.netloc
            else:
                normalized_referrer = referrer_stripped

    db_click = models.Click(
        url_id=url_id,
        ip_address=ip_address,
        user_agent=user_agent,
        referrer=normalized_referrer,
        browser=browser,
        os=os
    )
    db.add(db_click)
    db.commit()
    db.refresh(db_click)
    return db_click

def get_analytics(db: Session, url: models.URL) -> Dict[str, Any]:
    """
    Aggregates click analytics for a specific URL.
    Returns counts over time, browsers, OSs, and referrers.
    """
    clicks = db.query(models.Click).filter(models.Click.url_id == url.id).all()
    
    total_clicks = len(clicks)
    
    # Aggregations in Python to remain DB dialect agnostic
    referrers: Dict[str, int] = {}
    browsers: Dict[str, int] = {}
    os_dist: Dict[str, int] = {}
    
    # Daily time series aggregation: Map YYYY-MM-DD -> Count
    time_series: Dict[str, int] = {}

    for click in clicks:
        # Referrer
        ref = click.referrer or "Direct"
        referrers[ref] = referrers.get(ref, 0) + 1
        
        # Browser & OS
        b = click.browser or "Unknown"
        browsers[b] = browsers.get(b, 0) + 1
        
        o = click.os or "Unknown"
        os_dist[o] = os_dist.get(o, 0) + 1
        
        # Time Series (group by Date format YYYY-MM-DD)
        date_str = click.clicked_at.strftime("%Y-%m-%d")
        time_series[date_str] = time_series.get(date_str, 0) + 1

    # Format time series as a list of sorted dicts
    sorted_time_series = [
        {"date": date_key, "clicks": time_series[date_key]}
        for date_key in sorted(time_series.keys())
    ]

    return {
        "short_code": url.short_code,
        "original_url": url.original_url,
        "total_clicks": total_clicks,
        "clicks_over_time": sorted_time_series,
        "referrers": referrers,
        "browsers": browsers,
        "os_distribution": os_dist
    }

def prune_expired_urls(db: Session) -> int:
    """
    Deletes expired URLs from the database. Clicks will cascade delete automatically.
    Returns the count of deleted URLs.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    expired_urls = db.query(models.URL).filter(models.URL.expires_at < now).all()
    count = len(expired_urls)
    
    for url in expired_urls:
        db.delete(url)
        
    db.commit()
    return count

def create_engineering_run(db: Session, requirement: str, result: Dict[str, Any], status: str) -> models.EngineeringRun:
    run = models.EngineeringRun(original_requirement=requirement, generated_result=result, status=status)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run

def get_engineering_run(db: Session, run_id: int) -> Optional[models.EngineeringRun]:
    return db.query(models.EngineeringRun).filter(models.EngineeringRun.id == run_id).first()

def update_engineering_run_status(db: Session, run: models.EngineeringRun, status: str) -> models.EngineeringRun:
    run.status = status
    db.commit()
    db.refresh(run)
    return run
