"""A throttle for sign-in attempts.

Without one, nothing stops a script trying passwords against a known email
address as fast as the network allows; twelve wrong passwords in a row were
answered with twelve plain 401s. bcrypt makes each guess slow, which helps,
but it does not make guessing stop.

Scope, stated plainly: this counts attempts in this process's memory. It is
the right size for how MoneySmart runs now (one web service), and it is not a
substitute for a shared store once there is more than one instance - each
would then keep its own count. It is also not a defence against a large
distributed attack. It stops the obvious case: one source grinding away at one
account.
"""

import time
from collections import defaultdict, deque
from threading import Lock

# Five misses in fifteen minutes, then a fifteen-minute lockout for that
# combination. A person who has genuinely forgotten which password they used
# gets five tries; a script gets five tries per window as well.
MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
LOCKOUT_SECONDS = 15 * 60

_failures: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def _prune(attempts: deque[float], now: float) -> None:
    while attempts and now - attempts[0] > WINDOW_SECONDS:
        attempts.popleft()


def seconds_until_allowed(key: str) -> int:
    """0 when the caller may try again, otherwise how long they must wait."""
    now = time.monotonic()
    with _lock:
        attempts = _failures[key]
        _prune(attempts, now)
        if len(attempts) < MAX_FAILURES:
            return 0
        waited = now - attempts[-1]
        return max(1, int(LOCKOUT_SECONDS - waited)) if waited < LOCKOUT_SECONDS else 0


def record_failure(key: str) -> None:
    now = time.monotonic()
    with _lock:
        attempts = _failures[key]
        _prune(attempts, now)
        attempts.append(now)


def clear(key: str) -> None:
    """Called after a successful sign-in, so one bad day costs nothing later."""
    with _lock:
        _failures.pop(key, None)


def reset_all() -> None:
    """For tests, so one test's failures cannot lock out another's."""
    with _lock:
        _failures.clear()
