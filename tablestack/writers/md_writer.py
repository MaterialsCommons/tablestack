"""Markdown writer implementation."""

import logging
from pathlib import Path
from typing import Any

import tablestack.models

from .base import BaseWriter

logger = logging.getLogger(__name__)


class MDWriter(BaseWriter):
    """Writes tablestack data strictly to aligned Markdown tables."""

    def write(
        self,
        data: tablestack.models.Table | tablestack.models.Tables,
        path: Path | None = None,
        **kwargs: Any,
    ) -> str | None:
        """
        Writes tablestack data as visually aligned Markdown.

        Args:
            data (Union[tablestack.models.Table, tablestack.models.Tables]):
                The dataset to export.
            path (Optional[Path], optional): Output destination path.
                If None, returns the MD string.
            **kwargs: Supports custom 'encoding' keyword argument (defaults to
                utf-8).

        Returns:
            Optional[str]: The MD string if path is None, else None.

        Raises:
            IsADirectoryError: If the path provided is a directory.
            PermissionError: If the file lacks write permissions.
        """
        self._validate_write_path(path)
        collection = self._ensure_tables(data)
        out_str = str(collection)

        if path is None:
            return out_str

        self._ensure_directory(path)
        encoding = kwargs.pop("encoding", "utf-8")

        try:
            with open(path, mode="w", encoding=encoding) as f:
                f.write(out_str + "\n")
        except PermissionError as e:
            self._handle_write_error(path, e)

        return None
