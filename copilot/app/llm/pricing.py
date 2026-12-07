"""Cost of one call, from its token counts and the configured prices.

Decimal, not float: like money in PaySwitch, a cost is added up thousands of times for the daily budget,
and float sums drift (0.1 + 0.2 != 0.3). Decimal is Python's BigDecimal.
"""

from decimal import Decimal

from app.config import ModelPrice

ONE_MILLION = Decimal(1_000_000)


def cost_usd(price: ModelPrice, input_tokens: int, output_tokens: int) -> Decimal:
    """Example: 1,000 input tokens at $0.30/M and 500 output tokens at $2.50/M = $0.0003 + $0.00125 = $0.00155."""
    return (Decimal(input_tokens) * price.input_per_million
            + Decimal(output_tokens) * price.output_per_million) / ONE_MILLION
