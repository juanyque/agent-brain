"""String-valued document enums on Python 3.10 and later."""
import sys

if sys.version_info >= (3, 11):
    from enum import StrEnum as StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        """All document members declare explicit string values."""

        __str__ = str.__str__
        __format__ = str.__format__
