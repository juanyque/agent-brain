"""Stdlib-only exhaustive matching for the Python 3.10 bootstrap and tests."""
import sys
from typing import NoReturn

if sys.version_info >= (3, 11):
    from typing import assert_never as assert_never
else:
    # Bootstrap runs before third-party packages are available.
    def assert_never(value: NoReturn) -> NoReturn:
        raise AssertionError(f"Expected unreachable code, but got: {value!r}")
