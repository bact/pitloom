# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python project metadata from setup.py using AST parsing.

See also: :mod:`pitloom.extract.project.setup_calls` (which call),
:mod:`pitloom.extract.project.setuptools_cfg` (setup.cfg parsing)
and :mod:`pitloom.extract.project.setuptools` (facade).
"""

from __future__ import annotations

import ast
import logging
from collections.abc import Collection
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core.config import PitloomConfig
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.internal_error import reraise_internal
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.project import ProjectMetadata
from pitloom.core.project_file import read_project_file
from pitloom.extract.project._field_agreement import shown_value
from pitloom.extract.project._pkg_info import pkg_info_version
from pitloom.extract.project._setup_keyword_values import (
    SETUP_OPTIONS,
    UNREADABLE,
    same_value,
)
from pitloom.extract.project._setup_literal import UNRESOLVABLE, ast_literal
from pitloom.extract.project._setuptools_build import build_setuptools_metadata
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    placeholder_option,
    stated_option,
    unknown_option,
    unread_extras,
)
from pitloom.extract.project.setup_calls import (
    calls_of_one_project,
    possible_setup_calls,
    setup_calls,
)
from pitloom.extract.python_parse import parse_source, python_limit
from pitloom.messages import CodedValueError, Line, emit
from pitloom.messages.files import file_unreadable_error
from pitloom.messages.metadata import (
    KEYWORD_BLANK_LINE,
    KEYWORD_COMPUTED_LINE,
    KEYWORD_DIFFERS_UNKNOWN_LINE,
    KEYWORD_ELSEWHERE_LINE,
    KEYWORD_NAME_DIFFERS_LINE,
    KEYWORD_NOT_LITERAL_LINE,
    KEYWORD_SDIST_LINE,
    KEYWORD_UNPACKED_LINE,
    KEYWORD_UNREAD_LINE,
    METADATA_INVALID,
    METADATA_MALFORMED,
    METADATA_USE,
    PROJECT_NAME_MISSING,
    PYTHON_LIMIT_LINE,
    PYTHON_LINE,
    SETUP_PY_NAME_LINE,
)
from pitloom.messages.targets import input_not_found, is_input_file

log = logging.getLogger(__name__)


def _warn_undeclared(
    file: Path, line: Line, quiet: bool, *, name: str, **values: object
) -> None:
    """The ``WARNING:`` *line* (of ``metadata-invalid``) that the ``setup()``
    keyword *name* of *file* is treated as undeclared, with *values*; silent
    when *quiet*."""
    if not quiet:
        emit(
            log,
            METADATA_INVALID,
            logging.WARNING,
            line=line,
            once=None,
            extra=None,
            frame=None,
            frame_values=None,
            file=file,
            name=name,
            **values,
        )


class SetupKeywords(NamedTuple):
    """The keywords of a ``setup.py``'s ``setup()`` call of
    :data:`~pitloom.extract.project._setup_keyword_values.SETUP_OPTIONS`:
    those *stated* as a literal, with their values, and those *given* in
    another way, whose value only running the file tells, with the ``WARNING:``
    line that says why."""

    stated: dict[str, Any]
    given: dict[str, Line]


#: The keywords of one ``setup()`` call, ``None`` for its ``**``.
_Call = dict[str | None, ast.expr]


def _agreed(key: str, calls: list[_Call]) -> tuple[Any, Line | None]:
    """The value the *calls* give the keyword *key* alike, in any spelling
    (:func:`~pitloom.extract.project._setup_keyword_values.same_value`), as
    the first writes it, or the line that says why there is none."""
    values: list[Any] = []  # at most two: the first, and one that differs
    computed = elsewhere = False
    for call in calls:
        if key not in call and None in call:
            elsewhere = True
            continue
        value = ast_literal(call[key]) if key in call else None
        if value is UNRESOLVABLE:
            computed = True
            continue
        if len(values) < 2 and not (values and same_value(key, values[0], value)):
            values.append(value)
    if computed and not any(value is not None for value in values):
        return None, KEYWORD_COMPUTED_LINE
    if elsewhere:
        return None, KEYWORD_ELSEWHERE_LINE
    if computed:
        return None, KEYWORD_DIFFERS_UNKNOWN_LINE
    return values[0], None if len(values) == 1 else KEYWORD_DIFFERS_UNKNOWN_LINE


def _stated_name(calls: list[_Call]) -> tuple[Any, Line | None]:
    """The ``name`` of the first of *calls* that states one as a literal, with
    the line for another that computes it, or the line that says why there is
    none."""
    values = [ast_literal(call["name"]) for call in calls if "name" in call]
    computed = any(value is UNRESOLVABLE for value in values)
    literals = [value for value in values if value is not UNRESOLVABLE]
    for value in literals:
        if isinstance(value, str) and value.strip():
            return value, KEYWORD_NAME_DIFFERS_LINE if computed else None
    if computed:
        return None, KEYWORD_NOT_LITERAL_LINE
    return next((value for value in literals if value is not None), None), None


def _extract_setup_kwargs(
    tree: ast.Module, *, file: Path, quiet: bool = False
) -> SetupKeywords:
    """The keywords of the ``setup()`` call of *file* (parsed to *tree*), of
    several calls that may run
    (:func:`~pitloom.extract.project.setup_calls.possible_setup_calls`) those
    they all give alike, but for the ``name``, which one need not state. Of
    calls that name different projects, those of the first are read, with a
    ``WARNING:``; so has each ``**`` unpacking (it may hold a keyword), once
    per name; none when *quiet* (default ``False``), for a caller re-reading
    the same file a second time.
    """
    possible = possible_setup_calls(tree)
    found = calls_of_one_project(possible)
    calls: list[_Call] = [{kw.arg: kw.value for kw in c.keywords} for c in found]
    name, name_line = _stated_name(calls)
    if name is not None and (name_line is not None or len(found) < len(possible)):
        line, name_line = KEYWORD_NAME_DIFFERS_LINE, None
        _warn_undeclared(file, line, quiet, name="name", value=shown_value(name))
    # Named only when a plain name: unparsing an expression recurses.
    held = [kw.value for call in found for kw in call.keywords if kw.arg is None]
    names = [value.id if isinstance(value, ast.Name) else "..." for value in held]
    for unpacked in dict.fromkeys(names):
        _warn_undeclared(file, KEYWORD_UNPACKED_LINE, quiet, name=f"**{unpacked}")
    stated: dict[str, Any] = {}
    given: dict[str, Line] = {}
    for key in dict.fromkeys(key for call in calls for key in call):
        if key is None or key not in SETUP_OPTIONS:
            continue
        value, why = (name, name_line) if key == "name" else _agreed(key, calls)
        if why is None:
            stated[key] = value
        else:
            given[key] = why
    return SetupKeywords(stated, given)


#: The options of which ``setup.cfg``'s value is taken where ``setup.py``'s is
#: not known: a project with no name has no SBOM.
_ELSE_SETUP_CFG: Final = frozenset({"name"})

#: Options setuptools normalises before applying ``setup.cfg``
#: (``Distribution.__init__``): ``version=0`` is ``"0"``, given;
#: ``install_requires=["# x"]`` is ``[]``, not given.
_NORMALISED = frozenset({"version", "install_requires"})


def _option(key: str, raw: Any, file: Path, quiet: bool) -> SetupOption | None:
    """*raw*, the value of the ``setup()`` keyword *key* of *file*, as an
    option, or ``None``: quietly for ``None`` (setuptools'
    own "not set"), with a ``WARNING:`` when Pitloom cannot use it: of a
    type it does not read (some setuptools converts, as ``url=1``), or a
    blank string (setuptools keeps it, stating nothing). A placeholder
    version (``UNKNOWN``,
    :func:`~pitloom.core.placeholder_words.is_placeholder_word`) is a
    :func:`~pitloom.extract.project._setuptools_options.placeholder_option`."""
    if raw is None:
        return None
    label, parse = SETUP_OPTIONS[key]
    value = parse(raw)
    if value is UNREADABLE:
        _warn_undeclared(
            file, KEYWORD_UNREAD_LINE, quiet, name=key, value=shown_value(raw)
        )
        return None
    if isinstance(raw, str) and raw and not raw.strip():
        _warn_undeclared(file, KEYWORD_BLANK_LINE, quiet, name=key)
        return None
    if isinstance(value, str):
        value = value or None
    if key == "version" and is_placeholder_word("version", value):
        return placeholder_option()  # no value, as setuptools reads it back
    # setuptools normalises these before it applies setup.cfg
    given = bool(value) if key in _NORMALISED else bool(raw)
    origin = FieldOrigin("setup.py", f"setup({label}=...)")
    return stated_option(value, origin, key, given=given)


def _hides_extras(tree: ast.Module) -> bool:
    """Whether *tree* may declare extras that cannot be read: its
    ``setup()`` call has an ``extras_require`` other than ``None``, or a
    ``**`` unpacking; or there is no such call to be found."""
    calls = setup_calls(tree)
    return not calls or any(
        kw.arg is None
        or (kw.arg == "extras_require" and ast_literal(kw.value) is not None)
        for call in calls
        for kw in call.keywords
    )


def _given_options(
    keywords: SetupKeywords, file: Path, quiet: bool, sdist_of: str | None
) -> SetupOptions:
    """The options whose value *file* computes, or its calls do not agree on:
    not known, but for the ``name``, with a ``WARNING:`` for each. A computed
    ``version`` is that of the ``PKG-INFO`` a build of the project left beside
    *file*, where *sdist_of* (the name ``setup.cfg`` gives, ``""`` for none)
    is not ``None``."""
    options: SetupOptions = {}
    for key, line in keywords.given.items():
        if key == "version" and sdist_of is not None and line is KEYWORD_COMPUTED_LINE:
            name = keywords.stated.get("name") or sdist_of
            version, entry = pkg_info_version(file.parent, name)
            if version is not None and entry is not None:
                options[key] = SetupOption(version, entry, unknown=True)
                taken = KEYWORD_SDIST_LINE
                _warn_undeclared(file, taken, quiet, name=key, value=version)
                continue
        _warn_undeclared(file, line, quiet, name=key)
        if key not in _ELSE_SETUP_CFG:
            options[key] = unknown_option()
    return options


def read_setup_py_options(
    project_dir: Path,
    *,
    quiet: bool = False,
    wanted: Collection[str] | None = None,
    sdist_of: str | None = None,
) -> SetupOptions:
    """The setuptools options ``setup.py``'s ``setup()`` call states as
    literals (see :func:`_extract_setup_kwargs`), ``name`` not required; one
    given in another way is
    :func:`~pitloom.extract.project._setuptools_options.unknown_option`, so
    ``setup.cfg``'s is not taken for it, but for the ``name``: a project needs
    one. Only the options *wanted*, when given. *sdist_of* as in
    :func:`_given_options`.
    Extras it may declare but that cannot be read are marked
    (:func:`~pitloom.extract.project._setuptools_options.unread_extras`).

    ``quiet`` suppresses this read's own ``WARNING:`` lines (default
    ``False``) -- for a caller re-reading the same file a second time; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``.

    Raises:
        FileNotFoundError: no ``setup.py``.
        ValueError: ``setup.py`` cannot be read (``file-unreadable``), is
            over its cap (``over-cap``) or cannot be
            parsed (``metadata-malformed``); a
            :class:`~pitloom.messages.CodedValueError`.
    """
    setup_py_path = project_dir / "setup.py"
    # A directory or a FIFO is none, as for setup.cfg.
    if not is_input_file(setup_py_path):
        raise input_not_found("setup.py", setup_py_path)
    try:
        raw = read_project_file(setup_py_path)
    except FileNotFoundError:  # gone since the check
        raise input_not_found("setup.py", setup_py_path) from None
    except OSError as exc:
        raise file_unreadable_error(exc, file=setup_py_path, use=METADATA_USE) from None
    try:
        # Bytes: the parser honours a BOM and a PEP 263 coding line.
        tree = parse_source(raw, "setup.py")
    # ValueError: a null byte before Python 3.12; RecursionError and
    # MemoryError: a too deeply nested expression.
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        reraise_internal(exc)
        limit = python_limit(exc)
        raise CodedValueError(
            METADATA_MALFORMED,
            line=PYTHON_LINE if limit is None else PYTHON_LIMIT_LINE,
            file=setup_py_path,
            failure=limit or exc,
        ) from exc
    keywords = _extract_setup_kwargs(tree, file=setup_py_path, quiet=quiet)
    if wanted is not None:
        keywords = SetupKeywords(
            {key: value for key, value in keywords.stated.items() if key in wanted},
            {key: line for key, line in keywords.given.items() if key in wanted},
        )
    read = _given_options(keywords, setup_py_path, quiet, sdist_of)
    for key in SETUP_OPTIONS:
        if key in keywords.stated:
            option = _option(key, keywords.stated[key], setup_py_path, quiet)
            if option is not None:
                read[key] = option
    extras = read.get("extras_require")
    if (extras is None or extras.unknown) and _hides_extras(tree):
        read.update(unread_extras())
    return read


def read_setup_py(
    project_dir: Path,
    *,
    quiet: bool = False,
) -> tuple[ProjectMetadata, PitloomConfig]:
    """Read project metadata from ``setup.py`` alone, by
    :func:`read_setup_py_options`.

    Raises:
        FileNotFoundError: no ``setup.py``.
        ValueError: ``setup.py`` cannot be parsed, or has no literal
            ``name`` (``project-name-missing``).
    """
    options = read_setup_py_options(project_dir, quiet=quiet)
    metadata = build_setuptools_metadata({}, options, quiet=quiet)
    if not metadata.name:
        raise CodedValueError(
            PROJECT_NAME_MISSING,
            line=SETUP_PY_NAME_LINE,
            file=project_dir / "setup.py",
        )
    return metadata, PitloomConfig()
