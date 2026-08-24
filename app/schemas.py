from pydantic import BaseModel, HttpUrl, Field, field_validator, ConfigDict
from typing import Optional, List, Dict, Any, Literal
import datetime
import re

class URLCreate(BaseModel):
    original_url: str = Field(..., description="The long URL to shorten")
    custom_code: Optional[str] = Field(None, description="Optional custom back-half (slug)")
    expires_in_minutes: Optional[int] = Field(None, description="Optional relative expiration time in minutes")
    expires_at: Optional[datetime.datetime] = Field(None, description="Optional absolute UTC expiration timestamp")

    @field_validator("original_url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        # Normalization and syntax validation
        v_stripped = v.strip()
        # Basic regex check for http/https prefix
        if not re.match(r"^https?://", v_stripped, re.IGNORECASE):
            raise ValueError("URL must start with http:// or https://")
        
        # Check overall length and structure
        if len(v_stripped) > 2048:
            raise ValueError("URL is too long (max 2048 characters)")
        return v_stripped

    @field_validator("custom_code")
    @classmethod
    def validate_custom_code(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v_stripped = v.strip()
        if not (3 <= len(v_stripped) <= 30):
            raise ValueError("Custom code must be between 3 and 30 characters")
        if not re.match(r"^[a-zA-Z0-9_-]+$", v_stripped):
            raise ValueError("Custom code must only contain letters, numbers, hyphens (-), and underscores (_)")
        return v_stripped

    @field_validator("expires_in_minutes")
    @classmethod
    def validate_expires_in(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("expires_in_minutes must be greater than 0")
        return v


class URLResponse(BaseModel):
    short_code: str
    original_url: str
    short_url: str
    created_at: datetime.datetime
    expires_at: Optional[datetime.datetime]

    model_config = ConfigDict(from_attributes=True)


class ClickDetail(BaseModel):
    clicked_at: datetime.datetime
    referrer: Optional[str] = "Direct"
    browser: Optional[str] = "Unknown"
    os: Optional[str] = "Unknown"

    model_config = ConfigDict(from_attributes=True)


class AnalyticsResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    clicks_over_time: List[Dict[str, Any]]
    referrers: Dict[str, int]
    browsers: Dict[str, int]
    os_distribution: Dict[str, int]

class EngineeringAnalyzeRequest(BaseModel):
    requirement: str = Field(..., min_length=10, max_length=5000)

class EngineeringTask(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)

class EngineeringAnalysis(BaseModel):
    normalized_requirement: str = Field(..., min_length=1)
    assumptions: List[str] = Field(default_factory=list)
    tasks: List[EngineeringTask] = Field(..., min_length=1)
    task_dependencies: List[str] = Field(default_factory=list)
    acceptance_criteria: List[str] = Field(..., min_length=1)
    risks_tradeoffs: List[str] = Field(..., min_length=1)
    validation_suggestions: List[str] = Field(default_factory=list)

class EngineeringAnalysisResponse(BaseModel):
    run_id: int
    status: Literal["GENERATED", "REVIEWED", "REJECTED"]
    analysis: EngineeringAnalysis

class EngineeringRunResponse(BaseModel):
    id: int
    original_requirement: str
    generated_result: Dict[str, Any]
    status: Literal["GENERATED", "REVIEWED", "REJECTED"]
    created_at: datetime.datetime
    model_config = ConfigDict(from_attributes=True)

class EngineeringReviewRequest(BaseModel):
    status: Literal["REVIEWED", "REJECTED"]
