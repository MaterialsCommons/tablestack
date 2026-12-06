"""Excel format reader implementation."""

import importlib
import io
import logging
import warnings
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import tablestack.models
import tablestack.utils

from .base import BaseReader

logger = logging.getLogger(__name__)


def _load_openpyxl() -> tuple[Any, Any, Any]:
    """Retrieves the openpyxl module, its invalid-file exception class and
    its `range_boundaries()` function if openpyxl is installed."""
    try:
        mod = importlib.import_module("openpyxl")
        exc = importlib.import_module(
            "openpyxl.utils.exceptions"
        ).InvalidFileException
        range_boundaries = importlib.import_module(
            "openpyxl.utils.cell"
        ).range_boundaries
        return mod, exc, range_boundaries
    except ImportError:
        return None, Exception, None


_OPENPYXL, _INVALID_FILE_EXCEPTION, _RANGE_BOUNDARIES = _load_openpyxl()


def _is_empty(value: Any) -> bool:
    """Returns whether a cell value is empty (None or a blank string)."""
    return value is None or (isinstance(value, str) and not value.strip())


class ExcelReader(BaseReader):
    """Reads Microsoft Excel (.xlsx, .xlsm) files."""

    supports_streams = True

    def _parse_cellrange(
        self, cellrange: str | None
    ) -> tuple[int | None, int | None, int | None, int | None]:
        """
        Converts an Excel cell range to (min_row, max_row, min_col, max_col).

        Unbounded limits (e.g. the rows of "A:C") are returned as None.

        Raises:
            ValueError: If `cellrange` is not a valid Excel cell range.
        """
        if cellrange is None:
            return None, None, None, None
        try:
            min_col, min_row, max_col, max_row = _RANGE_BOUNDARIES(
                cellrange.upper()
            )
        except (ValueError, TypeError) as e:
            msg = (
                f"Invalid cell range '{cellrange}'. Expected Excel notation "
                "such as 'A1:C4', 'A:C' or '1:4'."
            )
            logger.error("%s", msg)
            raise ValueError(msg) from e
        return min_row, max_row, min_col, max_col

    def _convert_sheet_to_table(
        self,
        sheet: Any,
        sheet_name: str,
        infer_types: bool,
        cellrange: str | None = None,
        stop_at_empty_row: bool = False,
        stop_at_empty_header: bool = False,
    ) -> tablestack.models.Table:
        """Helper to extract rows and headers from an openpyxl sheet."""
        min_row, max_row, min_col, max_col = self._parse_cellrange(cellrange)
        rows = sheet.iter_rows(
            min_row=min_row,
            max_row=max_row,
            min_col=min_col,
            max_col=max_col,
            values_only=True,
        )

        if max_col is None:
            # In read-only mode, rows are not padded to a common width if
            # the file lacks (correct) sheet dimensions.  Pad them to the
            # width of the widest row, as in a fully loaded worksheet.
            all_rows = [tuple(r) for r in rows]
            width = max((len(r) for r in all_rows), default=0)
            rows = iter([r + (None,) * (width - len(r)) for r in all_rows])

        header_row = next(rows, None)
        if header_row is None:
            return tablestack.models.Table(name=sheet_name, headers=[])

        ncols = len(header_row)
        if stop_at_empty_header:
            ncols = next(
                (i for i, h in enumerate(header_row) if _is_empty(h)), ncols
            )

        headers = [str(h) if h is not None else "" for h in header_row[:ncols]]
        table = tablestack.models.Table(name=sheet_name, headers=headers)

        for row in rows:
            values = list(row[:ncols])
            if stop_at_empty_row and all(_is_empty(v) for v in values):
                break
            table.append_row(values)

        if infer_types:
            tablestack.utils.infer_and_cast_types(table)

        return table

    def read(
        self,
        path: Any,
        infer_types: bool = True,
        cellrange: str | None = None,
        stop_at_empty_row: bool = False,
        stop_at_empty_header: bool = False,
        **kwargs: Any,
    ) -> tablestack.models.Tables:
        """
        Reads an Excel file into a Tables list.

        Args:
            path (Path | IO[bytes]): Path to the Excel file, or a readable
                file-like object in binary mode.
            infer_types (bool, optional): If True, automatically infers and
                casts data types across all rows. Defaults to True.
            cellrange (str, optional): Only read cells within this range,
                given in Excel notation, e.g. "B2:D10", "A:C" (whole
                columns) or "2:10" (whole rows).  The first row of the
                range is used as headers.  Applies to every sheet that is
                read.  Defaults to reading all cells.
            stop_at_empty_row (bool, optional): If True, stop reading at the
                first data row in which all cells (within the selected
                columns) are empty.  Defaults to False.
            stop_at_empty_header (bool, optional): If True, only read the
                columns up to (not including) the first empty header cell.
                Defaults to False.
            **kwargs: Reserved for future reader-specific configurations.

        Returns:
            tablestack.models.Tables: A list containing one Table per
                sheet in the workbook.

        Raises:
            ValueError: If the file cannot be loaded, `path` is a text
                stream or `cellrange` is invalid.
        """
        if _OPENPYXL is None:
            raise ImportError(
                "The 'openpyxl' package is required to read Excel files. "
                "Install it using 'pip install tablestack[excel]' or "
                "'pip install openpyxl'."
            )

        if isinstance(path, Path):
            self._validate_path(path)
            source: Any = path
        else:
            if isinstance(path.read(0), str):
                msg = "Excel files must be read from a binary stream."
                logger.error("%s", msg)
                raise ValueError(msg)
            # openpyxl needs a seekable stream
            seekable = getattr(path, "seekable", lambda: False)()
            source = path if seekable else io.BytesIO(path.read())

        # Validate the cell range before loading the (possibly large) file
        self._parse_cellrange(cellrange)

        try:
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore", "DrawingML support is incomplete *"
                )
                # Read-only mode streams the cells instead of building the
                # full workbook model, which is faster, uses less memory and
                # avoids warnings about unsupported Excel features
                wb = _OPENPYXL.load_workbook(
                    source,
                    read_only=True,
                    data_only=True,
                    keep_links=False,
                    rich_text=False,
                )
        except (
            BadZipFile,
            _INVALID_FILE_EXCEPTION,
            ValueError,
            KeyError,
        ) as e:
            msg = f"Failed to load Excel file '{path}'. Details: {e}"
            logger.error("%s", msg)
            raise ValueError(msg) from e

        tables = tablestack.models.Tables()

        try:
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                table = self._convert_sheet_to_table(
                    sheet,
                    sheet_name,
                    infer_types,
                    cellrange=cellrange,
                    stop_at_empty_row=stop_at_empty_row,
                    stop_at_empty_header=stop_at_empty_header,
                )
                tables.append(table)
        finally:
            # Read-only workbooks keep the file open until closed
            wb.close()

        return tables
