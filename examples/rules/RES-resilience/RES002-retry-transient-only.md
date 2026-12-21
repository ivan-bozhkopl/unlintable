---
id: RES002
title: Retry only transient failures
source: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
severity: medium
applies_when: >
  Python code retries an operation: a retry decorator (tenacity,
  backoff, stamina), a retry loop, an HTTP adapter with a retry
  policy, or re-queueing a message to try it again.
status: draft
---

## Rule

A retry fires only on failures that may succeed on the next attempt (connection errors, timeouts, 5xx, 429, 408), never on failures that will fail again the same way (other 4xx, validation errors, parse errors, missing data).

## Why

A retry is for a blip. Retrying a business failure never succeeds: it multiplies load on a peer that already answered, delays the real error, and can turn one bad message into a retry storm.

## Violation

A retry whose condition includes non-transient failures:

- A tenacity `@retry` with no `retry=` predicate (tenacity retries every exception by default), or `retry=retry_if_exception_type(Exception)`.
- `backoff.on_exception(backoff.expo, Exception, ...)` or another catch-all exception type.
- Retrying on `httpx.HTTPStatusError` or `requests.HTTPError` for every status, including 4xx.
- A retry loop around `raise_for_status()` that tries again regardless of status.
- Retrying on `ValueError`, `KeyError`, `json.JSONDecodeError`, `pydantic.ValidationError` or a domain "not found" / "invalid" error.
- Re-queueing a Kafka message for any exception, including a validation failure of the message itself.

## Not a violation

- A predicate that narrows to transient failures, such as `retry_if_exception_type((httpx.TransportError, httpx.TimeoutException))`, or a function that retries an `HTTPStatusError` only for 5xx, 429 or 408.
- A broad `except` that classifies and re-raises: it retries only what it judged transient.
- A single dispatcher that classifies failures and retries only the retriable class.
- `urllib3.Retry` or `requests` adapter policies whose `status_forcelist` holds only 5xx/429/408 codes. Their default has no status-based retries and is fine.
- Retry counts, backoff shapes and jitter values: those are tuning.
- Test code exercising retry behaviour.

## Examples

Bad (tenacity's default retries everything, including a 404 or a malformed response):

```python
@tenacity.retry(stop=tenacity.stop_after_attempt(5), wait=tenacity.wait_exponential())
def fetch_whois(domain: str) -> dict:
    response = client.get(f"/whois/{domain}")
    response.raise_for_status()
    return response.json()
```

Fixed:

```python
def is_transient(error: BaseException) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code >= 500 or error.response.status_code in (408, 429)
    return isinstance(error, httpx.TransportError)


@tenacity.retry(retry=tenacity.retry_if_exception(is_transient),
                stop=tenacity.stop_after_attempt(5), wait=tenacity.wait_exponential())
def fetch_whois(domain: str) -> dict:
    response = client.get(f"/whois/{domain}")
    response.raise_for_status()
    return response.json()
```

Looks bad, but is fine (the broad `except` retries only after classifying, and re-raises the rest):

```python
for attempt in range(max_retries + 1):
    try:
        return send(payload)
    except Exception as error:
        if not is_transient(error) or attempt == max_retries:
            raise
        time.sleep(backoff_seconds(attempt))
```
