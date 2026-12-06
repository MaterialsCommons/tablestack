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

The format is inferred from the extension of the path.  It can be
overridden with the `format` argument, which is required when the path
has no extension or when writing to a string.

Requesting an unsupported format raises `ValueError`, e.g.
`Unsupported format for reading: 'md'`.


Reading
-------

```python
tablestack.read(path, format=None, sheets=None, **kwargs) -> Tables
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

When given a path such as `dataset.csv`, `read()` first checks whether a
directory named `dataset` exists.  If it does, the directory is read;
otherwise the file itself is read.  This makes reading symmetric with
writing multiple tables to a single-table format (see below).

> **Note:** The directory takes precedence regardless of format.  If
> both `dataset.xlsx` and a directory `dataset/` exist, then
> `read("dataset.xlsx")` looks for `.xlsx` files inside `dataset/`
> rather than reading the workbook.  Avoid using the same base name for
> a file and a directory.

### Reader options

Extra keyword arguments are passed on to the format-specific reader.

**CSV**

| Argument        | Default   | Description |
|-----------------|-----------|-------------|
| `sniff_dialect` | `True`    | Detect delimiter and quoting with `csv.Sniffer`.  A warning is logged if detection fails, and the default dialect is used. |
| `infer_types`   | `True`    | Convert cell strings to native Python types (see [Type inference](#type-inference)). |
| `encoding`      | `"utf-8"` | File encoding.  A `ValueError` suggesting another encoding is raised on decoding errors. |
| *other*         |           | Any argument accepted by `csv.reader()`, e.g. `delimiter=";"`. |

The table name is taken from the file name without extension
(e.g. `data.csv` → `"data"`), and the first row is used as headers.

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
