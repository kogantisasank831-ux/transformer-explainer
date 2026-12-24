"""Public, non-secret-bearing exception types."""


class RagError(Exception):
    """Base application error."""


class ConfigurationError(RagError):
    """Invalid or unsupported settings."""


class FeatureDisabled(RagError):
    """Operation requested for a disabled feature."""


class DependencyMissing(RagError):
    """An enabled integration needs its installation extra."""


class AccessDenied(RagError):
    """Missing trusted scope or disallowed operation."""


class GuardrailBlocked(RagError):
    """Request or response rejected by configured rules."""


class BudgetExceeded(RagError):
    """Request time or model dispatch budget exhausted."""


class IntegrationError(RagError):
    """External integration failed; inspect server-side diagnostics."""


class DocumentError(IntegrationError):
    """The document cannot be used as it was sent."""


class Busy(RagError):
    """Request capacity or the session is already in use; retry later."""
