"""Trusted, deterministic Review Mode configuration and Skill composition."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from .professional_policy import ProfessionalSkillPolicy


_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
_VERSION = re.compile(r"^v[1-9][0-9]*\.[0-9]+$")
_MAX_CUSTOM_TOPICS = 8
_MAX_CUSTOM_TOPIC_LENGTH = 120
_MAX_CUSTOM_TOPICS_LENGTH = 600


class ReviewMode(StrEnum):
    COMPREHENSIVE = "comprehensive"
    PARTY_A = "party_a"
    PARTY_B = "party_b"
    CLAUSE_FOCUSED = "clause_focused"
    CUSTOM = "custom"


class ReviewPerspective(StrEnum):
    NEUTRAL = "neutral"
    PARTY_A = "party_a"
    PARTY_B = "party_b"


class ReviewScopeBehavior(StrEnum):
    ALL_SKILL_DIMENSIONS = "all_skill_dimensions"
    SELECTED_SKILL_DIMENSIONS = "selected_skill_dimensions"
    CUSTOM_USER_SCOPE = "custom_user_scope"


class ReviewModeStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class ReviewModeResolutionCode(StrEnum):
    REVIEW_MODE_NOT_FOUND = "REVIEW_MODE_NOT_FOUND"
    REVIEW_MODE_VERSION_NOT_FOUND = "REVIEW_MODE_VERSION_NOT_FOUND"
    REVIEW_MODE_NOT_ACTIVE = "REVIEW_MODE_NOT_ACTIVE"
    FOCUS_DIMENSIONS_REQUIRED = "FOCUS_DIMENSIONS_REQUIRED"
    INVALID_FOCUS_DIMENSION = "INVALID_FOCUS_DIMENSION"
    CUSTOM_TOPICS_REQUIRED = "CUSTOM_TOPICS_REQUIRED"
    INVALID_CUSTOM_TOPICS = "INVALID_CUSTOM_TOPICS"


class ReviewModeDefinitionError(ValueError):
    """Raised when trusted Review Mode configuration is invalid."""


class ReviewModeResolutionError(LookupError):
    """Stable fail-closed Review Mode resolution error."""

    def __init__(self, code: ReviewModeResolutionCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class ReviewModeDefinition:
    mode_id: ReviewMode
    version: str
    name: str
    perspective: ReviewPerspective
    scope_behavior: ReviewScopeBehavior
    recommendation_policy: tuple[str, ...]
    requires_focus_dimensions: bool
    allows_custom_topics: bool
    status: ReviewModeStatus

    def __post_init__(self) -> None:
        if not isinstance(self.mode_id, ReviewMode):
            raise ReviewModeDefinitionError("mode_id is invalid")
        if _VERSION.fullmatch(self.version) is None:
            raise ReviewModeDefinitionError("version is invalid")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ReviewModeDefinitionError("name is invalid")
        if not isinstance(self.perspective, ReviewPerspective):
            raise ReviewModeDefinitionError("perspective is invalid")
        if not isinstance(self.scope_behavior, ReviewScopeBehavior):
            raise ReviewModeDefinitionError("scope_behavior is invalid")
        if (
            not self.recommendation_policy
            or len(self.recommendation_policy) != len(set(self.recommendation_policy))
            or any(_IDENTIFIER.fullmatch(item) is None for item in self.recommendation_policy)
        ):
            raise ReviewModeDefinitionError("recommendation_policy is invalid")
        if not isinstance(self.requires_focus_dimensions, bool):
            raise ReviewModeDefinitionError("requires_focus_dimensions is invalid")
        if not isinstance(self.allows_custom_topics, bool):
            raise ReviewModeDefinitionError("allows_custom_topics is invalid")
        if not isinstance(self.status, ReviewModeStatus):
            raise ReviewModeDefinitionError("status is invalid")


class ReviewModeRegistry:
    """Configuration registry only; it never executes an Agent."""

    def __init__(self, definitions: tuple[ReviewModeDefinition, ...]) -> None:
        self._definitions: dict[tuple[ReviewMode, str], ReviewModeDefinition] = {}
        for definition in definitions:
            key = (definition.mode_id, definition.version)
            if key in self._definitions:
                raise ReviewModeDefinitionError("duplicate Review Mode definition")
            self._definitions[key] = definition

    def get(
        self,
        mode_id: ReviewMode | str,
        version: str,
    ) -> ReviewModeDefinition | None:
        mode = _parse_mode(mode_id)
        return self._definitions.get((mode, version)) if mode is not None else None

    def exists(self, mode_id: ReviewMode | str, version: str | None = None) -> bool:
        mode = _parse_mode(mode_id)
        if mode is None:
            return False
        if version is None:
            return any(key[0] is mode for key in self._definitions)
        return (mode, version) in self._definitions

    def list(self) -> tuple[ReviewModeDefinition, ...]:
        return tuple(
            self._definitions[key]
            for key in sorted(self._definitions, key=lambda item: (item[0].value, item[1]))
        )


@dataclass(frozen=True, slots=True)
class ResolvedReviewMode:
    definition: ReviewModeDefinition
    focus_dimensions: tuple[str, ...] = ()
    custom_topics: tuple[str, ...] = ()
    mapped_custom_dimensions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReviewExecutionPolicy:
    """Immutable, trusted composition of one Skill and one Review Mode."""

    skill_id: str
    skill_version: str
    review_mode: ReviewMode
    review_mode_version: str
    perspective: ReviewPerspective
    effective_review_dimensions: tuple[str, ...]
    effective_risk_taxonomy: tuple[str, ...]
    contract_retrieval_scope: tuple[str, ...]
    legal_scope: tuple[str, ...]
    recommendation_focus: tuple[str, ...]
    authorized_recommendation_policy: tuple[str, ...]
    custom_topics: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.review_mode, ReviewMode):
            raise ReviewModeDefinitionError("review_mode is invalid")
        if not isinstance(self.perspective, ReviewPerspective):
            raise ReviewModeDefinitionError("perspective is invalid")
        if _VERSION.fullmatch(self.skill_version) is None:
            raise ReviewModeDefinitionError("skill_version is invalid")
        if _VERSION.fullmatch(self.review_mode_version) is None:
            raise ReviewModeDefinitionError("review_mode_version is invalid")
        for field in (
            "effective_review_dimensions",
            "effective_risk_taxonomy",
            "contract_retrieval_scope",
            "legal_scope",
            "recommendation_focus",
            "authorized_recommendation_policy",
        ):
            values = getattr(self, field)
            if len(values) != len(set(values)):
                raise ReviewModeDefinitionError(f"{field} contains duplicates")

    def to_dict(self) -> dict[str, object]:
        return {
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "review_mode": self.review_mode.value,
            "review_mode_version": self.review_mode_version,
            "perspective": self.perspective.value,
            "effective_review_dimensions": list(self.effective_review_dimensions),
            "effective_risk_taxonomy": list(self.effective_risk_taxonomy),
            "contract_retrieval_scope": list(self.contract_retrieval_scope),
            "legal_scope": list(self.legal_scope),
            "recommendation_focus": list(self.recommendation_focus),
            "authorized_recommendation_policy": list(self.authorized_recommendation_policy),
            "custom_topics": list(self.custom_topics),
        }


class ReviewModeResolver:
    """Resolve explicit Review Mode input and compose it within Skill bounds."""

    def __init__(self, registry: ReviewModeRegistry) -> None:
        self._registry = registry

    def resolve(
        self,
        *,
        mode_id: ReviewMode | str,
        mode_version: str,
        skill_policy: ProfessionalSkillPolicy,
        focus_dimensions: tuple[str, ...] | list[str] | None = None,
        custom_topics: tuple[str, ...] | list[str] | None = None,
    ) -> ResolvedReviewMode:
        if not isinstance(skill_policy, ProfessionalSkillPolicy):
            raise TypeError("skill_policy must be a ProfessionalSkillPolicy")
        mode = _parse_mode(mode_id)
        if mode is None or not self._registry.exists(mode):
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.REVIEW_MODE_NOT_FOUND
            )
        if not isinstance(mode_version, str) or not self._registry.exists(mode, mode_version):
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.REVIEW_MODE_VERSION_NOT_FOUND
            )
        definition = self._registry.get(mode, mode_version)
        assert definition is not None
        if definition.status is not ReviewModeStatus.ACTIVE:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.REVIEW_MODE_NOT_ACTIVE
            )

        focus = _normalize_focus_dimensions(focus_dimensions)
        if definition.requires_focus_dimensions and not focus:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.FOCUS_DIMENSIONS_REQUIRED
            )
        if focus and definition.scope_behavior is not ReviewScopeBehavior.SELECTED_SKILL_DIMENSIONS:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION
            )
        if any(item not in skill_policy.review_dimensions for item in focus):
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION
            )

        topics = _normalize_custom_topics(custom_topics)
        if definition.allows_custom_topics and not topics:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.CUSTOM_TOPICS_REQUIRED
            )
        if topics and not definition.allows_custom_topics:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS
            )
        mapped = _map_custom_topics(topics, skill_policy.review_dimensions)
        return ResolvedReviewMode(
            definition=definition,
            focus_dimensions=focus,
            custom_topics=topics,
            mapped_custom_dimensions=mapped,
        )

    def compose(
        self,
        skill_policy: ProfessionalSkillPolicy,
        resolved_mode: ResolvedReviewMode,
    ) -> ReviewExecutionPolicy:
        if not isinstance(skill_policy, ProfessionalSkillPolicy):
            raise TypeError("skill_policy must be a ProfessionalSkillPolicy")
        if not isinstance(resolved_mode, ResolvedReviewMode):
            raise TypeError("resolved_mode must be a ResolvedReviewMode")
        definition = resolved_mode.definition
        if definition.scope_behavior is ReviewScopeBehavior.SELECTED_SKILL_DIMENSIONS:
            dimensions = resolved_mode.focus_dimensions
        elif definition.scope_behavior is ReviewScopeBehavior.CUSTOM_USER_SCOPE:
            dimensions = resolved_mode.mapped_custom_dimensions
        else:
            dimensions = skill_policy.review_dimensions
        dimension_set = set(dimensions)
        effective_risks = tuple(
            risk
            for dimension, risk in zip(
                skill_policy.review_dimensions,
                skill_policy.risk_taxonomy,
                strict=True,
            )
            if dimension in dimension_set
        )
        contract_scope = _contract_scope_for_dimensions(skill_policy, dimensions)
        return ReviewExecutionPolicy(
            skill_id=skill_policy.skill_id,
            skill_version=skill_policy.skill_version,
            review_mode=definition.mode_id,
            review_mode_version=definition.version,
            perspective=definition.perspective,
            effective_review_dimensions=dimensions,
            effective_risk_taxonomy=effective_risks,
            contract_retrieval_scope=contract_scope,
            legal_scope=skill_policy.legal_retrieval_scope,
            recommendation_focus=definition.recommendation_policy,
            authorized_recommendation_policy=skill_policy.recommendation_policy,
            custom_topics=resolved_mode.custom_topics,
        )


def _parse_mode(value: ReviewMode | str) -> ReviewMode | None:
    if isinstance(value, ReviewMode):
        return value
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    try:
        return ReviewMode(normalized)
    except ValueError:
        return None


def _normalize_focus_dimensions(
    values: tuple[str, ...] | list[str] | None,
) -> tuple[str, ...]:
    if values is None:
        return ()
    if not isinstance(values, (tuple, list)):
        raise ReviewModeResolutionError(
            ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION
        )
    normalized: list[str] = []
    for value in values:
        if not isinstance(value, str) or _IDENTIFIER.fullmatch(value.strip()) is None:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION
            )
        item = value.strip()
        if item in normalized:
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_FOCUS_DIMENSION
            )
        normalized.append(item)
    return tuple(normalized)


def _normalize_custom_topics(
    values: tuple[str, ...] | list[str] | None,
) -> tuple[str, ...]:
    if values is None:
        return ()
    if not isinstance(values, (tuple, list)) or len(values) > _MAX_CUSTOM_TOPICS:
        raise ReviewModeResolutionError(
            ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS
        )
    normalized: list[str] = []
    for value in values:
        if not isinstance(value, str):
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS
            )
        item = " ".join(value.split())
        if (
            not item
            or len(item) > _MAX_CUSTOM_TOPIC_LENGTH
            or any(ord(char) < 32 for char in item)
            or item in normalized
        ):
            raise ReviewModeResolutionError(
                ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS
            )
        normalized.append(item)
    if sum(len(item) for item in normalized) > _MAX_CUSTOM_TOPICS_LENGTH:
        raise ReviewModeResolutionError(
            ReviewModeResolutionCode.INVALID_CUSTOM_TOPICS
        )
    return tuple(normalized)


_CUSTOM_TOPIC_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("数据处理", ("data_protection",)),
    ("数据保护", ("data_protection",)),
    ("data protection", ("data_protection",)),
    ("数据删除", ("data_return_or_deletion", "termination")),
    ("数据返还", ("data_return_or_deletion", "termination")),
    ("data deletion", ("data_return_or_deletion", "termination")),
    ("责任上限", ("liability",)),
    ("liability", ("liability",)),
    ("付款", ("payment",)),
    ("payment", ("payment",)),
    ("终止", ("termination",)),
    ("termination", ("termination",)),
    ("保密", ("confidentiality_obligation",)),
    ("confidential", ("confidentiality_obligation",)),
    ("验收", ("acceptance",)),
    ("acceptance", ("acceptance",)),
)


def _map_custom_topics(
    topics: tuple[str, ...],
    allowed_dimensions: tuple[str, ...],
) -> tuple[str, ...]:
    matched: set[str] = set()
    for topic in topics:
        folded = topic.casefold()
        for token, dimensions in _CUSTOM_TOPIC_ALIASES:
            if token.casefold() in folded:
                matched.update(dimensions)
    return tuple(item for item in allowed_dimensions if item in matched)


_DIMENSION_SCOPE: dict[str, tuple[str, ...]] = {
    "payment": ("payment_terms", "acceptance_payment"),
    "sla": ("service_levels",),
    "auto_renewal": ("renewal_suspension",),
    "service_suspension": ("renewal_suspension",),
    "liability": ("liability_indemnity", "breach_liability"),
    "indemnity": ("liability_indemnity", "indemnity_ip"),
    "intellectual_property": ("ip_data", "exceptions_ip", "indemnity_ip"),
    "data_protection": ("ip_data",),
    "termination": ("termination_data_exit", "termination_dispute"),
    "data_return_or_deletion": ("termination_data_exit",),
    "dispute": ("dispute", "termination_dispute"),
    "definition_of_confidential_information": ("confidential_definition",),
    "confidentiality_obligation": ("confidential_definition", "permitted_use_disclosure"),
    "permitted_use": ("permitted_use_disclosure",),
    "permitted_disclosure": ("permitted_use_disclosure",),
    "exceptions": ("exceptions_ip",),
    "duration": ("duration_return",),
    "return_or_destruction": ("duration_return",),
    "breach": ("breach_remedies", "breach_liability"),
    "remedies": ("breach_remedies",),
    "scope": ("scope_delivery",),
    "delivery": ("scope_delivery",),
    "acceptance": ("acceptance_payment",),
    "change_control": ("change_control",),
}


def _contract_scope_for_dimensions(
    policy: ProfessionalSkillPolicy,
    dimensions: tuple[str, ...],
) -> tuple[str, ...]:
    selected: set[str] = set()
    for dimension in dimensions:
        selected.update(_DIMENSION_SCOPE.get(dimension, ()))
    return tuple(item for item in policy.contract_retrieval_scope if item in selected)


_DEFINITIONS = (
    ReviewModeDefinition(
        ReviewMode.COMPREHENSIVE, "v1.0", "Comprehensive Review",
        ReviewPerspective.NEUTRAL, ReviewScopeBehavior.ALL_SKILL_DIMENSIONS,
        ("balanced_contract_risk_remediation",), False, False, ReviewModeStatus.ACTIVE,
    ),
    ReviewModeDefinition(
        ReviewMode.PARTY_A, "v1.0", "Party A Review",
        ReviewPerspective.PARTY_A, ReviewScopeBehavior.ALL_SKILL_DIMENSIONS,
        ("protect_party_a_benefits", "reduce_party_a_risk_exposure"),
        False, False, ReviewModeStatus.ACTIVE,
    ),
    ReviewModeDefinition(
        ReviewMode.PARTY_B, "v1.0", "Party B Review",
        ReviewPerspective.PARTY_B, ReviewScopeBehavior.ALL_SKILL_DIMENSIONS,
        ("control_party_b_liability", "preserve_party_b_operational_flexibility"),
        False, False, ReviewModeStatus.ACTIVE,
    ),
    ReviewModeDefinition(
        ReviewMode.CLAUSE_FOCUSED, "v1.0", "Clause Focused Review",
        ReviewPerspective.NEUTRAL, ReviewScopeBehavior.SELECTED_SKILL_DIMENSIONS,
        ("limit_recommendations_to_effective_dimensions",),
        True, False, ReviewModeStatus.ACTIVE,
    ),
    ReviewModeDefinition(
        ReviewMode.CUSTOM, "v1.0", "Custom Review",
        ReviewPerspective.NEUTRAL, ReviewScopeBehavior.CUSTOM_USER_SCOPE,
        ("address_user_scope_within_skill_policy",),
        False, True, ReviewModeStatus.ACTIVE,
    ),
)


DEFAULT_REVIEW_MODE_REGISTRY = ReviewModeRegistry(_DEFINITIONS)
DEFAULT_REVIEW_MODE_RESOLVER = ReviewModeResolver(DEFAULT_REVIEW_MODE_REGISTRY)
