"""Unified I/O interface for reading and writing tablestack datasets."""

from __future__ import annotations

import io
import logging
import os
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import IO, TYPE_CHECKING, Any
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname, urlopen

from .registry import get_reader, get_writer, supports_multi_sheet

# Imported strictly for static analysis to avoid runtime cycles
if TYPE_CHECKING:
    from tablestack.models.table import Table
    from tablestack.models.tables import Tables

logger = logging.getLogger(__name__)


# URL schemes that are fetched with urllib.  Other strings, including
# Windows paths like "C:\data.csv", are treated as local paths
_URL_SCHEME = re.compile(r"^(https?|ftp|file):", re.IGNORECASE)

SourceType = str | Path | IO[str] | IO[bytes] | Iterable[str]


def read(
    path: SourceType,
    format: str | None = None,
    sheets: list | None = None,
    timeout: float = 30,
    **kwargs: Any,
) -> Tables:
    """
    Reads a tablestack file, directory, URL, stream or list of lines into a
    Tables list.

    For single-file multi-sheet formats (e.g., .xlsx), reads all sheets
    from the file. For single-sheet formats (e.g., .csv), if the path points
    to a file, reads that single file. If the path points to a directory
    containing multiple files, reads all matching files into a list of tables.

    If `format` is not provided, it is inferred from the extension of the
    path, URL or stream name.  Lists of lines default to CSV.

    Args:
        path: The source to read.  May be
            - a path (str or Path) to a file or directory,
            - a URL (str), e.g. "https://example.com/data.csv".  "file:" URLs
              are treated as local paths,
            - a readable file-like object in text or binary mode, or
            - an iterable of lines (str), with or without line endings.
        format (Optional[str]): Optional format override (e.g. 'csv').
        sheets (Union[str, int]): Name or number of selected sheets to load.
        timeout (float): Timeout in seconds when fetching a URL.
        **kwargs: Additional keyword arguments passed to the specific reader.

    Returns:
        Tables: A list of tables representing the loaded dataset(s).

    Raises:
        ValueError: If format cannot be determined or reading fails.
        FileNotFoundError: If the specified path does not exist.
        OSError: If a URL cannot be fetched.
        TypeError: If `path` is of an unsupported type.
    """
    name: str | None = None
    stream: Any = None

    if isinstance(path, str) and _URL_SCHEME.match(path):
        parsed = urlparse(path)
        if parsed.scheme.lower() == "file":
            path = Path(url2pathname(parsed.path))
        else:
            name = PurePosixPath(unquote(parsed.path)).name or None
            format = format or _suffix_format(name)
            logger.info("Fetching '%s'", path)
            # The scheme is restricted to http(s) and ftp above
            with urlopen(path, timeout=timeout) as response:  # noqa: S310
                stream = io.BytesIO(response.read())

    if stream is None and isinstance(path, (str, os.PathLike)):
        collection = _read_path(Path(path), format, **kwargs)
    else:
        if stream is None:
            if hasattr(path, "read"):
                stream = path
                stream_name = getattr(path, "name", None)
                if isinstance(stream_name, str):
                    name = Path(stream_name).name
                    format = format or _suffix_format(name)
            elif isinstance(path, Iterable) and not isinstance(
                path, (bytes, bytearray)
            ):
                stream = io.StringIO(
                    "".join(
                        line if line.endswith(("\n", "\r")) else line + "\n"
                        for line in path
                    )
                )
                format = format or "csv"
            else:
                raise TypeError(
                    "Expected a path, URL, file-like object or iterable of "
                    f"lines, got {type(path).__name__}"
                )
        collection = _read_stream(stream, format, name, **kwargs)

    if sheets:
        tables = collection.__class__()
        for sheet in sheets:
            tables.append(collection[sheet])
        collection = tables

    return collection


def _suffix_format(name: str | None) -> str | None:
    """Returns the format inferred from the suffix of `name`, or None."""
    suffix = PurePosixPath(name).suffix if name else ""
    return suffix.lstrip(".").lower() or None


def _split_dir(path: Path, fmt: str) -> Path | None:
    """
    Returns the directory that `write()` creates when writing multiple
    tables to `path` in a single-table format, if it exists and contains
    files of format `fmt`.  Otherwise returns None.
    """
    if not path.suffix or not fmt:
        return None
    directory = path.with_suffix("")
    if directory.is_dir() and any(directory.glob(f"*.{fmt}")):
        return directory
    return None


def _read_path(file_path: Path, format: str | None, **kwargs: Any) -> Tables:
    """Reads a local file or directory."""
    if file_path.exists() and not file_path.is_dir():
        # An existing file always takes precedence
        target_path = file_path
        split_dir = _split_dir(
            file_path, format or file_path.suffix.lstrip(".").lower()
        )
        if split_dir is not None:
            logger.warning(
                "Both '%s' and directory '%s' exist. Reading the file. "
                "Remove one of them, or read the directory directly, to "
                "avoid ambiguity.",
                file_path,
                split_dir,
            )
    elif file_path.is_dir():
        target_path = file_path
    elif file_path.suffix and file_path.with_suffix("").is_dir():
        # Directory named after the file stem, as created when writing
        # multiple tables to a single-table format
        target_path = file_path.with_suffix("")
    else:
        logger.error("Path not found: '%s'", file_path)
        raise FileNotFoundError(f"Path not found: '{file_path}'")

    # Resolve format from override or file extension (matches write logic)
    actual_fmt = format or file_path.suffix.lstrip(".").lower()

    if not actual_fmt:
        raise ValueError(
            "Could not determine format from path. "
            "Please explicitly provide 'format'."
        )

    reader = get_reader(actual_fmt)

    if not target_path.is_dir():
        logger.info("Reading file '%s' as format '%s'", file_path, actual_fmt)
        return reader.read(file_path, **kwargs)

    # Directory loading logic for multi-file format support
    logger.info(
        "Reading directory '%s' for format '%s'", target_path, actual_fmt
    )
    matching_files = sorted(target_path.glob(f"*.{actual_fmt}"))

    if not matching_files:
        raise ValueError(
            f"No matching '.{actual_fmt}' files found in directory "
            f"'{target_path}'."
        )

    collection: Any = None
    for sub_file in matching_files:
        sub_tables = reader.read(sub_file, **kwargs)
        if collection is None:
            collection = sub_tables.__class__()
        for table in sub_tables.tables:
            collection.append(table)
    return collection


def _read_stream(
    stream: Any, format: str | None, name: str | None, **kwargs: Any
) -> Tables:
    """Reads a file-like object.  `name` is the file name, if known."""
    if not format:
        raise ValueError(
            "Could not determine format of stream. "
            "Please explicitly provide 'format'."
        )
    reader = get_reader(format)
    logger.info("Reading %s as format '%s'", name or "stream", format)

    if getattr(reader, "supports_streams", False):
        collection = reader.read(stream, **kwargs)
    else:
        # The reader only reads files.  Copy the stream to a temporary file
        data = stream.read()
        if isinstance(data, str):
            data = data.encode(kwargs.get("encoding", "utf-8"))
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpfile = Path(tmpdir) / f"{Path(name or 'stream').stem}.{format}"
            tmpfile.write_bytes(data)
            collection = reader.read(tmpfile, **kwargs)

    # Name single tables after the stream, as for files
    if name and not supports_multi_sheet(format):
        for table in collection:
            if table.name is None:
                table.name = Path(name).stem
    return collection


def write(
    data: Table | Tables,
    path: str | Path | None = None,
    format: str | None = None,
    sheet: str | int | None = None,
    **kwargs: Any,
) -> str | None:
    """
    Writes a Table or Tables object to a file or string.

    If a Tables list is written to a format that does not support
    multiple sheets (e.g., 'csv') and a file path is provided, a directory
    matching the base file name will be created to store individual files.

    Args:
        data (Union[Table, Tables]): The dataset to write.
        path (Optional[Union[str, Path]]): Destination path.
            If None, returns string.
        format (Optional[str]): Format identifier (e.g., 'csv', 'json').
        sheet (Optional[str | int]): Sheet name or number to write.
        **kwargs: Additional parameters passed to writer.

    Returns:
        Optional[str]: Serialized string if path is None, else None.
    """
    if sheet:
        data = data[sheet]  # type: ignore[assignment]

    out_path = Path(path) if path is not None else None

    if out_path is None and format is None:
        raise ValueError(
            "You must specify 'format' (e.g., 'csv', 'json') "
            "when path is None."
        )

    actual_fmt = format or (
        out_path.suffix.lstrip(".").lower() if out_path else ""
    )

    writer = get_writer(actual_fmt)

    if out_path is not None and not supports_multi_sheet(actual_fmt):
        tables_list = getattr(data, "tables", None)
        if tables_list is not None:
            target_dir = (
                out_path.with_suffix("") if out_path.suffix else out_path
            )
            if out_path.suffix and out_path.is_file():
                logger.warning(
                    "File '%s' exists and will take precedence over the "
                    "directory '%s' when reading '%s'. Remove the file, or "
                    "read the directory directly.",
                    out_path,
                    target_dir,
                    out_path,
                )

            logger.warning(
                "Format '%s' does not support multiple tables. A directory "
                "'%s' will be created containing the individual tables.",
                actual_fmt,
                target_dir,
            )
            logger.info(
                "Splitting data into individual '%s' files in directory '%s'",
                actual_fmt,
                target_dir,
            )

            target_dir.mkdir(parents=True, exist_ok=True)
            for table in tables_list:
                table_name = table.name or "sheet"
                split_path = target_dir / f"{table_name}.{actual_fmt}"
                writer.write(table, split_path, **kwargs)
            return None

    if out_path is not None:
        if not supports_multi_sheet(actual_fmt):
            split_dir = _split_dir(out_path, actual_fmt)
            if split_dir is not None:
                logger.warning(
                    "Directory '%s' from an earlier write exists. It is "
                    "ignored when reading '%s', since the file takes "
                    "precedence. Remove the directory to avoid ambiguity.",
                    split_dir,
                    out_path,
                )
        logger.info(
            "Writing data to '%s' as format '%s'", out_path, actual_fmt
        )
    else:
        logger.info("Serializing data to string as format '%s'", actual_fmt)

    return writer.write(data, out_path, **kwargs)
