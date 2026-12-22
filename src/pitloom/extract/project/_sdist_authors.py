# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The authors an sdist's archived ``pyproject.toml`` declares, which
replace ``PKG-INFO``'s: ``[project].authors``, else ``[tool.poetry]``'s,
a list of placeholders only being no statement
(:func:`~pitloom.extract.authors.states_authors`).

See also: :mod:`pitloom.extract.project.sdist` (the reader).
"""

from __future__ import annotations

from typing import Any, NamedTuple

from pitloom.core.project import ProjectMetadata
from pitloom.extract.authors import author_entry, states_authors
from pitloom.extract.project._pyproject_fields import pyproject_entry
from pitloom.extract.project.poetry import (
    parse_poetry_authors,
    poetry_authors_entry,
)

__all__ = ["DeclaredAuthors", "apply_declared_authors", "declared_authors"]


class DeclaredAuthors(NamedTuple):
    """The authors a ``pyproject.toml`` declares, and their provenance."""

    authors: list[dict[str, str]]
    source: str


def _poetry_authors(pyproject: Any, container: str) -> DeclaredAuthors | None:
    """``[tool.poetry].authors`` (``"Name <email>"`` strings, never split)
    as the directory reads them, or ``None`` when not a list of strings;
    the archive *container* holds the file."""
    tool = pyproject.get("tool") if isinstance(pyproject, dict) else None
    poetry = tool.get("poetry") if isinstance(tool, dict) else None
    declared = poetry.get("authors") if isinstance(poetry, dict) else None
    if not isinstance(declared, list) or not all(
        isinstance(entry, str) for entry in declared
    ):
        return None
    authors = parse_poetry_authors(declared)
    if not states_authors(declared, authors):
        return None
    return DeclaredAuthors(authors, poetry_authors_entry(container))


def declared_authors(pyproject: Any, container: str) -> DeclaredAuthors | None:
    """``[project].authors`` of a parsed ``pyproject.toml`` as
    ``{name?, email?}`` dicts in declared order (each read as every
    surface reads one, :func:`~pitloom.extract.authors.author_entry`), else,
    as the directory fills that gap, ``[tool.poetry].authors``
    (:func:`_poetry_authors`);
    ``None`` when neither is declared as a list of tables with string
    values or of strings (``PKG-INFO`` then stays the source). The archive
    *container* holds the file."""
    proj = pyproject.get("project") if isinstance(pyproject, dict) else None
    declared = proj.get("authors") if isinstance(proj, dict) else None
    if declared is None:
        return _poetry_authors(pyproject, container)
    if not isinstance(declared, list):
        return None
    authors: list[dict[str, str]] = []
    for entry in declared:
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(key, ""), str) for key in ("name", "email")
        ):
            return None
        author = author_entry(entry.get("name"), entry.get("email"))
        if author:
            authors.append(author)
    if not states_authors(declared, authors):
        return _poetry_authors(pyproject, container)
    return DeclaredAuthors(
        authors, pyproject_entry("authors", "project.authors", container)
    )


def apply_declared_authors(
    metadata: ProjectMetadata, declared: DeclaredAuthors | None
) -> None:
    """Take *metadata*'s authors from the archive's ``pyproject.toml``
    (*declared*, :func:`declared_authors`) when it declares them:
    ``PKG-INFO`` lists authors with an address before the others, the
    declared order is only in ``pyproject.toml`` (see
    :func:`~pitloom.extract.authors.author_pairs`)."""
    if declared is None:
        return
    metadata.authors = declared.authors
    metadata.provenance["authors"] = declared.source
