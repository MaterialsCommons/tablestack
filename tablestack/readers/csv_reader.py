"""CSV format reader implementation."""

import csv
import io
import logging
import re
from pathlib import Path
from typing import Any

import tablestack.models
import tablestack.utils

from .base import BaseReader

logger = logging.getLogger(__name__)

#: Number of characters used for detecting the CSV dialect
SNIFF_SAMPLE_SIZE = 4096

#: Default delimiters considered when detecting the CSV dialect
SNIFF_DELIMITERS = ",;\t "


def csvsniff(
    sample: str, delimiters: str = SNIFF_DELIMITERS, complete: bool = False
) -> type[csv.Dialect]:
    """
    Detects the CSV dialect of `sample` by counting fields per line.

    This is a fallback for `csv.Sniffer`, which often fails on files with
    quoted text containing delimiters.  For each combination of quote
    character and delimiter, quoted fields are removed and the number of
    fields per line is counted.  Of the combinations giving the same number
    of fields on every line, the one with most fields is selected.

    Args:
        sample: The beginning of the CSV text.
        delimiters: Candidate delimiters.
        complete: Whether `sample` holds the whole text.  If False, the last
            line is ignored since it might be truncated.

    Returns:
        A `csv.Dialect` subclass.

    Raises:
        csv.Error: If the dialect cannot be determined.
    """
    # Determine line terminator
    if "\r\n" in sample:
        linesep = "\r\n"
    else:
        linesep = "\n" if sample.count("\n") >= sample.count("\r") else "\r"

    lines = sample.split(linesep)
    if not complete or not lines[-1]:
        del lines[-1]  # skip last line since it might be truncated
    lines = [ln for ln in lines if ln]
    if not lines:
        raise csv.Error("No complete line within sample")

    candidate_delims = [d for d in delimiters if d in lines[0]]
    quotes = [q for q in "\"'" if q in sample] or ['"']

    # Map (quote, delimiter) pairs giving the same number of fields on
    # every line to that number of fields
    nfields: dict[tuple[str, str], int] = {}
    for q in quotes:
        for d in candidate_delims:
            qe, de = re.escape(q), re.escape(d)
            # A quoted field, possibly with doubled quote characters
            quoted = f"{qe}(?:[^{qe}]|{qe}{qe})*{qe}"
            counts = set()
            for ln in lines:
                # Empty quoted fields, since they may contain delimiters
                ln = re.sub(f"(?:^|(?<={de})){quoted}(?={de}|$)", "", ln)
                counts.add(len(ln.split(d)))
            if len(counts) == 1:
                nfields[(q, d)] = counts.pop()

    if not nfields:
        raise csv.Error("Could not determine delimiter")
    quote, delim = max(nfields, key=lambda k: nfields[k])

    class Dialect(csv.Dialect):
        """Dialect detected by csvsniff()."""

        _name = "csvsniff"
        delimiter = delim
        doublequote = True  # quote chars inside quotes are duplicated
        lineterminator = linesep
        quotechar = quote
        quoting = csv.QUOTE_MINIMAL
        skipinitialspace = False  # don't ignore spaces after a delimiter
        strict = False  # be permissive on malformed csv input

    return Dialect


def sniff(
    sample: str, delimiters: str = SNIFF_DELIMITERS, complete: bool = False
) -> type[csv.Dialect]:
    """
    Detects the CSV dialect of `sample`.

    Tries `csv.Sniffer` first, and falls back to `csvsniff()`.

    Args:
        sample: The beginning of the CSV text.
        delimiters: Candidate delimiters.
        complete: Whether `sample` holds the whole text.

    Returns:
        A `csv.Dialect` subclass.

    Raises:
        csv.Error: If the dialect cannot be determined.
    """
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=delimiters)
    except csv.Error:
        return csvsniff(sample, delimiters=delimiters, complete=complete)

    # csv.Sniffer sets doublequote=False if the sample contains no doubled
    # quote characters, which breaks parsing if they occur later in the file.
    # Without an escape character, doubled quotes (RFC 4180) is the only
    # sensible way to quote quote characters.
    if not dialect.doublequote and dialect.escapechar is None:
        dialect.doublequote = True
    return dialect


class CSVReader(BaseReader):
    """Reads Comma-Separated Values (CSV) files."""

    supports_streams = True

    def _sniff_dialect(
        self, f: Any, source: Any, delimiters: str, kwargs: dict
    ) -> None:
        """Helper to detect the CSV dialect of the seekable text stream `f`."""
        sample = f.read(SNIFF_SAMPLE_SIZE)
        f.seek(0)
        header = sample.splitlines()[0] if sample.strip() else ""
        if header and not any(d in header for d in delimiters):
            # A single column.  The delimiter does not matter, so keep the
            # default dialect without warning
            logger.debug("No delimiter in header of %s, single column", source)
            return
        try:
            kwargs["dialect"] = sniff(
                sample,
                delimiters=delimiters,
                complete=len(sample) < SNIFF_SAMPLE_SIZE,
            )
            logger.debug("Successfully sniffed dialect for %s", source)
        except csv.Error as e:
            logger.warning(
                "Could not sniff dialect for %s, using the default (comma "
                "separated) dialect: %s",
                source,
                e,
            )

    def _open(self, path: Any, encoding: str) -> Any:
        """Returns a seekable text stream for a path or file-like object."""
        if isinstance(path, Path):
            return open(path, encoding=encoding, newline="")
        data = path.read()
        if isinstance(data, bytes):
            data = data.decode(encoding)
        return io.StringIO(data, newline="")

    def _read_rows(
        self, f: Any, table_name: str | None, infer_types: bool, kwargs: dict
    ) -> tablestack.models.Table:
        """Helper to iterate through CSV rows and populate the Table."""
        reader = csv.reader(f, **kwargs)
        try:
            headers = next(reader)
        except StopIteration:
            headers = []

        table = tablestack.models.Table(name=table_name, headers=headers)
        for row in reader:
            table.append_row(row)

        if infer_types:
            tablestack.utils.infer_and_cast_types(table)

        return table

    def read(
        self,
        path: Any,
        sniff_dialect: bool = True,
        sniff_delimiters: str = SNIFF_DELIMITERS,
        infer_types: bool = True,
        **kwargs: Any,
    ) -> tablestack.models.Tables:
        """
        Reads a CSV file into a Tables list containing exactly one Table.

        Args:
            path (Path | IO): Path to the CSV file, or a readable file-like
                object in text or binary mode.
            sniff_dialect (bool, optional): If True, attempts to automatically
                detect the delimiter and quote rules, using python's built-in
                csv.Sniffer with `csvsniff()` as fallback.  Ignored if
                `dialect` is given. Defaults to True.
            sniff_delimiters (str, optional): Delimiters considered when
                sniffing the dialect. Defaults to comma, semicolon, tab
                and space.
            infer_types (bool, optional): If True, automatically infers and
                casts data types (e.g., numbers, booleans) across all rows.
                Defaults to True.
            **kwargs: Standard parameters accepted by `csv.reader` (e.g.,
                delimiter), and `encoding` (default "utf-8"), which is used
                for files and binary streams.

        Returns:
            tablestack.models.Tables: A list containing a single Table
                representing the CSV.
        """
        encoding = kwargs.pop("encoding", "utf-8")
        table_name: str | None
        if isinstance(path, Path):
            self._validate_path(path)
            table_name = path.stem
        else:
            name = getattr(path, "name", None)
            table_name = Path(name).stem if isinstance(name, str) else None
        collection = tablestack.models.Tables()

        try:
            with self._open(path, encoding) as f:
                if sniff_dialect and "dialect" not in kwargs:
                    self._sniff_dialect(f, path, sniff_delimiters, kwargs)

                table = self._read_rows(f, table_name, infer_types, kwargs)
                collection.append(table)

        except UnicodeDecodeError as e:
            msg = (
                f"Encoding error reading '{path}'. Try specifying a "
                f"different encoding (e.g., encoding='latin-1'). Details: {e}"
            )
            logger.error("%s", msg)
            raise ValueError(msg) from e
        except csv.Error as e:
            msg = f"Malformed CSV file '{path}'. Details: {e}"
            logger.error("%s", msg)
            raise ValueError(msg) from e

        return collection
