"""Decide what to do with a failed import."""
from enum import Enum

import requests


class Failure(Enum):
    TRANSIENT = "transient"
    PERMANENT = "permanent"


def classify(error: Exception) -> Failure:
    if isinstance(error, (requests.ConnectionError, requests.Timeout)):
        return Failure.TRANSIENT
    if isinstance(error, requests.HTTPError) and error.response is not None:
        status = error.response.status_code
        if status >= 500 or status in (408, 429):
            return Failure.TRANSIENT
    return Failure.PERMANENT
