Data model
==========

Tablestack has two data classes:

* `Table` – a single two-dimensional dataset.
* `Tables` – an ordered collection of `Table` objects.

Both are available from the top-level package:

```python
from tablestack import Table, Tables
```


Table
-----

### Creating tables

```python
Table(name=None, headers=None, rows=None)
```

| Attribute | Type              | Description                                   |
|-----------|-------------------|-----------------------------------------------|
| `name`    | `str \| None`     | Name of the table, e.g. a sheet or file name. |
| `headers` | `list[str]`       | Column headers.                               |
| `rows`    | `list[list[Any]]` | Row data.  Each row is a list of values.      |

Rows passed to the constructor are validated: each row must have the
same length as `headers`, or a `ValueError` is raised.  Rows are copied
into lists, so tuples are accepted too.

```python
t = Table("people", ["ID", "Name", "Age"], [(1, "Alice", 32), (2, "Bob", 33)])
```

### Indexing and iteration

| Expression     | Returns                                   |
|----------------|-------------------------------------------|
| `t[0]`         | Row 0 as a list.                          |
| `t["Name"]`    | Column `Name` as a list.                  |
| `t[1:3]`       | New `Table` with rows 1 and 2.            |
| `for row in t` | Iterates over rows.                       |

An unknown column name raises `KeyError`, an out-of-range row index
raises `IndexError`, and other key types raise `TypeError`.

Slicing works like for lists (negative indices and steps are allowed)
and returns a new `Table` with the same name and headers.  The selected
rows are copied, so changing the slice does not affect the original
table:

```python
>>> print(t[1:])
## people
| ID | Name | Age |
|----|------|-----|
| 2  | Bob  | 33  |
```

### Adding rows

```python
t.append_row([3, "Cyril", 33])
t.append_rows([[4, "Dina", 40], [5, "Erik", 41]])
```

Both methods raise `ValueError` if a row length does not match the
number of headers.

### Appending another table

```python
t.append_table(other, merge_headers=False)
```

Rows from `other` are appended to `t`, with values matched **by column
name**, so the column order of `other` does not matter.  Columns in `t`
that are missing from `other` are filled with `None`.

If `other` has columns that `t` does not have:

* with `merge_headers=False` (default), a `ValueError` is raised;
* with `merge_headers=True`, the new columns are added to `t` and
  existing rows are padded with `None`.

```python
t1 = Table("A", ["x", "y"], [[1, 2]])
t2 = Table("B", ["x", "z"], [[3, 4]])
t1.append_table(t2, merge_headers=True)
# t1.headers == ["x", "y", "z"]
# t1.rows    == [[1, 2, None], [3, None, 4]]
```

### Matching rows and looking up values

```python
t.match_rows(columns, values)
```

Returns all rows where each of `columns` equals the corresponding entry
in `values`.  Columns may be given by name or index.  A single column and
value may be passed without wrapping them in a sequence.

```python
>>> t = Table("p", ["ID", "Name", "Age"],
...           [[1, "Alice", 32], [2, "Bob", 33], [3, "Cyril", 33]])
>>> t.match_rows("Age", 33)
[[2, 'Bob', 33], [3, 'Cyril', 33]]
>>> t.match_rows(["Age", "Name"], [33, "Bob"])
[[2, 'Bob', 33]]
```

```python
t.lookup(columns, values, outcol, mode="all", default=NODEFAULT)
```

Like `match_rows()`, but returns the value(s) of column `outcol` for the
matching rows.  The `mode` argument controls what is returned:

| `mode`     | Returns                                 | Raises `LookupError` if…        |
|------------|-----------------------------------------|---------------------------------|
| `"all"`    | List of all matching values (may be empty) | never                        |
| `"first"`  | Value from the first matching row       | no rows match                   |
| `"unique"` | Value from the only matching row        | not exactly one row matches     |

If `default` is given and no rows match, `default` is returned instead
(for all modes).

```python
>>> t.lookup("Age", 33, "Name")
['Bob', 'Cyril']
>>> t.lookup("Age", 33, "Name", mode="first")
'Bob'
>>> t.lookup("Name", "Bob", "ID", mode="unique")
2
>>> t.lookup("Age", 99, "Name", mode="unique", default="n/a")
'n/a'
```

### Converting

```python
>>> t.to_dict_list()
[{'ID': 1, 'Name': 'Alice', 'Age': 32}, ...]
```

`str(t)` returns an aligned Markdown table preceded by a `## <name>`
heading (if the table has a name); `None` values are shown as empty
cells.  `repr(t)` gives a short summary such as
`<Table(name='p', columns=3, rows=3)>`.

### Reading and writing

```python
t = Table.read(path, format=None, sheet=0, **kwargs)
t.write(path=None, format=None, **kwargs)
```

See [Reading and writing](reading-and-writing.md).


Tables
------

### Creating collections

```python
Tables(tables=None)
```

```python
book = Tables([people, cities])
```

### Accessing tables

| Expression           | Returns                                           |
|----------------------|---------------------------------------------------|
| `book[0]`            | Table at index 0.                                 |
| `book["people"]`     | Table named `people` (`KeyError` if missing).     |
| `book[1:]`           | New `Tables` with all tables except the first.    |
| `book.get(n)`        | Table named `n` (`KeyError` if missing).          |
| `book.first`         | First table (`ValueError` if empty).              |
| `book.tables`        | The underlying list of tables.                    |
| `book.names`         | List of table names.                              |
| `"people" in book`   | Whether a table with that name exists.            |
| `len(book)`          | Number of tables.                                 |
| `for t in book`      | Iterates over the tables.                         |

Slicing returns a new `Tables` collection, so adding or removing tables
in it does not change the original.  The `Table` objects themselves are
shared, not copied, just as when slicing a list.

Table names are not required to be unique.  When looking up by name, the
first matching table is returned.

### Adding and removing tables

```python
book.append(table)  # append a single Table
book.append(other_tables)  # append all tables from another Tables
book.remove("cities")  # remove by name
book.remove(0)  # remove by index
```

`append()` raises `TypeError` for anything other than `Table` or
`Tables`.

> **Note:** The older names `get_table()`, `append_table()`,
> `remove_table()` and `merge_all()` are deprecated aliases for `get()`,
> `append()`, `remove()` and `merge()`, and emit a `DeprecationWarning`.

### Merging all tables

```python
merged = book.merge(merged_name="MergedTable")
```

Returns a new `Table` containing the rows of all tables.  The headers are
the union of the headers of all tables, in order of first appearance.
Missing values are filled with `None`.

```python
>>> print(book.merge("all"))
## all
| ID | Name  | Age | City | Country |
|----|-------|-----|------|---------|
| 1  | Alice | 32  |      |         |
| 2  | Bob   | 33  |      |         |
|    |       |     | Oslo | Norway  |
```

### String representations

`str(book)` returns the Markdown representation of all tables separated
by blank lines.  `repr(book)` gives a summary such as
`<Tables(count=2, names=['people', 'cities'])>`.

### Reading and writing

```python
book = Tables.read(path, format=None, sheets=None, **kwargs)
book.write(path=None, format=None, **kwargs)
```

See [Reading and writing](reading-and-writing.md).
