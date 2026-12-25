"""Errors shared by every layer."""


class AgenticJadeError(Exception):
    """Base class for errors raised by this package."""


class InvalidProblem(AgenticJadeError, ValueError):
    """The problem definition or the run settings cannot be used."""


class AdvisorError(AgenticJadeError):
    """The advisor gave no usable answer. `permanent` means asking again in this run is pointless."""

    def __init__(self, message: str, *, permanent: bool = False) -> None:
        super().__init__(message)
        self.permanent = permanent


class SimulationFailed(AgenticJadeError):
    """Raise this from an objective when one candidate cannot be simulated. It counts as the worst value."""
