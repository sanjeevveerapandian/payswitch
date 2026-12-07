"""Exponential backoff with jitter: the same policy as the switch's RetryPolicy in Java.

Before retry n (n = 1, 2, ...) wait base * multiplier^(n-1), then nudge it randomly by +-jitter:
    base 1s, x2, jitter 0.2:  retry 1 after ~1s (0.8-1.2), retry 2 after ~2s (1.6-2.4), retry 3 after ~4s ...
Backoff gives a struggling provider time to recover; jitter stops many clients retrying at the same instant.
"""

from dataclasses import dataclass


@dataclass(frozen=True)          # a small immutable value class: Python's closest thing to a Java record
class RetryPolicy:
    max_retries: int
    base_seconds: float
    multiplier: float
    jitter: float

    def delay_before_retry(self, retry_number: int, random_0_to_1: float) -> float:
        """Seconds to wait before retry number `retry_number` (1-based). random 0.5 = no jitter."""
        planned = self.base_seconds * self.multiplier ** (retry_number - 1)
        nudge = 1.0 + self.jitter * (2.0 * random_0_to_1 - 1.0)
        return planned * nudge
