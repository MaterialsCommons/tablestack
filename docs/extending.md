Extending Tablestack
====================

Readers and writers are looked up by format identifier (normally the file
extension) in `tablestack.registry.FORMAT_REGISTRY`.  Each entry has the
form:

```python
"csv": {"reader": CSVReader, "writer": CSVWriter, "multi_sheet": False}
```

| Key           | Description |
|---------------|-------------|
| `reader`      | A `BaseReader` subclass, or `None` if reading is not supported. |
| `writer`      | A `BaseWriter` subclass, or `None` if writing is not supported. |
| `multi_sheet` | `True` if the format can store several tables in one file.  If `False`, writing a `Tables` list to a file creates a directory with one file per table. |

A new instance of the reader/writer class is created for every call.


Writing a reader
----------------

Subclass `tablestack.readers.base.BaseReader` and implement
`read(path, **kwargs)`.  It receives a `pathlib.Path` to a single file
and must return a `Tables` list.  `_validate_path()` checks that
the path exists and is a file.

When reading from a URL, stream or list of lines, `tablestack.read()`
copies the content to a temporary file and passes its path to the reader.
Readers that can read file-like objects directly should set the class
attribute `supports_streams = True`; their `read()` then also receives
streams (in text or binary mode, as given by the user).

```python
from pathlib import Path
from typing import Any

from tablestack import Table, Tables
from tablestack.readers.base import BaseReader
from tablestack.utils import infer_and_cast_types


class TSVReader(BaseReader):
    """Reads tab-separated files."""

    def read(
        self, path: Path, infer_types: bool = True, **kwargs: Any
    ) -> Tables:
        self._validate_path(path)
        lines = path.read_text(
            encoding=kwargs.get("encoding", "utf-8")
        ).splitlines()
        headers, *rows = (line.split("\t") for line in lines)
        table = Table(name=path.stem, headers=headers, rows=rows)
        if infer_types:
            infer_and_cast_types(table)
        return Tables([table])
```


Writing a writer
----------------

Subclass `tablestack.writers.base.BaseWriter` and implement
`write(data, path=None, **kwargs)`.  `data` may be a `Table` or a
`Tables`; if `path` is `None`, return the serialised string, otherwise
write the file and return `None`.  Useful helpers:

* `_ensure_tables(data)` – normalises `data` to a `Tables` list.
* `_validate_write_path(path)` – raises `IsADirectoryError` if `path` is
  a directory.
* `_ensure_directory(path)` – creates missing parent directories.
* `_handle_write_error(path, error)` – re-raises as `PermissionError`
  with a helpful message.

```python
from pathlib import Path
from typing import Any

from tablestack import Table, Tables
from tablestack.writers.base import BaseWriter


class TSVWriter(BaseWriter):
    """Writes a single table as tab-separated values."""

    def write(
        self, data: Table | Tables, path: Path | None = None, **kwargs: Any
    ) -> str | None:
        self._validate_write_path(path)
        table = self._ensure_tables(data).first
        lines = ["\t".join(map(str, table.headers))]
        lines += [
            "\t".join("" if v is None else str(v) for v in row)
            for row in table.rows
        ]
        text = "\n".join(lines) + "\n"
        if path is None:
            return text
        self._ensure_directory(path)
        try:
            path.write_text(text, encoding=kwargs.get("encoding", "utf-8"))
        except PermissionError as e:
            self._handle_write_error(path, e)
        return None
```


Registering the format
----------------------

```python
from tablestack.registry import FORMAT_REGISTRY

FORMAT_REGISTRY["tsv"] = {
    "reader": TSVReader,
    "writer": TSVWriter,
    "multi_sheet": False,
}
```

After registration, the format works with all I/O functions:

```python
import tablestack

tables = tablestack.read("data.tsv")
tablestack.write(tables.first, "copy.tsv")  # a single table -> copy.tsv
tablestack.write(tables, "copy.tsv")  # a list of tables -> copy/<name>.tsv
```

Since `multi_sheet` is `False`, writing a `Tables` list to a file
creates a directory with one file per table, just like for CSV.

To add a format permanently to Tablestack, add the reader and writer
modules under `tablestack/readers/` and `tablestack/writers/`, register
them in `tablestack/registry.py`, and add tests in `tests/`.
