Tablestack
==========
A Python package that provides an abstraction for a stack of tables.

Tablestack has minimal dependencies apart from the standard library.

It offers a unified interface for reading, manipulating and writing
tabular data across several file formats (CSV, Excel, JSON and Markdown).
Reading always returns a `Tables` collection, so your code behaves the
same whether a source contains one table or many.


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

For a development setup, see [docs/installation.md](https://github.com/MaterialsCommons/tablestack/blob/main/docs/installation.md#development-installation).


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

book = tablestack.read("book.xlsx")  # always returns a Tables collection
print(book["people"])  # aligned Markdown table
print(book["people"]["Name"])  # ['Alice', 'Bob']
print(book["people"].lookup("Name", "Bob", "Age", mode="unique"))  # 33
```


Documentation
-------------
The full documentation is in the [docs](https://github.com/MaterialsCommons/tablestack/blob/main/docs/index.md) folder:

* [Installation](https://github.com/MaterialsCommons/tablestack/blob/main/docs/installation.md) – uv, pip, optional extras and
  development setup
* [Getting started](https://github.com/MaterialsCommons/tablestack/blob/main/docs/getting-started.md) – a short tour of the package
* [Reading and writing](https://github.com/MaterialsCommons/tablestack/blob/main/docs/reading-and-writing.md) – formats,
  directories, sheet selection and type inference
* [Data model](https://github.com/MaterialsCommons/tablestack/blob/main/docs/data-model.md) – the `Table` and `Tables` classes
* [API reference](https://github.com/MaterialsCommons/tablestack/blob/main/docs/api-reference.md) – all public functions, classes
  and methods
* [Extending Tablestack](https://github.com/MaterialsCommons/tablestack/blob/main/docs/extending.md) – adding new file formats


License
-------
See [LICENSE](https://github.com/MaterialsCommons/tablestack/blob/main/LICENSE).
