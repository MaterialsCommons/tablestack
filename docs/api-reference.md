API reference
=============

The public API is exported from the top-level `tablestack` package:

```python
from tablestack import Table, Tables, read, write
```

Lower-level utilities are available from submodules, see
[Module `tablestack.utils`](#module-tablestackutils) and
[Module `tablestack.registry`](#module-tablestackregistry).


Package attributes
------------------

### `tablestack.__version__`

The version of the installed package as a string, e.g. `"0.2.0"`.  It is
derived from the git tag when the package is built.  Development builds
have versions such as `"0.2.1.dev3+g1a2b3c4"`.


Functions
---------

### `tablestack.read(path, format=None, sheets=None, timeout=30, **kwargs) -> Tables`

Reads a file, directory, URL, stream or list of lines into a `Tables`
list.

| Parameter | Type                  | Description |
|-----------|-----------------------|-------------|
| `path`    | `str \| Path \| IO \| Iterable[str]` | File or directory, URL, readable file-like object (text or binary) or iterable of lines.  If `name.ext` does not exist, a directory `name/` is read instead.  See [Reading from URLs, streams and lists of lines](reading-and-writing.md#reading-from-urls-streams-and-lists-of-lines). |
| `format`  | `str \| None`         | Format identifier (e.g. `"csv"`, `"xlsx"`).  Inferred from the extension of the path, URL or stream name if omitted.  Lists of lines default to `"csv"`. |
| `sheets`  | `list \| None`        | Names and/or indices of the tables to keep, in the given order.  All tables if omitted. |
| `timeout` | `float`               | Timeout in seconds when fetching a URL. |
| `**kwargs`|                       | Passed to the format-specific reader. |

Raises `FileNotFoundError` if the path does not exist, `OSError` if a URL
cannot be fetched, `TypeError` for unsupported source types, and
`ValueError` if the format cannot be determined or is not supported, if a
directory contains no matching files, or if parsing fails.

### `tablestack.write(data, path=None, format=None, sheet=None, **kwargs) -> str | None`

Writes a `Table` or `Tables` to a file, or serialises it to a string.

| Parameter | Type                  | Description |
|-----------|-----------------------|-------------|
| `data`    | `Table \| Tables`     | Data to write. |
| `path`    | `str \| Path \| None` | Destination.  If `None`, the serialised string is returned. |
| `format`  | `str \| None`         | Format identifier.  Inferred from `path` if omitted; required if `path` is `None`. |
| `sheet`   | `str \| int \| None`  | Write only this table from a `Tables` list. |
| `**kwargs`|                       | Passed to the format-specific writer. |

Returns the serialised string if `path` is `None`, otherwise `None`.

Writing a `Tables` list to a file in a format that supports only one
table per file (CSV) creates a directory named after the file stem with
one file per table.


class `Table`
-------------

`tablestack.Table(name=None, headers=None, rows=None)`

A single two-dimensional dataset.

### Attributes

| Name      | Type              | Description        |
|-----------|-------------------|--------------------|
| `name`    | `str \| None`     | Table name.        |
| `headers` | `list[str]`       | Column headers.    |
| `rows`    | `list[list[Any]]` | Row data.          |

### Special methods

| Method              | Description |
|---------------------|-------------|
| `t[i]`              | Row `i` (integer key). |
| `t[name]`           | Column `name` as a list (string key).  The first one if the header is repeated.  `KeyError` if missing. |
| `t[start:stop:step]`| New `Table` with the same name and headers and copies of the selected rows. |
| `iter(t)`           | Iterates over rows. |
| `str(t)`            | Aligned Markdown representation. |
| `repr(t)`           | Short summary with name and dimensions. |

### Class methods

**`Table.read(path, format=None, sheet=0, **kwargs) -> Table`**

Reads a single table from any source accepted by `tablestack.read()`.
`sheet` selects the
table by name or index (`0` by default).  Raises `ValueError` if more
than one table would be returned.

### Methods

**`write(path=None, format=None, **kwargs) -> str | None`**

Writes the table.  Same semantics as `tablestack.write()`.

**`append_row(row) -> None`**

Appends one row.  Raises `ValueError` if `len(row) != len(headers)`.

**`append_rows(rows) -> None`**

Appends several rows, validating each one.

**`append_table(other, merge_headers=False) -> None`**

Appends the rows of another table, matching values by column name.
Columns missing from `other` are filled with `None`.  If `other` has
columns not present in this table, raises `ValueError` unless
`merge_headers=True`, in which case the columns are added.  Repeated
headers are matched by occurrence.

**`columns(header) -> list[list[Any]]`**

Returns all columns with the given header, which is useful for repeated
headers.  `KeyError` if missing.

**`to_dict_list() -> list[dict[str, Any]]`**

Returns the rows as a list of `{header: value}` dictionaries.  Repeated
headers map to a list of the values of all their columns.

**`match_rows(columns, values) -> list`**

Returns rows where each of `columns` (names or indices) equals the
corresponding value in `values`.  A single column/value pair may be given
as scalars.  For a repeated header, any of its columns may match.
Raises `ValueError` for unknown column names and
`IndexError` for out-of-range column indices.

**`lookup(columns, values, outcol, mode="all", default=NODEFAULT) -> Any`**

Returns the value(s) in column `outcol` for rows matched as in
`match_rows()`.

* `mode="all"` – list of all matching values.
* `mode="first"` – value of the first match; `LookupError` if none.
* `mode="unique"` – value of the only match; `LookupError` unless
  exactly one row matches.

If `default` is given, it is returned when no rows match.  Raises
`ValueError` for an invalid `mode` or unknown column name.


class `Tables`
--------------

`tablestack.Tables(tables=None)`

An ordered list of `Table` objects.

### Properties

| Name     | Type                | Description |
|----------|---------------------|-------------|
| `tables` | `list[Table]`       | The underlying list of tables. |
| `names`  | `list[str \| None]` | Names of all tables. |
| `first`  | `Table`             | The first table.  `ValueError` if empty. |

### Special methods

| Method          | Description |
|-----------------|-------------|
| `ts[i]`         | Table at index `i`. |
| `ts[name]`      | First table named `name`.  `KeyError` if missing. |
| `ts[start:stop:step]` | New `Tables` with the selected tables (the `Table` objects are shared). |
| `iter(ts)`      | Iterates over tables. |
| `len(ts)`       | Number of tables. |
| `name in ts`    | Whether a table named `name` exists. |
| `str(ts)`       | Markdown representation of all tables. |
| `repr(ts)`      | Short summary with count and names. |

### Class methods

**`Tables.read(path, format=None, sheets=None, **kwargs) -> Tables`**

Same as `tablestack.read()`.

### Methods

**`write(path=None, format=None, **kwargs) -> str | None`**

Writes the list of tables.  Same semantics as `tablestack.write()`.

**`get(name) -> Table`**

Returns the first table named `name`.  Raises `KeyError` if not found.

**`append(table) -> None`**

Appends a `Table`, or all tables of another `Tables` list.  Raises
`TypeError` for other types.

**`remove(key) -> None`**

Removes a table by index or name.  Raises `KeyError`, `IndexError` or
`TypeError` for invalid keys.

**`merge(merged_name="MergedTable") -> Table`**

Returns a new table with the rows of all tables, using the union of all
headers (in order of first appearance) and `None` for missing values.
Repeated headers are matched by occurrence.

### Deprecated methods

The following old method names still work but emit a
`DeprecationWarning`.  They will be removed in a future release.

| Deprecated              | Use instead       |
|-------------------------|-------------------|
| `Tables.get_table()`    | `Tables.get()`    |
| `Tables.append_table()` | `Tables.append()` |
| `Tables.remove_table()` | `Tables.remove()` |
| `Tables.merge_all()`    | `Tables.merge()`  |

Note that `Table.append_table()` (on a single `Table`) is *not*
deprecated.


Module `tablestack.utils`
-------------------------

### `tablestack.utils.infer_and_cast_types(table) -> Table`

Converts string cells of `table` in place to `None`, `bool`, `int` or
`float` where they match the corresponding pattern, and returns the same
table.  The readers call it automatically unless `infer_types=False` is
given.  See [Type inference](reading-and-writing.md#type-inference).

```python
from tablestack.utils import infer_and_cast_types
```


Module `tablestack.registry`
----------------------------

Low-level access to the format registry.  See
[Extending Tablestack](extending.md).

| Name                            | Description |
|---------------------------------|-------------|
| `FORMAT_REGISTRY`               | `dict` mapping format identifiers to their reader class, writer class and multi-table capability. |
| `get_reader(format)`            | Returns a reader instance.  `ValueError` if unsupported. |
| `get_writer(format)`            | Returns a writer instance.  `ValueError` if unsupported. |
| `supports_multi_sheet(format)`  | Whether the format can store several tables in one file. |
