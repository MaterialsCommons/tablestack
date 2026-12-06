Installation
============

Tablestack requires Python 3.11 or later.  The core package has no
dependencies outside the standard library.  Support for Excel files is
provided through the optional `excel` extra, which installs
[openpyxl](https://openpyxl.readthedocs.io/).


Optional extras
---------------

| Extra     | Installs                                   | Use for                          |
|-----------|--------------------------------------------|----------------------------------|
| `excel`   | `openpyxl`                                 | Reading/writing `.xlsx`/`.xlsm`  |
| `testing` | `excel` + `pytest`, `pytest-cov`           | Running the test suite           |
| `docs`    | `zensical`                                 | Building the documentation       |
| `dev`     | `testing` + `docs` + `pre-commit`, `ruff`  | Development of Tablestack itself |


Installing with uv
------------------

Add Tablestack as a dependency to a uv-managed project:

```shell
uv add tablestack
```

With Excel support:

```shell
uv add "tablestack[excel]"
```

To install into the currently active virtual environment without
modifying a project's `pyproject.toml`:

```shell
uv pip install "tablestack[excel]"
```

To install the latest version directly from GitHub:

```shell
uv add "tablestack[excel] @ git+https://github.com/MaterialsCommons/tablestack.git"
```


Installing with pip
-------------------

It is recommended to install into a virtual environment:

```shell
python -m venv .venv
source .venv/bin/activate      # On Windows: .venv\Scripts\activate
```

Then install Tablestack:

```shell
pip install tablestack
```

With Excel support:

```shell
pip install "tablestack[excel]"
```

To install the latest version directly from GitHub:

```shell
pip install "tablestack[excel] @ git+https://github.com/MaterialsCommons/tablestack.git"
```


Development installation
------------------------

Clone the repository:

```shell
git clone https://github.com/MaterialsCommons/tablestack.git
cd tablestack
```

### With uv

```shell
uv sync --extra dev
uv run pre-commit install
uv run pytest
```

### With pip

```shell
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
pytest
```

### Building the documentation

The documentation in `docs/` is built with [Zensical](https://zensical.org)
using the configuration in `mkdocs.yml`.  It is deployed to
<https://materialscommons.github.io/tablestack/> on every push to `main`.

To preview the documentation locally with live reload, run:

```shell
uv run zensical serve
```

and open <http://localhost:8000/>.  To check for broken links the same
way as CI does, run:

```shell
uv run zensical build --strict
```

### Making a release

The package version is not written in `pyproject.toml`.  It is derived
from the latest git tag by [hatch-vcs](https://github.com/ofek/hatch-vcs).
To make a release:

1. Make sure CI passes on `main`.
2. On GitHub, go to **Releases → Draft a new release** and create a new
   tag following [semantic versioning](https://semver.org/) with a `v`
   prefix, e.g. `v0.2.0`.
3. Publish the release.  The *Publish to PyPI* workflow then builds and
   uploads `tablestack 0.2.0` to PyPI.

Builds from commits that are not tagged get a development version such
as `0.2.1.dev3+g1a2b3c4`, which cannot be uploaded to PyPI.  To see the
version of your current checkout, run:

```shell
uvx hatch version
```

(`uv version` does not work with versions derived from git.)

In Python, the installed version is available as `tablestack.__version__`:

```python
>>> import tablestack
>>> tablestack.__version__
'0.2.0'
```

`__version__` is read with `importlib.metadata` from the metadata
recorded when the package was installed.  For editable installs it is
updated when you reinstall, e.g. by running `uv sync`.  When running
directly from a source tree that has never been installed, `__version__`
is `"0.0.0+unknown"`.


Verifying the installation
--------------------------

```python
>>> import tablestack
>>> t = tablestack.Table("demo", ["A", "B"], [[1, 2]])
>>> print(t)
## demo
| A | B |
|---|---|
| 1 | 2 |
```

If you try to read or write an Excel file without `openpyxl` installed,
an `ImportError` is raised with instructions for installing the `excel`
extra.
