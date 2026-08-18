"""Minimal Agent Core v2 exception hierarchy."""


class AgentCoreError(RuntimeError):
    """Base class for safe Agent Core failures."""

    error_code = "agent_core_error"


class AgentPlanningError(AgentCoreError):
    """Raised when a plan is invalid or violates runtime policy."""

    error_code = "agent_planning_error"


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
