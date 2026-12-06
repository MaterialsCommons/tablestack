Tablestack documentation
========================

Tablestack is a small Python package that provides an abstraction for a
*stack of tables*: an ordered collection of named, two-dimensional tables,
much like the sheets in a spreadsheet workbook.  It offers a unified
interface for reading, manipulating and writing such data across several
file formats, with no required dependencies outside the standard library.

Contents
--------

1. [Installation](installation.md) – installing with uv or pip, optional
   extras and a development setup.
2. [Getting started](getting-started.md) – a short tour of the most
   important features.
3. [Reading and writing](reading-and-writing.md) – supported formats,
   multi-table handling, directories, sheet selection and type inference.
4. [Data model](data-model.md) – the `Table` and `Tables` classes in
   detail: indexing, appending, merging, lookups and conversions.
5. [API reference](api-reference.md) – reference for all public
   functions, classes and methods.
6. [Extending Tablestack](extending.md) – how to add support for new
   file formats.

Key concepts
------------

* **`Table`** – a single two-dimensional dataset with an optional name, a
  list of column headers and a list of rows.
* **`Tables`** – an ordered collection of `Table` objects that can be
  accessed by index or by name.
* **`read()` / `write()`** – format-agnostic I/O functions.  Reading
  *always* returns a `Tables` collection, regardless of whether the
  source contains one or many tables, so your code behaves predictably.

Supported formats
-----------------

| Format   | Extension(s)      | Read | Write | Multiple tables per file | Requires     |
|----------|-------------------|:----:|:-----:|:------------------------:|--------------|
| CSV      | `.csv`            | ✔    | ✔     | ✘ (one file per table)   | –            |
| Excel    | `.xlsx`, `.xlsm`  | ✔    | ✔     | ✔ (one sheet per table)  | `openpyxl`   |
| JSON     | `.json`           | ✘    | ✔     | ✔                        | –            |
| Markdown | `.md`             | ✘    | ✔     | ✔                        | –            |

See [Reading and writing](reading-and-writing.md#supported-formats) for
details.
