[![Tablestack](https://raw.githubusercontent.com/MaterialsCommons/tablestack/main/docs/assets/logo-wordmark.svg)](https://materialscommons.github.io/tablestack/)

[![PyPI version](https://img.shields.io/pypi/v/tablestack)](https://pypi.org/project/tablestack/)
[![Python versions](https://img.shields.io/pypi/pyversions/tablestack)](https://pypi.org/project/tablestack/)
[![License: MIT](https://img.shields.io/pypi/l/tablestack)](https://github.com/MaterialsCommons/tablestack/blob/main/LICENSE)
[![CI Tests](https://github.com/MaterialsCommons/tablestack/actions/workflows/ci_tests.yml/badge.svg?branch=main)](https://github.com/MaterialsCommons/tablestack/actions/workflows/ci_tests.yml)
[![Documentation](https://github.com/MaterialsCommons/tablestack/actions/workflows/cd_docs.yml/badge.svg?branch=main)](https://materialscommons.github.io/tablestack/)

A Python package that provides a unified interface for reading, manipulating and
writing a list of tables.
It has no dependencies outside the standard library (Excel support requires
`openpyxl`) and supports several file formats: CSV and Excel (read and write),
and JSON and Markdown (write only).
Reading always returns a `Tables` list, so your code behaves the
same whether a source contains one table or many.


Documentation
-------------
The full documentation is available at <https://materialscommons.github.io/tablestack/>:

* [Installation](https://materialscommons.github.io/tablestack/installation/) – uv, pip, optional extras and
  development setup
* [Getting started](https://materialscommons.github.io/tablestack/getting-started/) – a short tour of the package
* [Reading and writing](https://materialscommons.github.io/tablestack/reading-and-writing/) – formats,
  directories, sheet selection and type inference
* [Data model](https://materialscommons.github.io/tablestack/data-model/) – the `Table` and `Tables` classes
* [API reference](https://materialscommons.github.io/tablestack/api-reference/) – all public functions, classes
  and methods
* [Extending Tablestack](https://materialscommons.github.io/tablestack/extending/) – adding new file formats


Installation
------------
Tablestack requires Python 3.11 or later.  Excel support is optional and
enabled with the `excel` extra (installs `openpyxl`).

### With uv

```shell
uv add tablestack            # core package
uv add "tablestack[excel]"   # with Excel support
```

or, to install into the active environment without modifying a project:

```shell
uv pip install "tablestack[excel]"
```

### With pip

```shell
pip install tablestack            # core package
pip install "tablestack[excel]"   # with Excel support
```

### From source

```shell
pip install "tablestack[excel] @ git+https://github.com/MaterialsCommons/tablestack.git"
```

For a development setup, see [Development installation](https://materialscommons.github.io/tablestack/installation/#development-installation).


Quick example
-------------
```python
import tablestack
from tablestack import Table, Tables

people = Table(
    "people", ["ID", "Name", "Age"], [[1, "Alice", 32], [2, "Bob", 33]]
)
cities = Table("cities", ["City", "Country"], [["Oslo", "Norway"]])
book = Tables([people, cities])

tablestack.write(book, "book.xlsx")  # one sheet per table
tablestack.write(book, "export.csv")  # export/people.csv, export/cities.csv

book = tablestack.read("book.xlsx")  # always returns a Tables list
print(book["people"])  # aligned Markdown table
print(book["people"]["Name"])  # ['Alice', 'Bob']
print(book["people"].lookup("Name", "Bob", "Age", mode="unique"))  # 33
```


License
-------
See [LICENSE](https://github.com/MaterialsCommons/tablestack/blob/main/LICENSE).
