import pytest
from tenacity import retry, stop_after_attempt, wait_none

from imports.metrics import count_retry, retries


def test_each_retry_is_counted():
    # Given
    @retry(stop=stop_after_attempt(3), wait=wait_none(), before_sleep=count_retry, reraise=True)
    def read_catalogue() -> None:
        raise ValueError("broken catalogue")

    # When
    with pytest.raises(ValueError):
        read_catalogue()

    # Then
    assert retries["read_catalogue"] == 2
