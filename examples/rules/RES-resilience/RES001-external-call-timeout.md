---
id: RES001
title: External calls never wait forever
source: https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
severity: medium
applies_when: >
  Python code makes or configures a call to an external system:
  HTTP, database, Kafka, Redis, gRPC, a raw socket, or a subprocess
  that talks to one.
status: draft
---

## Rule

Every call to an external system has a bounded wait: a timeout on the call, on the client it goes through, or around it.

## Why

A dependency that hangs must not hang the service with it. Without a bound, one slow peer holds a worker, a connection or a consumer partition indefinitely.

## Violation

A call that can block with no upper bound, where nothing on the call, its client or its caller sets one:

- `requests.get/post/...` or `requests.Session().request(...)` without `timeout=` (requests has no default).
- `urllib.request.urlopen(...)` without `timeout=`.
- `redis.Redis(...)` or `redis.asyncio.Redis(...)` without `socket_timeout=`, on redis-py before 8.0 (later versions have a default).
- A gRPC stub call without `timeout=`.
- Kafka `producer.flush()` with no argument (waits forever by default).
- `socket.create_connection(...)` without a timeout and no `settimeout(...)` before use.
- Any client where the timeout is explicitly disabled (`timeout=None` on httpx, `socket_timeout=None` passed on purpose).

## Not a violation

- A library default that is already bounded: httpx defaults to 5 seconds, redis-py 8.0 and later to 5 seconds, `aiohttp.ClientSession` to 300 seconds total.
- A timeout set once on a shared client the call goes through; it doesn't have to be repeated on every request.
- A bound around the call: `asyncio.timeout(...)`, `asyncio.wait_for(...)`, or a worker framework deadline the code relies on and that is visible in the same module.
- Test code calling a mock transport, a fake or a local test server.
- A call that is not external: an in-process function, a local file, a Unix tool with no network.
- A timeout taken from settings, even if the default is large: the value is a tuning decision.

## Examples

Bad:

```python
response = requests.get(f"{base_url}/v1/domains/{domain}")
```

Fixed:

```python
response = requests.get(f"{base_url}/v1/domains/{domain}", timeout=settings.http_timeout_seconds)
```

Looks bad, but is fine (httpx is bounded by default, and this client sets its own anyway):

```python
client = httpx.Client(base_url=base_url, timeout=10.0)
...
response = client.get(f"/v1/domains/{domain}")
```
