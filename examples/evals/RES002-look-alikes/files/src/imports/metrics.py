"""Count retries for the dashboard."""
from collections import Counter

from tenacity import RetryCallState

retries: Counter[str] = Counter()


def count_retry(state: RetryCallState) -> None:
    retries[state.fn.__name__] += 1
