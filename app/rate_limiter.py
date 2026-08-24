import time
import threading
from typing import Dict, List, Protocol
from fastapi import HTTPException, Request, status
from app.config import settings

class RateLimiterInterface(Protocol):
    """
    Protocol to define rate limiting contracts, allowing seamless transition
    between in-memory limiting (dev) and Redis-based limiting (prod).
    """
    def is_rate_limited(self, client_id: str, limit: int, window_seconds: int) -> bool:
        ...

class InMemorySlidingWindowLimiter(RateLimiterInterface):
    """
    Thread-safe in-memory sliding window rate limiter.
    """
    def __init__(self):
        self._requests: Dict[str, List[float]] = {}
        self._lock = threading.Lock()

    def is_rate_limited(self, client_id: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        cutoff = now - window_seconds
        
        with self._lock:
            # Retrieve timestamps for this client and filter out expired ones
            user_timestamps = self._requests.get(client_id, [])
            valid_timestamps = [t for t in user_timestamps if t > cutoff]
            
            if len(valid_timestamps) >= limit:
                # Update with trimmed list and reject request
                self._requests[client_id] = valid_timestamps
                return True
            
            # Record current request timestamp
            valid_timestamps.append(now)
            self._requests[client_id] = valid_timestamps
            return False

# Global instance of the rate limiter
_global_limiter = InMemorySlidingWindowLimiter()

class RateLimiter:
    """
    FastAPI dependency injection wrapper for sliding window rate limiting.
    Can be parameterized at router level.
    """
    def __init__(self, requests: int = settings.RATE_LIMIT_REQUESTS, window_seconds: int = settings.RATE_LIMIT_WINDOW_SECONDS):
        self.requests = requests
        self.window_seconds = window_seconds

    async def __call__(self, request: Request):
        # Extract client IP supporting reverse proxies
        client_ip = "127.0.0.1"
        if "x-forwarded-for" in request.headers:
            client_ip = request.headers["x-forwarded-for"].split(",")[0].strip()
        elif "x-real-ip" in request.headers:
            client_ip = request.headers["x-real-ip"].strip()
        elif request.client and request.client.host:
            client_ip = request.client.host
            
        if _global_limiter.is_rate_limited(client_ip, self.requests, self.window_seconds):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Limit is {self.requests} requests per {self.window_seconds} seconds."
            )
