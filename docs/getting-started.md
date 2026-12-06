Getting started
===============

This page gives a short tour of Tablestack.  See
[Installation](installation.md) if you have not installed it yet.


Creating a table
----------------

A `Table` has an optional name, a list of column headers and a list of
rows.  Printing a table gives an aligned Markdown representation:

```python
from tablestack import Table, Tables

people = Table(
    name="people",
    headers=["ID", "Name", "Age"],
    rows=[[1, "Alice", 32], [2, "Bob", 33], [3, "Cyril", 33]],
)
print(people)
```

```text
## people
| ID | Name  | Age |
|----|-------|-----|
| 1  | Alice | 32  |
| 2  | Bob   | 33  |
| 3  | Cyril | 33  |
```

Every row must have the same length as the headers; otherwise a
`ValueError` is raised.


Accessing data
--------------

Index a table with an integer to get a row, with a string to get a
column, or with a slice to get a new table with a subset of the rows:

```python
>>> people[0]
[1, 'Alice', 32]
>>> people["Name"]
['Alice', 'Bob', 'Cyril']
>>> people[1:]
<Table(name='people', columns=3, rows=2)>
>>> for row in people:
...     print(row)
[1, 'Alice', 32]
[2, 'Bob', 33]
[3, 'Cyril', 33]
```

Look up values in one column based on values in another:

```python
>>> people.lookup("Age", 33, "Name")                 # all matches
['Bob', 'Cyril']
>>> people.lookup("Name", "Bob", "Age", mode="unique")
33
>>> people.lookup("Name", "Dave", "Age", default=None)
```


Collections of tables
---------------------

A `Tables` object is an ordered collection of tables, accessible by index
or by name:

```python
cities = Table("cities", ["City", "Country"], [["Oslo", "Norway"]])
book = Tables([people, cities])

>>> book.names
['people', 'cities']
>>> book["cities"] is cities
True
>>> "people" in book
True
>>> len(book)
2
```


Reading and writing files
-------------------------

The file format is inferred from the file extension:

```python
import tablestack

# Write all tables to an Excel workbook – one sheet per table
tablestack.write(book, "book.xlsx")

# Read it back – always returns a Tables collection
book2 = tablestack.read("book.xlsx")
```

Formats that cannot hold several tables in one file, such as CSV, are
written to a directory with one file per table.  The same path can be
passed back to `read()`:

```python
# Creates export/people.csv and export/cities.csv
tablestack.write(book, "export.csv")

# Reads all CSV files in export/
book3 = tablestack.read("export.csv")
```

If you only expect a single table, use `Table.read()`:

```python
people = Table.read("people.csv")
```

Omit the path to get the serialised data as a string:

```python
>>> print(tablestack.write(people, format="csv"))
ID,Name,Age
1,Alice,32
2,Bob,33
3,Cyril,33
```

`Table` and `Tables` also have `write()` methods, so
`people.write("people.json")` is equivalent to
`tablestack.write(people, "people.json")`.


Next steps
----------

* [Reading and writing](reading-and-writing.md) describes formats,
  directories, sheet selection and type inference in detail.
* [Data model](data-model.md) describes everything you can do with
  `Table` and `Tables`.
