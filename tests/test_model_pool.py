"""Free-tier failover pool: how long a model is left alone after an error (no network)."""
from google.genai import errors

from app import agent


def _err(code, message, details=None):
    body = {"code": code, "message": message}
    if details:
        body["details"] = details
    return agent._gemini_error(errors.APIError(code, {"error": body}))


def test_short_retry_delays_are_honoured():
    assert _err(429, "Please retry in 17.25s.").bench_s == 17.75
    assert _err(429, "Please retry in 42s").bench_s == 42.5


def test_long_retry_delays_are_capped_so_the_pool_recovers():
    """A 429 once asked for ~15 h while the model kept answering; that emptied the pool for the day."""
    assert _err(429, "Quota exceeded. Please retry in 15h17m3s.").bench_s == agent.MAX_BENCH_S + 0.5
    retry_info = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "55004s"}]
    assert _err(429, "x", retry_info).bench_s == agent.MAX_BENCH_S + 0.5


def test_overload_is_a_short_bench():
    assert _err(503, "This model is currently experiencing high demand.").bench_s == 90
