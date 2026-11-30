"""Content-free Approval gate for fresh Conversation Agent runs."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID


class ApprovalRuntimeStatus(StrEnum):
    NONE = "NONE"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class ApprovalRuntimeCode(StrEnum):
    INVALID_APPROVAL_CONTEXT = "INVALID_APPROVAL_CONTEXT"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    APPROVAL_NOT_EXECUTABLE = "APPROVAL_NOT_EXECUTABLE"


class ApprovalRuntimeError(ValueError):
    def __init__(self, code: ApprovalRuntimeCode) -> None:
        self.code = code
        super().__init__(code.value)


@dataclass(frozen=True, slots=True)
class ApprovalRuntimeContext:
    """Typed gate metadata only; deliberately excludes human comments."""

    status: ApprovalRuntimeStatus = ApprovalRuntimeStatus.NONE
    approval_id: str | None = None
    requested_action: str | None = None

    def __post_init__(self) -> None:
        if self.status is ApprovalRuntimeStatus.NONE:
            if self.approval_id is not None or self.requested_action is not None:
                raise ApprovalRuntimeError(
                    ApprovalRuntimeCode.INVALID_APPROVAL_CONTEXT
                )
            return
        try:
            UUID(self.approval_id or "")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ApprovalRuntimeError(
                ApprovalRuntimeCode.INVALID_APPROVAL_CONTEXT
            ) from exc
        if (
            not isinstance(self.requested_action, str)
            or not self.requested_action.strip()
        ):
            raise ApprovalRuntimeError(
                ApprovalRuntimeCode.INVALID_APPROVAL_CONTEXT
            )


class ApprovalGate:
    """Fail closed before AgentExecutionContext construction or execution."""

    def require_executable(self, context: ApprovalRuntimeContext) -> None:
        if context.status is ApprovalRuntimeStatus.PENDING:
            raise ApprovalRuntimeError(ApprovalRuntimeCode.WAITING_APPROVAL)
        if context.status in {
            ApprovalRuntimeStatus.REJECTED,
            ApprovalRuntimeStatus.EXPIRED,
            ApprovalRuntimeStatus.CANCELLED,
        }:
            raise ApprovalRuntimeError(
                ApprovalRuntimeCode.APPROVAL_NOT_EXECUTABLE
            )


DEFAULT_APPROVAL_GATE = ApprovalGate()
