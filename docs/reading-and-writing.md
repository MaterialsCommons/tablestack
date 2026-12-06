Reading and writing
===================

All file I/O goes through two functions, `tablestack.read()` and
`tablestack.write()`.  The `Table` and `Tables` classes provide
convenience `read()` and `write()` methods that delegate to them.


Supported formats
-----------------

| Format   | Extension(s)      | Read | Write | Multiple tables per file | Requires   |
|----------|-------------------|:----:|:-----:|:------------------------:|------------|
| CSV      | `.csv`            | ✔    | ✔     | ✘                        | –          |
| Excel    | `.xlsx`, `.xlsm`  | ✔    | ✔     | ✔                        | `openpyxl` |
| JSON     | `.json`           | ✘    | ✔     | ✔                        | –          |
| Markdown | `.md`             | ✘    | ✔     | ✔                        | –          |

The format is inferred from the extension of the path (or of the URL or
stream name when reading).  It can be overridden with the `format`
argument, which is required when the format cannot be inferred, e.g. for
a path without extension, an unnamed stream or when writing to a string.

Requesting an unsupported format raises `ValueError`, e.g.
`Unsupported format for reading: 'md'`.


Reading
-------

```python
tablestack.read(path, format=None, sheets=None, timeout=30, **kwargs) -> Tables
```

`read()` **always returns a `Tables` list**, even if the source
contains only a single table.  Use `.first` or `Table.read()` if you just
want one table:

```python
tables = tablestack.read("data.csv")
table = tables.first

# or equivalently
table = Table.read("data.csv")
```

`Table.read()` raises `ValueError` if the source contains more than one
table.  By default it reads the first sheet (`sheet=0`); pass a sheet
name or index to select another:

```python
table = Table.read("workbook.xlsx", sheet="Simple Data")
```

### Selecting sheets

Pass `sheets` as a list of sheet names and/or indices to load only some
of the tables, in the given order:

```python
tables = tablestack.read("workbook.xlsx", sheets=["Simple Data", 0])
```

### Reading from URLs, streams and lists of lines

Besides local paths, `read()`, `Table.read()` and `Tables.read()` accept:

* **URLs**, e.g. `"https://example.com/data.csv"`.  The file is fetched
  with `urllib` from the standard library, with a timeout of `timeout`
  seconds (default 30).  The format and table name are taken from the URL
  path.  `file:` URLs are treated as local paths.  Failing requests raise
  an `OSError` (`urllib.error.URLError` or `HTTPError`).
* **Readable file-like objects**, in text or binary mode.  If the stream
  has a `name` (like an open file), the format and table name are taken
  from it; otherwise pass `format`, and the table is unnamed.  Binary CSV
  streams are decoded with `encoding`.  Excel requires a binary stream.
* **Iterables of lines** (strings), with or without line endings.  The
  format defaults to CSV.

```python
from io import BytesIO, StringIO

table = Table.read("https://example.com/people.csv")
table = Table.read(StringIO("ID;Name\n1;Alice\n"), format="csv")
tables = tablestack.read(BytesIO(xlsx_bytes), format="xlsx")
table = Table.read(["ID,Name", "1,Alice", "2,Bob"])

with open("people.csv", "rb") as f:
    table = Table.read(f)  # format and name "people" from f.name
```

Strings are interpreted as URLs if they start with a URI scheme of at
least two characters followed by a colon (so `C:\data.csv` is still a
path).  The content of URLs and streams is read into memory.

### Reading directories

If `path` refers to a directory, all files in it with the matching
extension are read (in sorted filename order) and combined into a single
`Tables` list.  Since the format cannot be inferred from a bare
directory name, either pass `format` explicitly or use the same path you
used when writing:

```python
tables = tablestack.read("dataset", format="csv")  # reads dataset/*.csv
tables = tablestack.read("dataset.csv")  # same, if dataset/ exists
```

When given a path such as `dataset.csv` that does not exist, `read()`
checks whether a directory named `dataset` exists, and reads it instead.
This makes reading symmetric with writing multiple tables to a
single-table format (see below).  An existing file always takes
precedence over such a directory.

> **Note:** Writing a single table and then a list of tables to the same
> path (or the other way round) leaves both `dataset.csv` and
> `dataset/` behind.  `read("dataset.csv")` then reads the file, which
> may be the older of the two.  Tablestack logs a warning when writing
> creates such a conflict and when reading finds one, but does not
> delete anything.  Remove the one you don't need, or read the directory
> directly with `read("dataset", format="csv")`.

### Reader options

Extra keyword arguments are passed on to the format-specific reader.

**CSV**

| Argument        | Default   | Description |
|-----------------|-----------|-------------|
| `sniff_dialect` | `True`    | Detect delimiter and quoting (see below).  Ignored if `dialect` is given. |
| `sniff_delimiters` | `",;\t "` | Delimiters considered when detecting the dialect: comma, semicolon, tab and space. |
| `infer_types`   | `True`    | Convert cell strings to native Python types (see [Type inference](#type-inference)). |
| `encoding`      | `"utf-8"` | Encoding of files and binary streams.  A `ValueError` suggesting another encoding is raised on decoding errors. |
| *other*         |           | Any argument accepted by `csv.reader()`, e.g. `delimiter=";"`. |

The table name is taken from the file name without extension
(e.g. `data.csv` → `"data"`), and the first row is used as headers.

The dialect is detected from the first 4096 characters.  `csv.Sniffer`
is tried first.  If it fails, which often happens when quoted text
contains delimiters, a fallback counts the fields on each line after
removing quoted text, and picks the delimiter and quote character that
give the same (and highest) number of fields on all lines.  If that
fails too, a warning is logged and the default (comma separated)
dialect is used.  Files whose header line contains none of the
delimiters are read as a single column with the default dialect,
without a warning.  Both functions are available as `sniff()` and
`csvsniff()` in `tablestack.readers.csv_reader`.

**Excel**

| Argument               | Default | Description |
|------------------------|---------|-------------|
| `infer_types`          | `True`  | Convert cell strings to native Python types. |
| `cellrange`            | `None`  | Only read cells within this range, in Excel notation: `"B2:D10"`, `"A:C"` (whole columns) or `"2:10"` (whole rows).  The first row of the range is used as headers.  Applies to every sheet that is read. |
| `stop_at_empty_row`    | `False` | Stop at the first data row in which all cells (within the selected columns) are empty. |
| `stop_at_empty_header` | `False` | Only read the columns up to, but not including, the first empty header cell. |

Each sheet becomes a table named after the sheet, with the first row
(of the sheet, or of `cellrange`) used as headers.  Formulas are read as
their last computed (cached) values.  Workbooks are opened in read-only
mode, which is fast and memory efficient also for large files.

The last two options are useful for sheets where a table is followed by
notes or other content.  For example, to read the table starting at cell
`B2` of the sheet `Data`, up to the first empty row and header cell:

```python
table = Table.read(
    "workbook.xlsx",
    sheet="Data",
    cellrange="B2:Z1000",
    stop_at_empty_row=True,
    stop_at_empty_header=True,
)
```

A range can extend beyond the used part of the sheet.  Cells outside it
are read as empty, so combining a generous range with the two `stop_*`
options is a convenient way to read a table whose size is not known in
advance.


Writing
-------

```python
tablestack.write(data, path=None, format=None, sheet=None, **kwargs) -> str | None
```

`data` can be either a `Table` or a `Tables` list.

* If `path` is given, the data is written to that file and `None` is
  returned.  Missing parent directories are created.
* If `path` is `None`, the serialised data is returned as a string.  In
  this case `format` is required.
* `sheet` (name or index) can be used to write only a single table from
  a `Tables` list.

```python
tablestack.write(tables, "out.xlsx")
md = tablestack.write(tables, format="md")
tablestack.write(tables, "cities.json", sheet="cities")
```

### Multiple tables and single-table formats

When a `Tables` list is written to a **file** in a format that
supports only one table per file (CSV), a directory named after the file
stem is created and each table is written to its own file in it.  A
warning is logged.

```python
tablestack.write(tables, "dataset.csv")
# -> dataset/people.csv
#    dataset/cities.csv
```

Tables without a name are written as `sheet.csv`.

When writing CSV **to a string**, multiple tables are instead merged into
a single table with `Tables.merge()` (see
[Data model](data-model.md#merging-all-tables)).

### Format-specific behaviour

**CSV** – extra keyword arguments are passed to `csv.writer()`, e.g.
`delimiter=";"`.  `encoding` (default `"utf-8"`) and `newline`
(default `""`) control how the file is opened.

**Excel** – each table is written to a separate sheet named after the
table (truncated to 31 characters, the Excel limit).  Unnamed tables get
the name `Sheet<i>`.  Excel output requires a path; writing to a string
raises `ValueError`.

**JSON** – the output is an object mapping table names to lists of row
objects.  Unnamed tables are named `Table_<i>`.

```json
{
    "people": [
        {"ID": 1, "Name": "Alice", "Age": 32},
        {"ID": 2, "Name": "Bob", "Age": 33}
    ]
}
```

Extra keyword arguments are passed to `json.dump()`.  Defaults are
`indent=4` and `ensure_ascii=False`, so non-ASCII characters are written
as-is.  `encoding` (default `"utf-8"`) sets the file encoding.

**Markdown** – tables are written as aligned Markdown tables, each
preceded by a `## <name>` heading and separated by a blank line.  This is
the same representation as `str(table)`.  `encoding` (default `"utf-8"`)
sets the file encoding.

JSON and Markdown files always end with exactly one newline.

### Error handling

| Situation                                          | Exception           |
|----------------------------------------------------|---------------------|
| Path to read does not exist                        | `FileNotFoundError` |
| Unknown or unsupported format                      | `ValueError`        |
| Format cannot be determined                        | `ValueError`        |
| Malformed CSV, wrong encoding, invalid Excel file  | `ValueError`        |
| Writing to a path that is an existing directory    | `IsADirectoryError` |
| File cannot be written (e.g. open in Excel)        | `PermissionError`   |
| Excel support requested without `openpyxl`         | `ImportError`       |


Type inference
--------------

CSV files contain only strings, and Excel cells may contain numbers
stored as text.  By default, readers run `infer_and_cast_types()` on each
table, which converts string cells as follows:

| Input string                          | Result           |
|---------------------------------------|------------------|
| `""` or whitespace only               | `None`           |
| `"true"`, `"yes"` (case-insensitive)  | `True`           |
| `"false"`, `"no"` (case-insensitive)  | `False`          |
| `"42"`, `"-7"`, `"1 000"`             | `int`            |
| `"1500.50"`, `"1,500.50"`, `"1 500.50"` (US style)  | `float` |
| `"1500,50"`, `"1.500,50"`, `"1 500,50"` (European style) | `float` |
| anything else (e.g. dates)            | unchanged `str`  |

Spaces and non-breaking spaces are accepted as thousands separators.
Leading and trailing whitespace is stripped.  Non-string values (e.g.
numbers already parsed by openpyxl) are left untouched.  Dates are *not*
converted.

Disable it with `infer_types=False`:

```python
raw = tablestack.read("data.csv", infer_types=False)
```

The function can also be applied manually to any table.  It modifies the
table in place and returns it:

```python
from tablestack import Table
from tablestack.utils import infer_and_cast_types

t = Table("t", ["value"], [["1 500,50"], ["yes"], [""], ["abc"]])
infer_and_cast_types(t)
# t.rows == [[1500.5], [True], [None], ["abc"]]
```


Logging
-------

Tablestack uses the standard `logging` module with loggers named after
the modules (e.g. `tablestack.io`, `tablestack.readers.csv_reader`).
Errors are logged before exceptions are raised, and informational
messages describe what is read and written.  To see them:

```python
import logging

logging.basicConfig(level=logging.INFO)
```
