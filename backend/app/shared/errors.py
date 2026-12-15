class RuleViolation(Exception):
    """A business rule blocked the request. The API returns it as a 409 with this message."""


class NotFound(Exception):
    """The requested record does not exist. The API returns a 404."""


class StepFailed(Exception):
    """A pipeline step failed with a message the owner can act on."""


class TimedOut(StepFailed):
    """An outside program took too long. Asking again often works."""


class InvalidAnswer(StepFailed):
    """A model broke the schema or a rule twice."""


class AnswerTooLong(StepFailed):
    """An answer hit the token ceiling of its role."""


class OutOfTokens(StepFailed):
    """The token budget of a video is used up."""


class Cancelled(Exception):
    """The owner cancelled the video while a step was running."""
