"""Base reader abstraction for tablestack formats."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tablestack.models.tables import Tables

logger = logging.getLogger(__name__)


class BaseReader(ABC):
    """
    Abstract base class for all file readers.

    Attributes:
        supports_streams (bool): Whether `read()` also accepts readable
            file-like objects.  If False, `tablestack.read()` copies streams,
            URLs and lists of lines to a temporary file before calling
            `read()`.
    """

    supports_streams: bool = False

    @abstractmethod
    def read(self, path: Path, **kwargs: Any) -> Tables:
        """
        Reads a file into a Tables list.

        Args:
            path (Path): The Path object pointing to the file to be read.
                Readers with `supports_streams` set to True must also accept
                a readable file-like object in text or binary mode.
            **kwargs: Format-specific parameters (e.g., delimiter for CSV).

        Returns:
            Tables: A list of tables representing the read dataset(s).
        """

    def _validate_path(self, path: Path) -> None:
        """
        Validates that the file path exists and is a file.

        Args:
            path (Path): The file path to validate.

        Raises:
            FileNotFoundError: If the path does not exist.
            IsADirectoryError: If the path is a directory instead of a file.
        """
        if not path.exists():
            msg = f"File not found: {path}"
            logger.error("%s", msg)
            raise FileNotFoundError(msg)

        if path.is_dir():
            msg = f"Expected a file but found a directory: {path}"
            logger.error("%s", msg)
            raise IsADirectoryError(msg)
