"""Retry shim for notify - har notification bhi 3 tries karegi
(uniform retry policy - '3 tries on every platform')."""
import time
import functools
from scraper import retry


def notify_retry(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        delay = retry.DELAY
        last = None
        for i in range(retry.TRIES):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                last = e
                if i < retry.TRIES - 1:
                    print(f"  [retry] {fn.__name__} try {i+1}/{retry.TRIES}: {e}")
                    time.sleep(delay)
                    delay *= 2
        print(f"  [FAIL] {fn.__name__} after {retry.TRIES} tries: {last}")
        return False
    return wrapper
