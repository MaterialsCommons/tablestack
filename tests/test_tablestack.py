"""Unit test suite for the tablestack library."""

# ruff: noqa: S101

import importlib.metadata
import logging
import tempfile
from io import StringIO
from pathlib import Path
from typing import Any, cast

import pytest

import tablestack
from tablestack.models import Table, Tables
from tablestack.registry import get_reader, get_writer

# --- Global Test Environment Setup ---


def get_tmp_root() -> Path:
    """Creates a temporary path for writing test outputs safely."""
    temp_dir = tempfile.mkdtemp()
    return Path(temp_dir)


TMP_ROOT = get_tmp_root()
DATA_DIR = Path(__file__).resolve().parent / "data" / "tablestack"
FILE_CSV = DATA_DIR / "complex_data.csv"
FILE_EXCEL = DATA_DIR / "complex_data.xlsx"


# --- Tests for Package Metadata ---


def test_version():
    """Verify __version__ matches the version of the installed package."""
    assert tablestack.__version__ == importlib.metadata.version("tablestack")


# --- Tests for Central Registry Logic ---


def test_registry_unsupported_read():
    """Verify registry rejects unknown/write-only formats on read."""
    with pytest.raises(
        ValueError, match="Unsupported format for reading: 'unknown'"
    ):
        get_reader("unknown")

    with pytest.raises(
        ValueError, match="Unsupported format for reading: 'md'"
    ):
        get_reader("md")


def test_registry_unsupported_write():
    """Verify registry rejects unknown formats when writing."""
    with pytest.raises(
        ValueError, match="Unsupported format for writing: 'unknown'"
    ):
        get_writer("unknown")


# --- Tests for Validation & Error Handling ---


def test_read_nonexistent_path_raises_error():
    """Verify reading a non-existent path raises FileNotFoundError."""
    missing_path = TMP_ROOT / "non_existent_file.csv"
    with pytest.raises(FileNotFoundError, match="Path not found"):
        tablestack.read(missing_path)


def test_write_directory_raises_error():
    """Verify writing a Table to a directory raises IsADirectoryError."""
    t = Table("T1", ["A"], [[1]])
    with pytest.raises(IsADirectoryError, match="Target path is a directory"):
        tablestack.write(t, DATA_DIR, format="csv")


def test_csv_encoding_error():
    """Verify CSVReader catches UnicodeDecodeError and raises ValueError."""
    bad_csv = TMP_ROOT / "bad_encoding.csv"
    bad_csv.write_bytes(b"\xff\xfe\xfd")
    with pytest.raises(ValueError, match="Encoding error reading"):
        tablestack.read(bad_csv, format="csv")


def test_excel_invalid_file_error():
    """Verify Excel files catch invalid structures and raise ValueError."""
    bad_excel = TMP_ROOT / "bad_excel.xlsx"
    bad_excel.write_text(
        "This is definitely not a zip or excel file.", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Failed to load Excel file"):
        tablestack.read(bad_excel, format="xlsx")


# --- Tests for Symmetric Path Read / Write Workflows ---


def test_symmetric_read_write_directory_workflow():
    """
    Verify symmetric read/write behaviour where the exact path passed to
    write() can be passed directly to read() to merge or update data.
    The format should be automatically inferred even for a directory path.
    """
    t1 = Table("SheetA", ["ID", "Val"], [[1, "A"]])
    t2 = Table("SheetB", ["ID", "Val"], [[2, "B"]])
    original_tables = Tables([t1, t2])

    target_path = TMP_ROOT / "dataset.csv"

    # Writing multi-table CSV creates 'dataset' directory
    tablestack.write(original_tables, target_path)

    # Re-reading exact same path loads split files from directory seamlessly
    # NOTE: NO explicit format="csv" is provided here. It infers it.
    reloaded_tables = tablestack.read(target_path)

    assert len(reloaded_tables.tables) == 2
    assert "SheetA" in [t.name for t in reloaded_tables.tables]
    assert "SheetB" in [t.name for t in reloaded_tables.tables]

    # Demonstrate merging logic before writing back
    new_table = Table("SheetC", ["ID", "Val"], [[3, "C"]])
    reloaded_tables.append(new_table)

    tablestack.write(reloaded_tables, target_path)

    # Again, read without explicit format
    updated_tables = tablestack.read(target_path)
    assert len(updated_tables.tables) == 3


# --- Tests for Readers using Unified Real Files ---


def test_csv_returns_tables_list():
    """Verify standard CSV files read and infer complex types."""
    result = tablestack.read(FILE_CSV)

    assert isinstance(result, Tables)
    assert len(result.tables) == 1

    table = result.first
    assert table.headers == [
        "ID",
        "Navn",
        "Temp (°C)",
        "US Format",
        "Euro Format",
        "Spaced Format",
        "NBSP Format",
        "Date 1 (dd/mm/yyyy)",
        "Date 2 (dd.mm.yyyy)",
        "Date 3 (yyyy-mm-dd)",
    ]

    assert table.rows[0] == [
        1,
        "Bjørn Ærø",
        25.5,
        1500.5,
        1500.5,
        1500.5,
        1500.5,
        "12/05/2026",
        "12.05.2026",
        "2026-05-12",
    ]


def test_excel_multi_sheet_and_inference():
    """Verify Excel files return sheets and infer types correctly."""
    result = tablestack.read(FILE_EXCEL)

    assert isinstance(result, Tables)
    assert len(result.tables) == 2

    sheet_names = [t.name for t in result.tables]
    assert "Mixed Formats" in sheet_names
    assert "Simple Data" in sheet_names


def test_read_sheets():
    """Test read selected sheets."""
    tables = tablestack.read(FILE_EXCEL, sheets=[1, 0])
    assert tables.names == ["Simple Data", "Mixed Formats"]


def test_table_read_sheet():
    """Test read selected sheets."""
    table = Table.read(FILE_EXCEL, sheet=0)
    assert table.headers[0] == "ID"


# --- Tests for Table / Tables Built-In Class Methods ---


def test_table_class_read_and_write():
    """Verify Table class can natively read and write files."""
    t = Table.read(FILE_CSV)
    assert t.name == "complex_data"

    out_path = TMP_ROOT / "class_write_test.csv"
    t.write(out_path)
    assert out_path.exists()


def test_tables_class_read_and_write():
    """Verify Tables class can natively read and write files."""
    ts = Tables.read(FILE_EXCEL)
    assert len(ts.tables) == 2

    json_str = ts.write(format="json")
    assert "Mixed Formats" in str(json_str)


# --- Tests for Table Model Appending, Logging & Features ---


def test_append_table_strict_rejection():
    """Test append_table fails if target lacks headers and merge=False."""
    t1 = Table("Target", ["A", "B"], [[1, 2]])
    t2 = Table("Source", ["A", "C"], [[3, 4]])

    with pytest.raises(ValueError, match="Unrecognized headers: \\['C'\\]"):
        t1.append_table(t2, merge_headers=False)


def test_append_table_merge_success():
    """Test append_table expands columns and inserts None when merge=True."""
    t1 = Table("Target", ["A", "B"], [[1, 2]])
    t2 = Table("Source", ["A", "C"], [[3, 4]])

    t1.append_table(t2, merge_headers=True)

    assert set(t1.headers) == {"A", "B", "C"}
    assert t1.rows[0] == [1, 2, None]
    assert t1.rows[1] == [3, None, 4]


def test_append_table_logs_error():
    """A mismatch in headers when merging=False logs a specific error."""
    t1 = Table("Target", ["A", "B"], [[1, 2]])
    t2 = Table("Source", ["A", "C"], [[3, 4]])

    log_capture = StringIO()
    handler = logging.StreamHandler(log_capture)
    logger = logging.getLogger("tablestack.models.table")
    old_level = logger.level
    logger.setLevel(logging.ERROR)
    logger.addHandler(handler)

    try:
        with pytest.raises(ValueError):
            t1.append_table(t2, merge_headers=False)
        assert "Unrecognized headers:" in log_capture.getvalue()
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)


def test_csv_reader_sniff_warns_on_fail():
    """Sniffing an empty/invalid file logs a warning gracefully."""
    bad_csv = TMP_ROOT / "empty.csv"
    bad_csv.write_text("", encoding="utf-8")

    log_capture = StringIO()
    handler = logging.StreamHandler(log_capture)
    logger = logging.getLogger("tablestack.readers.csv_reader")
    old_level = logger.level
    logger.setLevel(logging.WARNING)
    logger.addHandler(handler)

    try:
        tablestack.read(bad_csv, sniff_dialect=True)
        assert "Could not sniff dialect" in log_capture.getvalue()
    finally:
        logger.removeHandler(handler)
        logger.setLevel(old_level)


def test_table_indexing_and_iteration():
    """Verify Table supports row/column indexing and iteration."""
    t = Table("Test", ["ID", "Name"], [[1, "Alice"], [2, "Bob"]])
    assert t[0] == [1, "Alice"]
    assert t["Name"] == ["Alice", "Bob"]
    with pytest.raises(KeyError):
        _ = t["UnknownColumn"]
    with pytest.raises(TypeError, match="Key must be an integer"):
        _ = t[cast(Any, 1.5)]


def test_table_slicing():
    """Verify slicing a Table returns a new Table with the selected rows."""
    t = Table("Test", ["ID", "Name"], [[1, "Alice"], [2, "Bob"], [3, "Cy"]])

    sub = t[1:]
    assert isinstance(sub, Table)
    assert sub.name == "Test"
    assert sub.headers == ["ID", "Name"]
    assert sub.rows == [[2, "Bob"], [3, "Cy"]]

    assert t[::2].rows == [[1, "Alice"], [3, "Cy"]]
    assert t[-1:].rows == [[3, "Cy"]]
    assert t[5:].rows == []

    # The slice is independent of the original table
    sub.rows[0][1] = "Changed"
    sub.headers.append("Extra")
    assert t.rows[1] == [2, "Bob"]
    assert t.headers == ["ID", "Name"]


def test_table_append_from_file_and_write():
    """Verify Table appends data directly from a file and writes to disk."""
    t = Table("Base", ["ID", "Navn", "Temp (°C)"], [[99, "Zero", 0.0]])
    new_data = tablestack.read(FILE_CSV)
    t.append_table(new_data.first, merge_headers=True)

    assert len(t.rows) == 4
    out_path = TMP_ROOT / "table_output.csv"
    tablestack.write(t, out_path)
    assert out_path.exists()


def test_table_write_unsupported_format_raises_exception():
    """Verify writing a Table with bad format raises ValueError."""
    t = Table("Sheet1", ["A"])
    with pytest.raises(ValueError, match="Unsupported format for writing"):
        tablestack.write(t, TMP_ROOT / "out.unknownformat")


def test_table_printable():
    """Verify Table has aligned Markdown __str__ and __repr__."""
    t = Table("TestSheet", ["ID", "Name"], [[1, "Alice"], [2, "Bob"]])
    expected = (
        "## TestSheet\n"
        "| ID | Name  |\n"
        "|----|-------|\n"
        "| 1  | Alice |\n"
        "| 2  | Bob   |"
    )
    assert str(t) == expected


# --- Tests for Tables Model Features ---


def test_tables_init_with_list():
    """Verify Tables initializes directly with a list of Tables."""
    t1 = Table("Sheet1", ["A"])
    t2 = Table("Sheet2", ["B"])
    ts = Tables([t1, t2])
    assert len(ts.tables) == 2


def test_tables_remove():
    """Verify Tables can be removed by index or by name."""
    t1, t2, t3 = Table("S1", []), Table("S2", []), Table("S3", [])
    ts = Tables([t1, t2, t3])

    ts.remove("S2")
    assert ts.names == ["S1", "S3"]

    ts.remove(0)
    assert ts.names == ["S3"]

    with pytest.raises(KeyError, match="Table 'missing' not found"):
        ts.remove("missing")

    with pytest.raises(TypeError, match="Key must be an integer .* or string"):
        ts.remove(cast(Any, {"wrong": "type"}))


def test_tables_get():
    """Verify Tables.get() retrieves a table by name."""
    t1, t2 = Table("S1", []), Table("S2", [])
    ts = Tables([t1, t2])
    assert ts.get("S2") is t2

    with pytest.raises(KeyError, match="Table 'missing' not found"):
        ts.get("missing")


def test_tables_merge():
    """Verify Tables.merge() combines all tables into one."""
    t1 = Table("A", ["x", "y"], [[1, 2]])
    t2 = Table("B", ["x", "z"], [[3, 4]])
    ts = Tables([t1, t2])

    merged = ts.merge("AB")
    assert merged.name == "AB"
    assert merged.headers == ["x", "y", "z"]
    assert merged.rows == [[1, 2, None], [3, None, 4]]

    assert ts.merge().name == "MergedTable"


def test_tables_indexing_and_iteration():
    """Verify Tables supports indexing by int/name and iteration."""
    t1, t2 = Table("S1", []), Table("S2", [])
    ts = Tables([t1, t2])
    assert ts[0] == t1
    assert ts["S2"] == t2
    assert list(ts) == [t1, t2]
    with pytest.raises(TypeError, match="Key must be an integer"):
        _ = ts[cast(Any, 1.5)]


def test_tables_slicing():
    """Verify slicing Tables returns a new Tables with the same tables."""
    t1, t2, t3 = Table("S1", []), Table("S2", []), Table("S3", [])
    ts = Tables([t1, t2, t3])

    sub = ts[1:]
    assert isinstance(sub, Tables)
    assert sub.names == ["S2", "S3"]
    assert sub[0] is t2  # tables are shared, not copied

    assert ts[::-1].names == ["S3", "S2", "S1"]
    assert ts[5:].names == []

    # The slice is a new list; changing it leaves the original intact
    sub.remove("S2")
    assert ts.names == ["S1", "S2", "S3"]


def test_tables_append_from_file_and_write():
    """Verify Tables appends data from a file and writes to disk."""
    ts = Tables()
    new_data = tablestack.read(FILE_CSV)
    for table in new_data.tables:
        ts.append(table)

    ts.append(Table("second_sheet", ["A"], [[1]]))
    split_csv_path = TMP_ROOT / "output.csv"

    tablestack.write(ts, split_csv_path)

    expected_dir = TMP_ROOT / "output"
    assert expected_dir.is_dir()
    assert (expected_dir / "complex_data.csv").exists()
    assert (expected_dir / "second_sheet.csv").exists()


def test_tables_write_unsupported_format_raises_exception():
    """Verify writing Tables with bad format raises ValueError."""
    ts = Tables([Table("Sheet1", ["A"])])
    with pytest.raises(ValueError, match="Unsupported format for writing"):
        tablestack.write(ts, TMP_ROOT / "out.unknownformat")


def test_tables_printable():
    """Verify Tables has aligned Markdown __str__ and __repr__."""
    t1 = Table("Sheet1", ["A"], [[1]])
    t2 = Table("Sheet2", ["B"], [[2]])
    ts = Tables([t1, t2])
    expected = (
        "## Sheet1\n| A |\n|---|\n| 1 |\n\n## Sheet2\n| B |\n|---|\n| 2 |"
    )
    assert str(ts) == expected


# --- Tests for Writers ---


def test_csv_write_splits_multiple_tables():
    """Verify multi-table CSV writes split into a dir and warn."""
    base_out_csv = TMP_ROOT / "split_output.csv"
    tables = tablestack.read(FILE_EXCEL)

    tablestack.write(tables, base_out_csv)

    expected_dir = TMP_ROOT / "split_output"
    assert expected_dir.is_dir()
    assert (expected_dir / "Mixed Formats.csv").exists()
    assert (expected_dir / "Simple Data.csv").exists()

    assert not base_out_csv.exists(), (
        "io.write created a merged CSV instead of splitting into a directory."
    )


def test_writers_append_newline():
    """Verify MD and JSON writers append a single newline at file end."""
    t = Table("NewlineTest", ["Col"], [[1]])
    md_path, json_path = TMP_ROOT / "test.md", TMP_ROOT / "test.json"

    try:
        tablestack.write(t, md_path)
        has_md = True
    except ValueError:
        has_md = False

    try:
        tablestack.write(t, json_path)
        has_json = True
    except ValueError:
        has_json = False

    if has_md and md_path.exists():
        md_content = md_path.read_text(encoding="utf-8")
        assert md_content.endswith("\n"), (
            "Markdown output must end with a newline character."
        )
        assert not md_content.endswith("\n\n"), (
            "Markdown output must have exactly one trailing newline."
        )

    if has_json and json_path.exists():
        json_content = json_path.read_text(encoding="utf-8")
        assert json_content.endswith("\n"), (
            "JSON output must end with a newline character."
        )
        assert not json_content.endswith("\n\n"), (
            "JSON output must have exactly one trailing newline."
        )


def test_json_unicode_formatting():
    """Verify JSON writer formats unicode natively."""
    tables = tablestack.read(FILE_EXCEL)
    json_str = tablestack.write(tables, format="json")
    assert "Bjørn Ærø" in str(json_str)


def test_match_rows():
    """Test match_rows method."""
    t = Table(
        "TestSheet",
        ["ID", "Name", "Age"],
        [(1, "Alice", 32), (2, "Bob", 33), (3, "Cyril", 33)],
    )
    assert t.match_rows("Name", "Bob") == [[2, "Bob", 33]]
    assert t.match_rows("Age", 33) == [[2, "Bob", 33], [3, "Cyril", 33]]
    assert t.match_rows("Age", 42) == []
    assert t.match_rows(("Age", "Name"), (33, "Bob")) == [[2, "Bob", 33]]
    assert t.match_rows((), ()) == [
        [1, "Alice", 32],
        [2, "Bob", 33],
        [3, "Cyril", 33],
    ]


def test_lookup():
    """Test lookup method."""
    t = Table(
        "TestSheet",
        ["ID", "Name", "Age"],
        [(1, "Alice", 32), (2, "Bob", 33), (3, "Cyril", 33)],
    )
    assert t.lookup("Name", "Bob", "ID") == [2]
    assert t.lookup(1, "Bob", "ID") == [2]
    assert t.lookup("Age", 33, "ID") == [2, 3]
    assert t.lookup(2, 33, 0) == [2, 3]
    assert t.lookup("Name", "Bob", "ID", mode="unique") == 2
    assert t.lookup("Age", 33, "ID", mode="first") == 2
    assert t.lookup("Age", 42, "ID", default=-1) == -1
    with pytest.raises(LookupError):
        t.lookup("Age", 33, "ID", mode="unique")
    with pytest.raises(ValueError):
        t.lookup("Non-existing", 33, "ID", mode="unique")
    with pytest.raises(IndexError):
        t.lookup(5, 33, "ID", mode="unique")


def test_tables_deprecated_aliases():
    """Verify old Tables method names still work but warn."""
    t1 = Table("A", ["x"], [[1]])
    t2 = Table("B", ["x"], [[2]])
    ts = Tables([t1])

    with pytest.deprecated_call(match="Use Tables.append"):
        ts.append_table(t2)
    assert ts.names == ["A", "B"]

    with pytest.deprecated_call(match="Use Tables.get"):
        assert ts.get_table("B") is t2

    with pytest.deprecated_call(match="Use Tables.merge"):
        assert ts.merge_all("AB").rows == [[1], [2]]

    with pytest.deprecated_call(match="Use Tables.remove"):
        ts.remove_table("A")
    assert ts.names == ["B"]


# --- Tests for Excel cell ranges and stopping at empty rows/headers ---


def make_offset_workbook(path: Path, remove_dimensions: bool = False) -> Path:
    """Create a workbook with a table starting at B2, a gap in the header
    row (column E), an empty row (6) followed by a note (row 7) and a
    stray value to the right of the table (G3).

    If `remove_dimensions` is true, the <dimension> elements are removed
    from the sheets, as written by some non-Excel tools.
    """
    import re
    import zipfile

    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    for col, header in zip(
        "BCDF", ["ID", "Name", "Age", "Comment"], strict=True
    ):
        ws[f"{col}2"] = header
    rows = [(1, "Alice", 32), (2, "Bob", 33), (3, "Cyril", None)]
    for r, row in enumerate(rows, start=3):
        for c, value in enumerate(row, start=2):
            ws.cell(r, c, value)
    ws["G3"] = "stray"
    ws["B7"] = "Note: preliminary values"
    wb.save(path)

    if remove_dimensions:
        tmp = path.with_suffix(".tmp")
        with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename.startswith("xl/worksheets/"):
                    data = re.sub(rb"<dimension[^>]*/>", b"", data)
                zout.writestr(item, data)
        tmp.replace(path)
    return path


EXPECTED_ROWS = [[1, "Alice", 32], [2, "Bob", 33], [3, "Cyril", None]]


def test_excel_cellrange():
    """Verify reading a cell range uses its first row as headers."""
    path = make_offset_workbook(TMP_ROOT / "offset.xlsx")

    t = Table.read(path, cellrange="B2:D5")
    assert t.headers == ["ID", "Name", "Age"]
    assert t.rows == EXPECTED_ROWS

    # Lower case is accepted
    assert Table.read(path, cellrange="b2:d5").rows == EXPECTED_ROWS


def test_excel_cellrange_whole_rows_and_columns():
    """Verify whole-row and whole-column ranges are read row by row."""
    path = make_offset_workbook(TMP_ROOT / "offset.xlsx")

    # Whole rows: all columns of rows 2-5
    t = Table.read(path, cellrange="2:5")
    assert t.headers == ["", "ID", "Name", "Age", "", "Comment", ""]
    assert t.rows[0] == [None, 1, "Alice", 32, None, None, "stray"]
    assert len(t.rows) == 3

    # Whole columns: rows start at row 1, which is empty
    t = Table.read(path, cellrange="B:D")
    assert t.headers == ["", "", ""]
    assert t.rows[0] == ["ID", "Name", "Age"]
    assert t.rows[1] == [1, "Alice", 32]


def test_excel_stop_at_empty_row_and_header():
    """Verify reading stops at the first empty row and header cell."""
    path = make_offset_workbook(TMP_ROOT / "offset.xlsx")

    t = Table.read(
        path,
        cellrange="B2:Z100",
        stop_at_empty_row=True,
        stop_at_empty_header=True,
    )
    assert t.headers == ["ID", "Name", "Age"]
    assert t.rows == EXPECTED_ROWS

    # Without stop_at_empty_header, columns after the gap are kept
    t = Table.read(path, cellrange="B2:G100", stop_at_empty_row=True)
    assert t.headers == ["ID", "Name", "Age", "", "Comment", ""]
    assert len(t.rows) == 3

    # Without stop_at_empty_row, the empty row and the note are kept
    t = Table.read(path, cellrange="B2:D7", stop_at_empty_header=True)
    assert t.rows[3:] == [
        [None, None, None],
        ["Note: preliminary values", None, None],
    ]


def test_excel_invalid_cellrange():
    """Verify an invalid cell range raises ValueError."""
    path = make_offset_workbook(TMP_ROOT / "offset.xlsx")
    with pytest.raises(ValueError, match="Invalid cell range 'nonsense'"):
        Table.read(path, cellrange="nonsense")


def test_excel_without_dimensions():
    """Verify sheets without <dimension> give rows of equal length."""
    path = make_offset_workbook(
        TMP_ROOT / "nodim.xlsx", remove_dimensions=True
    )

    t = Table.read(path)  # would fail on rows of unequal length
    assert len(t.headers) == 7
    assert all(len(row) == 7 for row in t.rows)

    t = Table.read(
        path,
        cellrange="B2:Z100",
        stop_at_empty_row=True,
        stop_at_empty_header=True,
    )
    assert t.headers == ["ID", "Name", "Age"]
    assert t.rows == EXPECTED_ROWS


# --- Tests for Reading Sources ---


def test_read_file_takes_precedence_over_directory(tmp_path):
    """An existing file is read even if a directory with its stem exists."""
    (tmp_path / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "other.csv").write_text("x\n9\n", encoding="utf-8")

    tables = tablestack.read(tmp_path / "data.csv")
    assert tables.names == ["data"]
    assert tables.first.rows == [[1, 2]]

    # Without the file, the directory is read
    (tmp_path / "data.csv").unlink()
    assert tablestack.read(tmp_path / "data.csv").names == ["other"]


CSV_TEXT = "ID;Name\n1;Alice\n2;Bob\n"
CSV_ROWS = [[1, "Alice"], [2, "Bob"]]


def test_read_text_and_binary_streams():
    """CSV can be read from text and binary streams."""
    from io import BytesIO

    table = Table.read(StringIO(CSV_TEXT), format="csv")
    assert table.headers == ["ID", "Name"]
    assert table.rows == CSV_ROWS
    assert table.name is None

    table = Table.read(BytesIO("ID;Navn\n1;Åse\n".encode()), format="csv")
    assert table.rows == [[1, "Åse"]]

    with pytest.raises(ValueError, match="determine format"):
        tablestack.read(StringIO(CSV_TEXT))


def test_read_open_file(tmp_path):
    """Format and table name are taken from the name of an open file."""
    path = tmp_path / "people.csv"
    path.write_text(CSV_TEXT, encoding="utf-8")
    with open(path, "rb") as f:
        table = Table.read(f)
    assert table.name == "people"
    assert table.rows == CSV_ROWS


def test_read_lines():
    """Lists of lines are read as CSV, with or without line endings."""
    table = Table.read(["ID;Name", "1;Alice", "2;Bob"])
    assert table.rows == CSV_ROWS
    table = Table.read(CSV_TEXT.splitlines(keepends=True))
    assert table.rows == CSV_ROWS
    table = Table.read(iter(["ID,Name", "1,Alice", "2,Bob"]), format="csv")
    assert table.rows == CSV_ROWS


def test_read_excel_stream():
    """Excel files can be read from binary streams, but not text streams."""
    from io import BytesIO

    data = FILE_EXCEL.read_bytes()
    tables = tablestack.read(BytesIO(data), format="xlsx")
    assert tables.names == tablestack.read(FILE_EXCEL).names

    with pytest.raises(ValueError, match="binary stream"):
        tablestack.read(StringIO("abc"), format="xlsx")


def test_read_file_url(tmp_path):
    """file: URLs are read as local paths."""
    path = tmp_path / "people.csv"
    path.write_text(CSV_TEXT, encoding="utf-8")
    table = Table.read(path.as_uri())
    assert table.name == "people"
    assert table.rows == CSV_ROWS


def test_read_http_url(tmp_path):
    """Files are fetched from http(s) URLs."""
    import functools
    import http.server
    import threading

    (tmp_path / "people.csv").write_text(CSV_TEXT, encoding="utf-8")
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(tmp_path)
    )
    handler.log_message = lambda *args: None  # type: ignore[attr-defined]
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/people.csv"
        table = Table.read(url)
        assert table.name == "people"
        assert table.rows == CSV_ROWS

        with pytest.raises(OSError):
            Table.read(url.replace("people", "missing"))
    finally:
        server.shutdown()
        server.server_close()


def test_read_stream_with_path_only_reader():
    """Streams are copied to a temporary file for path-only readers."""
    from tablestack.readers.base import BaseReader
    from tablestack.registry import FORMAT_REGISTRY

    class TSVReader(BaseReader):
        def read(self, path, **kwargs):
            assert isinstance(path, Path)
            headers, *rows = (
                ln.split("\t") for ln in path.read_text().splitlines()
            )
            return Tables([Table(path.stem, headers, rows)])

    FORMAT_REGISTRY["tsv"] = {"reader": TSVReader, "writer": None}
    try:
        table = Table.read(["a\tb", "1\t2"], format="tsv")
        assert table.rows == [["1", "2"]]
    finally:
        del FORMAT_REGISTRY["tsv"]


def test_read_invalid_source_type():
    """Unsupported source types raise TypeError."""
    with pytest.raises(TypeError):
        tablestack.read(42)  # type: ignore[arg-type]


# --- Tests for CSV Dialect Detection ---


@pytest.mark.parametrize("delimiter", [",", ";", "\t", " "])
def test_csv_sniff_delimiters(delimiter):
    """Commonly used delimiters are detected."""
    rows = [["ID", "Name", "Age"], ["1", "Alice", "32"], ["2", "Bob", "33"]]
    text = "\n".join(delimiter.join(row) for row in rows) + "\n"
    table = Table.read(StringIO(text), format="csv")
    assert table.headers == ["ID", "Name", "Age"]
    assert table.rows == [[1, "Alice", 32], [2, "Bob", 33]]


def test_csv_sniff_quoted_text():
    """Quoted text containing delimiters is handled."""
    from tablestack.readers.csv_reader import csvsniff

    text = (
        "@id;title;description\n"
        'ex:a;"A, B and C";"Values: 1, 2; and 3"\n'
        'ex:b;Plain;"He said ""hi"", twice"\n'
    )
    dialect = csvsniff(text)
    assert dialect.delimiter == ";"
    assert dialect.quotechar == '"'

    table = Table.read(StringIO(text), format="csv", infer_types=False)
    assert table.headers == ["@id", "title", "description"]
    assert table.rows == [
        ["ex:a", "A, B and C", "Values: 1, 2; and 3"],
        ["ex:b", "Plain", 'He said "hi", twice'],
    ]


def test_csvsniff_ignores_truncated_last_line():
    """The last line of an incomplete sample is ignored."""
    from tablestack.readers.csv_reader import csvsniff

    assert csvsniff("a,b\n1,2\n3").delimiter == ","
    assert csvsniff("a;b\r\n1;2\r\n").delimiter == ";"
    with pytest.raises(Exception, match="No complete line"):
        csvsniff("a,b,c")
    assert csvsniff("a,b,c", complete=True).delimiter == ","


def test_csv_explicit_dialect_is_not_overridden():
    """A given dialect is used instead of sniffing."""
    import csv

    text = "a;b\n1;2\n"
    table = Table.read(
        StringIO(text), format="csv", dialect=csv.excel, infer_types=False
    )
    assert table.headers == ["a;b"]
    assert table.rows == [["1;2"]]


# --- Tests for Repeated Headers ---


def make_repeated() -> Table:
    """Returns a table with repeated headers."""
    return Table(
        "r",
        ["@id", "@type", "@type", "name"],
        [["a", "T1", "T2", "A"], ["b", "T3", None, "B"]],
    )


def test_repeated_headers_indexing():
    """t[header] gives the first column, columns() all of them."""
    t = make_repeated()
    assert t["@type"] == ["T1", "T3"]
    assert t.columns("@type") == [["T1", "T3"], ["T2", None]]
    assert t.columns("name") == [["A", "B"]]
    with pytest.raises(KeyError):
        t.columns("missing")


def test_repeated_headers_to_dict_list():
    """Repeated headers map to lists of values."""
    assert make_repeated().to_dict_list() == [
        {"@id": "a", "@type": ["T1", "T2"], "name": "A"},
        {"@id": "b", "@type": ["T3", None], "name": "B"},
    ]
    out = cast(str, tablestack.write(make_repeated(), format="json"))
    assert '"@type": [' in out


def test_repeated_headers_match_rows_and_lookup():
    """Matching on a repeated header matches any of its columns."""
    t = make_repeated()
    assert t.match_rows("@type", "T2") == [["a", "T1", "T2", "A"]]
    assert t.lookup("@type", "T3", "name") == ["B"]
    assert t.lookup("@id", "a", "@type", mode="unique") == "T1"
    with pytest.raises(ValueError):
        t.match_rows("missing", 1)


def test_repeated_headers_append_and_merge():
    """Repeated headers are matched by occurrence."""
    other = Table(
        "o", ["@type", "@id", "@type", "@type"], [["X", "c", "Y", "Z"]]
    )

    t = make_repeated()
    with pytest.raises(ValueError, match="Unrecognized headers"):
        t.append_table(other)
    t.append_table(other, merge_headers=True)
    assert t.headers == ["@id", "@type", "@type", "name", "@type"]
    assert t.rows[-1] == ["c", "X", "Y", None, "Z"]
    assert t.rows[0] == ["a", "T1", "T2", "A", None]

    merged = Tables([make_repeated(), other]).merge()
    assert merged.headers == t.headers
    assert merged.rows == t.rows


def test_repeated_headers_roundtrip_csv(tmp_path):
    """Repeated headers survive writing and reading CSV."""
    path = tmp_path / "r.csv"
    make_repeated().write(path)
    t = Table.read(path)
    assert t.headers == make_repeated().headers
    assert t.to_dict_list() == make_repeated().to_dict_list()


def test_csv_sniff_doubled_quotes_after_sample():
    """Doubled quotes beyond the sniffed sample are parsed correctly."""
    filler = "".join(f'r{i},"text, with comma"\n' for i in range(300))
    text = "id,text\n" + filler + 'last,"He said ""hi"", twice"\n'
    table = Table.read(StringIO(text), format="csv", infer_types=False)
    assert table.rows[-1] == ["last", 'He said "hi", twice']


def capture_warnings(logger_name: str) -> tuple[StringIO, Any]:
    """Captures warnings from the given logger.  Returns (buffer, cleanup)."""
    buffer = StringIO()
    handler = logging.StreamHandler(buffer)
    handler.setLevel(logging.WARNING)
    logger = logging.getLogger(logger_name)
    logger.addHandler(handler)
    return buffer, lambda: logger.removeHandler(handler)


def test_csv_single_column_no_warning():
    """Single-column CSV files are read without a sniffing warning."""
    buffer, cleanup = capture_warnings("tablestack.readers.csv_reader")
    try:
        table = Table.read(["name", "Alice", '"Bob, Jr."'])
    finally:
        cleanup()
    assert table.headers == ["name"]
    assert table.rows == [["Alice"], ["Bob, Jr."]]
    assert "Could not sniff" not in buffer.getvalue()


def test_file_and_directory_conflict_warnings(tmp_path):
    """Writing and reading warn if both a file and a split directory exist."""
    a = Table("a", ["x", "y"], [[1, 2]])
    b = Table("b", ["x", "y"], [[3, 4]])
    path = tmp_path / "data.csv"

    buffer, cleanup = capture_warnings("tablestack.io")
    try:
        tablestack.write(a, path)
        assert "exists" not in buffer.getvalue()

        # Splitting into data/ while data.csv exists
        tablestack.write(Tables([a, b]), path)
        assert "will take precedence over the directory" in buffer.getvalue()

        # Reading with both present
        assert tablestack.read(path).names == ["data"]
        assert "Both" in buffer.getvalue()

        # Writing data.csv while data/ exists
        buffer.truncate(0)
        tablestack.write(b, path)
        assert "from an earlier write exists" in buffer.getvalue()

        # No warnings once the directory is gone
        for f in (tmp_path / "data").iterdir():
            f.unlink()
        (tmp_path / "data").rmdir()
        buffer.truncate(0)
        buffer.seek(0)
        tablestack.write(b, path)
        assert tablestack.read(path).first.rows == [[3, 4]]
        assert buffer.getvalue() == ""
    finally:
        cleanup()
