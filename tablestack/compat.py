"""Compatibility helpers for supporting multiple Python versions."""

import sys

__all__ = ["deprecated"]

if sys.version_info >= (3, 13):
    from warnings import deprecated
else:  # pragma: no cover
    import functools
    import warnings
    from collections.abc import Callable
    from typing import Any, TypeVar

    _F = TypeVar("_F", bound=Callable[..., Any])

    class deprecated:  # noqa: N801  (mirrors warnings.deprecated)
        """
        Minimal backport of `warnings.deprecated` (PEP 702) for Python < 3.13.

        Decorated callables emit `category` (DeprecationWarning by default)
        with `message` each time they are called.
        """

        def __init__(
            self,
            message: str,
            /,
            *,
            category: type[Warning] | None = DeprecationWarning,
            stacklevel: int = 1,
        ) -> None:
            self.message = message
            self.category = category
            self.stacklevel = stacklevel

        def __call__(self, func: _F) -> _F:
            if self.category is None:
                func.__deprecated__ = self.message  # type: ignore[attr-defined]
                return func

            msg, category = self.message, self.category
            stacklevel = self.stacklevel + 1

            @functools.wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                warnings.warn(msg, category=category, stacklevel=stacklevel)
                return func(*args, **kwargs)

            wrapper.__deprecated__ = msg  # type: ignore[attr-defined]
            return wrapper  # type: ignore[return-value]
