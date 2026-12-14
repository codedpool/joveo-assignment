"""Typed errors. Nodes catch these and turn them into run warnings instead of crashing."""


class AgentError(Exception):
    """Base class for expected, recoverable failures."""


class OutOfScope(AgentError):
    """The request is not a hiring request this agent can research."""


class JobsError(AgentError):
    """The jobs API failed."""


class JobsTimeout(JobsError):
    pass


class JobsRateLimited(JobsError):
    pass


class JobsBadResponse(JobsError):
    pass


class BudgetExceeded(JobsError):
    """The Adzuna call budget (hard cap or per-run cap) is used up."""


class CacheMiss(JobsError):
    """cache_only mode and the request was never recorded."""


class LLMBudgetExceeded(AgentError):
    """Estimated OpenAI spend reached the configured hard cap."""
