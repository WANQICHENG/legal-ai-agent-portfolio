"""Minimal Agent Core v2 exception hierarchy."""


class AgentCoreError(RuntimeError):
    """Base class for safe Agent Core failures."""

    error_code = "agent_core_error"


class AgentCoreExecutionError(AgentCoreError):
    """Raised when the integrated graph cannot produce a verified result."""

    error_code = "agent_core_execution_error"


class AgentReportAdapterError(AgentCoreError):
    """Raised when verified output cannot be safely mapped to a public report."""

    error_code = "agent_report_adapter_error"


class AgentPlanningError(AgentCoreError):
    """Raised when a plan is invalid or violates runtime policy."""

    error_code = "agent_planning_error"


class AgentEvidenceError(AgentCoreError):
    """Raised when trusted tool evidence cannot be collected or validated."""

    error_code = "agent_evidence_error"


class AgentReasoningError(AgentCoreError):
    """Raised when the reasoner returns invalid structured candidates."""

    error_code = "agent_reasoning_error"


class AgentVerificationError(AgentCoreError):
    """Raised when semantic verification output is structurally invalid."""

    error_code = "agent_verification_error"


class AgentSkillIntegrationError(AgentCoreError):
    """Raised when deterministic Skill selection or execution is invalid."""

    error_code = "agent_skill_integration_error"


class AgentToolError(AgentCoreError):
    """Base class for tool lookup, validation, or execution failures."""

    error_code = "agent_tool_error"


class AgentToolNotFoundError(AgentToolError):
    """Raised when a requested tool is not registered."""

    error_code = "agent_tool_not_found"


class AgentToolNotAllowedError(AgentToolError):
    """Raised when the active skill profile does not allow a tool."""

    error_code = "agent_tool_not_allowed"


class AgentToolBudgetExceededError(AgentToolError):
    """Raised before a tool call would exceed the trusted runtime budget."""

    error_code = "agent_tool_budget_exceeded"
