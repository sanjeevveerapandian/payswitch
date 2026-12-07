from decimal import Decimal

from app.config import ModelPrice
from app.llm.pricing import cost_usd
from app.llm.retry import RetryPolicy


def test_cost_for_known_token_counts():
    price = ModelPrice(input_per_million=Decimal("0.30"), output_per_million=Decimal("2.50"))
    # 1,000 in x $0.30/M = $0.0003; 500 out x $2.50/M = $0.00125
    assert cost_usd(price, 1_000, 500) == Decimal("0.00155")
    assert cost_usd(price, 1_000_000, 1_000_000) == Decimal("2.80")
    assert cost_usd(price, 0, 0) == Decimal(0)


def test_cost_is_exact_decimal_not_float():
    price = ModelPrice(input_per_million=Decimal("0.1"), output_per_million=Decimal("0.2"))
    # The float trap: 0.1 + 0.2 = 0.30000000000000004. With Decimal it is exactly 0.3.
    assert cost_usd(price, 1_000_000, 1_000_000) == Decimal("0.3")


def test_backoff_grows_exponentially_and_jitter_stays_in_bounds():
    policy = RetryPolicy(max_retries=4, base_seconds=1.0, multiplier=2.0, jitter=0.2)
    assert [policy.delay_before_retry(n, 0.5) for n in (1, 2, 3, 4)] == [1.0, 2.0, 4.0, 8.0]
    assert policy.delay_before_retry(2, 0.0) == 1.6      # -20%
    assert abs(policy.delay_before_retry(2, 0.999999) - 2.4) < 1e-5   # +20%
