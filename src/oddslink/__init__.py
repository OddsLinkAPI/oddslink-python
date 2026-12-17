"""Official Python client for the OddsLink API: odds from 50+ sportsbooks and
exchanges in one JSON API. https://oddslink.app"""

from . import models
from ._async_client import AsyncOddsLink
from ._client import OddsLink
from ._http import RateLimit
from ._replay import replay
from ._version import __version__
from .errors import (
    AllowanceSpentError,
    AmbiguousEventError,
    AuthenticationError,
    BadRequestError,
    InvalidBookmakerError,
    NotFoundError,
    OddsLinkConnectionError,
    OddsLinkError,
    OddsUnavailableError,
    PlanRequiredError,
    RateLimitError,
    ServerError,
    ValidationError,
)

__all__ = [
    "AllowanceSpentError",
    "AmbiguousEventError",
    "AsyncOddsLink",
    "AuthenticationError",
    "BadRequestError",
    "InvalidBookmakerError",
    "NotFoundError",
    "OddsLink",
    "OddsLinkConnectionError",
    "OddsLinkError",
    "OddsUnavailableError",
    "PlanRequiredError",
    "RateLimit",
    "RateLimitError",
    "ServerError",
    "ValidationError",
    "__version__",
    "models",
    "replay",
]
