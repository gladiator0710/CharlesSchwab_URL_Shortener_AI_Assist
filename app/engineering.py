"""Engineer-led workflow: ask, validate, then persist an AI analysis."""
from typing import Any
from pydantic import ValidationError
from sqlalchemy.orm import Session
from app import crud, schemas
from app.ai_client import AIClient

def analyze_requirement(db: Session, requirement: str, client: AIClient) -> schemas.EngineeringAnalysisResponse:
    raw_result: dict[str, Any] = client.analyze_requirement(requirement)
    try:
        analysis = schemas.EngineeringAnalysis.model_validate(raw_result)
    except ValidationError as exc:
        run = crud.create_engineering_run(db, requirement, {"raw_result": raw_result, "validation_errors": exc.errors()}, "REJECTED")
        raise ValueError(f"AI output failed the engineering quality gate (run {run.id}): {exc.errors()}") from exc
    run = crud.create_engineering_run(db, requirement, analysis.model_dump(mode="json"), "GENERATED")
    return schemas.EngineeringAnalysisResponse(run_id=run.id, status=run.status, analysis=analysis)
