"""Metadata-only routes; no model, retrieval, or Agent dependency."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from legal_skills.review_types import review_types, resolve_review_type
from legal_skills.resolver import SkillResolutionError
from legal_skills.review_mode import ReviewModeResolutionError
from legal_skills.product_integration import ProductReviewError

router = APIRouter(prefix="/agent/skill/review-types", tags=["review-types"])


class ReviewTypeSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_mode: str = Field(min_length=1, max_length=40)
    focus_dimensions: list[str] = Field(default_factory=list, max_length=20)


@router.get("")
async def list_review_types() -> list[dict[str, object]]:
    return review_types()


@router.post("/{review_type_id}/selection")
async def select_review_type(review_type_id: str, request: ReviewTypeSelectionRequest) -> dict[str, object]:
    try:
        return resolve_review_type(review_type_id, request.review_mode, tuple(request.focus_dimensions))
    except (SkillResolutionError, ReviewModeResolutionError, ProductReviewError, ValueError) as exc:
        code = exc.code.value if hasattr(exc, "code") else str(exc)
        raise HTTPException(status_code=400, detail={"code": code}) from exc
