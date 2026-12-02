"""
Uniform retry policy - HAR source par same number of tries.
(aapki requirement: "3 tries on every platform")
"""
import time
import functools

# Default3 - config se main.py me override hota hai
TRIES = 3
DELAY = 3  # seconds, exponential backoff


def set_policy(tries: int, delay: float):
    global TRIES, DELAY
    TRIES = max(1, int(tries))
    DELAY = max(1, int(delay))


def retry(fn=None, *, tries=None, exceptions=(Exception,)):
    """Decorator: har function par equal retries (default 3)."""

    def deco(f):
        @functools.wraps(f)
        def wrapper(*args, **kwargs):
            n = tries if tries is not None else TRIES
            delay = DELAY
            last = None
            for i in range(n):
                try:
                    return f(*args, **kwargs)
                except exceptions as e:
                    last = e
                    if i < n - 1:
                        print(f"  [retry] {f.__name__} attempt {i + 1}/{n} failed: "
                              f"{type(e).__name__}: {e} -> {delay}s baad dobara")
                        time.sleep(delay)
                        delay *= 2
            print(f"  [FAIL] {f.__name__} ne {n} tries me succeed nahi kiya: "
                  f"{type(last).__name__}: {last}")
            return None
        return wrapper

    if fn is not None:
        return deco(fn)
    return deco
