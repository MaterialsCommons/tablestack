"""Model representing a list of Table objects."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import IO, Any, overload

from tablestack.compat import deprecated

from .table import Table, occurrence_keys


class Tables:
    """
    Represents a list of Table objects.

    This class provides a unified interface for managing multiple datasets
    (e.g., sheets in an Excel workbook), allowing for iteration, indexing,
    and merging.
    """

    def __init__(self, tables: list[Table] | None = None) -> None:
        """
        Initializes list of Tables.

        Args:
            tables (List[Table], optional): A list of Table objects.
        """
        self._tables: list[Table] = []
        if tables:
            for t in tables:
                self.append(t)

    # --- Dunder Methods ---

    def __str__(self) -> str:
        """
        Returns a string representation of all tables in the list.

        Returns:
            str: The formatted Markdown data for all constituent tables.
        """
        if not self._tables:
            return "Empty Tables list"
        return "\n\n".join(str(t) for t in self._tables)

    def __repr__(self) -> str:
        """
        Returns a detailed string representation of the Tables list.

        Returns:
            str: Representation of tables detailing count and names.
        """
        table_names = [
            t.name if t.name else str(i) for i, t in enumerate(self._tables)
        ]
        return f"<Tables(count={len(self._tables)}, names={table_names})>"

    @overload
    def __getitem__(self, key: int | str) -> Table: ...

    @overload
    def __getitem__(self, key: slice) -> Tables: ...

    def __getitem__(self, key: int | str | slice) -> Table | Tables:
        """
        Allows indexing to get a table by integer index or by name, or a
        subset of the tables by slice.

        Args:
            key (Union[int, str, slice]): The integer index, string name or
                slice.

        Returns:
            Union[Table, Tables]: The requested table, or for a slice, a new
                Tables object with the selected tables.  The Table objects
                themselves are not copied.

        Raises:
            KeyError: If a string key is not found.
            IndexError: If an integer key is out of bounds.
            TypeError: If the key is not an int, str or slice.
        """
        if isinstance(key, int):
            return self._tables[key]
        if isinstance(key, str):
            return self.get(key)
        if isinstance(key, slice):
            return Tables(self._tables[key])
        raise TypeError(
            "Key must be an integer (index), string (table name) or slice."
        )

    def __iter__(self) -> Iterator[Table]:
        """
        Allows iterating over the tables in the list sequentially.

        Returns:
            Iterator[Table]: An iterator yielding each table.
        """
        return iter(self._tables)

    def __len__(self) -> int:
        """
        Returns the number of tables.

        Returns:
            Number of tables.
        """
        return len(self._tables)

    def __contains__(self, name: str) -> bool:
        """
        Returns whether there is a table named `name`.

        Args:
            name: Name of table to look for.

        Returns:
            Whether there exists a table with this name.

        """
        return any(table.name == name for table in self._tables)

    # --- Properties ---

    @property
    def tables(self) -> list[Table]:
        """
        Retrieves all tables in the list.

        Returns:
            List[Table]: A list of all stored Table objects.
        """
        return self._tables

    @property
    def names(self) -> list[str | None]:
        """
        Retrieves table names.

        Returns:
            List[str]: A list of table names.
        """
        return [t.name for t in self._tables]

    @property
    def first(self) -> Table:
        """
        Convenience property to retrieve the first table in the list.

        Returns:
            Table: The first Table added to the list.

        Raises:
            ValueError: If the tables list contains no tables.
        """
        if not self._tables:
            raise ValueError("The Tables list is empty.")
        return self._tables[0]

    # --- Class Methods ---

    @classmethod
    def read(
        cls,
        path: str | Path | IO[Any] | Iterable[str],
        format: str | None = None,
        sheets: list | None = None,
        **kwargs: Any,
    ) -> Tables:
        """
        Reads a file, directory, URL, stream or list of lines into a
        Tables list instance.

        If `format` is not provided, it is inferred from the path's extension,
        regardless of whether the path points to a file or a directory.

        Args:
            path: Path to a file or directory, URL, readable file-like
                object or iterable of lines.  See `tablestack.read()`.
            format (Optional[str], optional): Format override.
            sheets (Union[str, int]): Name or number of selected sheets to
                load.
            **kwargs: Extra parameters passed to the reader.

        Returns:
            Tables: The parsed tables list.
        """
        from tablestack.io import read

        return read(path, format=format, sheets=sheets, **kwargs)

    # --- Instance Methods ---

    def write(
        self,
        path: str | Path | None = None,
        format: str | None = None,
        **kwargs: Any,
    ) -> str | None:
        """
        Writes this Tables list directly to a file or returns a string.

        Args:
            path (Optional[Union[str, Path]], optional): Destination path.
            format (Optional[str], optional): Format override.
            **kwargs: Extra parameters passed to the writer.

        Returns:
            Optional[str]: Serialized string if path is None, else None.
        """
        from tablestack.io import write

        return write(self, path=path, format=format, **kwargs)

    def get(self, name: str) -> Table:
        """
        Retrieves a specific table by its name.

        Args:
            name (str): The name of the table to retrieve.

        Returns:
            Table: The matching table.

        Raises:
            KeyError: If a table with the given name does not exist.
        """
        for t in self._tables:
            if t.name == name:
                return t
        raise KeyError(f"Table '{name}' not found.")

    def append(self, table: Table | Tables) -> None:
        """
        Appends a Table or Tables object to the end of the list.

        Args:
            table (Table or Tables): The table(s) instance to add.
        """
        if isinstance(table, Table):
            self._tables.append(table)
        elif isinstance(table, Tables):
            self._tables.extend(table.tables)
        else:
            raise TypeError(
                "Tables.append() can only append Table or Tables objects."
            )

    def remove(self, key: int | str) -> None:
        """
        Removes a table from the list by its index or name.

        Args:
            key (Union[int, str]): The index or name of the table to remove.

        Raises:
            KeyError: If a table with the given name does not exist.
            IndexError: If an integer key is out of bounds.
            TypeError: If the key is neither an int nor a str.
        """
        if isinstance(key, int):
            del self._tables[key]
        elif isinstance(key, str):
            table_to_remove = self.get(key)
            self._tables.remove(table_to_remove)
        else:
            raise TypeError(
                "Key must be an integer (index) or string (table name)."
            )

    def merge(self, merged_name: str = "MergedTable") -> Table:
        """
        Merges all tables in the list into a single, combined Table.

        Columns present in some tables but missing in others are dynamically
        filled with None values.  Repeated headers are matched by
        occurrence, i.e. the n-th column with a given header in each table
        ends up in the same column.

        Args:
            merged_name (str, optional): The name for the newly merged table.
                Defaults to "MergedTable".

        Returns:
            Table: A new Table containing all row data aligned to one schema.
        """
        # Repeated headers are matched by occurrence
        all_keys: list[tuple[str, int]] = []
        seen: set[tuple[str, int]] = set()
        for table in self._tables:
            for key in occurrence_keys(table.headers):
                if key not in seen:
                    seen.add(key)
                    all_keys.append(key)

        merged_table = Table(
            name=merged_name, headers=[h for h, _ in all_keys]
        )
        for table in self._tables:
            keys = occurrence_keys(table.headers)
            for row in table.rows:
                row_dict = dict(zip(keys, row, strict=True))
                merged_row = [row_dict.get(k) for k in all_keys]
                merged_table.rows.append(merged_row)

        return merged_table

    # --- Deprecated Aliases ---

    @deprecated("Tables.get_table() is deprecated. Use Tables.get() instead.")
    def get_table(self, name: str) -> Table:
        """Deprecated alias for `get()`."""
        return self.get(name)

    @deprecated(
        "Tables.append_table() is deprecated. Use Tables.append() instead."
    )
    def append_table(self, table: Table) -> None:
        """Deprecated alias for `append()`."""
        self.append(table)

    @deprecated(
        "Tables.remove_table() is deprecated. Use Tables.remove() instead."
    )
    def remove_table(self, key: int | str) -> None:
        """Deprecated alias for `remove()`."""
        self.remove(key)

    @deprecated(
        "Tables.merge_all() is deprecated. Use Tables.merge() instead."
    )
    def merge_all(self, merged_name: str = "MergedTable") -> Table:
        """Deprecated alias for `merge()`."""
        return self.merge(merged_name)
