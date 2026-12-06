"""
Tabular Data IO Module

This module provides a unified interface for reading, manipulating, and writing
tablestack data across multiple file formats (CSV, Excel, JSON).

It strictly returns a `Tables` collection when reading, ensuring predictable
behavior regardless of whether the source file contains one or many datasets.
"""

import logging
from importlib.metadata import PackageNotFoundError, version

from .io import read, write
from .models import Table, Tables

try:
    # Version recorded when the package was installed (derived from the
    # git tag by hatch-vcs at build time)
    __version__ = version("tablestack")
except PackageNotFoundError:  # pragma: no cover
    # Running from a source tree that has not been installed
    __version__ = "0.0.0+unknown"

logger = logging.getLogger(__name__)

__all__ = [
    "Table",
    "Tables",
    "read",
    "write",
    "__version__",
]
