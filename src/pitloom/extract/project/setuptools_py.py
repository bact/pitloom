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
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any, Final, NamedTuple

from pitloom.core.config import PitloomConfig
from pitloom.core.field_origin import FieldOrigin
from pitloom.core.internal_error import reraise_internal
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project._field_agreement import shown_value
from pitloom.extract.project._requirements_files import requirement_lines
from pitloom.extract.project._setuptools_build import build_setuptools_metadata
from pitloom.extract.project._setuptools_options import (
    SetupOption,
    SetupOptions,
    placeholder_option,
    stated_option,
    unknown_option,
    unread_extras,
)
from pitloom.extract.project._static_module import number_text
from pitloom.extract.project.setup_calls import setup_calls
from pitloom.extract.python_parse import parse_source, python_limit
from pitloom.messages import CodedValueError, Line, emit
from pitloom.messages.files import file_unreadable_error
from pitloom.messages.metadata import (
    KEYWORD_BLANK_LINE,
    KEYWORD_COMPUTED_LINE,
    KEYWORD_DIFFERS_LINE,
    KEYWORD_DIFFERS_UNKNOWN_LINE,
    KEYWORD_NOT_LITERAL_LINE,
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


#: Sentinel for "not a resolvable literal" (a variable, function call,
#: f-string, ...), distinct from a genuine literal ``None`` constant
#: (``Constant(value=None)``) -- conflating the two would make a real
#: ``[None]`` list element indistinguishable from an unresolvable one.
_UNRESOLVABLE = object()


def _ast_literal(node: ast.expr) -> Any:
    """Extract a Python literal value from an AST expression.

    Returns :data:`_UNRESOLVABLE` for non-literal expressions (variables,
    function calls, f-strings, etc.) rather than raising -- never ``None``
    for that case, so a genuine literal ``None`` stays distinguishable.
    """
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        # All-or-nothing, as the dict branch below: silently dropping
        # just the unresolvable elements would misrepresent a list like
        # `install_requires=[SOME_CONSTANT]` as the literal empty list
        # `[]` -- a "no dependencies" claim indistinguishable from a
        # genuinely empty `install_requires=[]`, which downstream
        # presence-based provenance treats as authoritative.
        # `_UNRESOLVABLE` here correctly propagates "not a resolvable
        # literal" instead, without colliding with a real `None` element.
        values = [_ast_literal(elt) for elt in node.elts]
        return _UNRESOLVABLE if any(v is _UNRESOLVABLE for v in values) else values
    if isinstance(node, ast.Dict):
        # All-or-nothing too: a dict missing its unresolvable entries would
        # override setup.cfg's with less than setup.py states.
        result: dict[str, Any] = {}
        for key, value in zip(node.keys, node.values, strict=False):
            if key is None:  # **unpacking
                return _UNRESOLVABLE
            k = _ast_literal(key)
            v = _ast_literal(value)
            if not isinstance(k, str) or v is _UNRESOLVABLE:
                return _UNRESOLVABLE
            result[k] = v
        return result
    return _UNRESOLVABLE


def setup_literal(node: ast.expr, default: Any) -> Any:
    """The literal *node*, a ``setup()`` keyword's value, holds, a tuple as a
    list; *default* when it is none (:func:`_ast_literal`)."""
    value = _ast_literal(node)
    return default if value is _UNRESOLVABLE else value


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
    """The keywords of a ``setup.py``'s ``setup()`` call: those *stated* as a
    literal, with their values, and those of :data:`_OPTIONS` *given* in
    another way, whose value only running the file tells."""

    stated: dict[str, Any]
    given: tuple[str, ...]


def _keyword_values(calls: list[ast.Call]) -> dict[str, list[Any]]:
    """Each keyword *calls* give, in order -> its value in each call:
    :data:`_UNRESOLVABLE` for no literal, ``None``, setuptools' own "not
    set", in a call without it."""
    found: dict[str, list[Any]] = {}
    for index, call in enumerate(calls):
        for keyword in call.keywords:
            if keyword.arg is not None:
                values = found.setdefault(keyword.arg, [None] * len(calls))
                values[index] = _ast_literal(keyword.value)
    return found


def _extract_setup_kwargs(
    tree: ast.Module,
    *,
    file: Path,
    quiet: bool = False,
    wanted: Collection[str] | None = None,
) -> SetupKeywords:
    """The keywords of the ``setup()`` call of *file* (parsed to *tree*), of
    several calls that may run
    (:func:`~pitloom.extract.project.setup_calls.setup_calls`) those they all
    give alike.

    A keyword of :data:`_OPTIONS` that is no literal, or differs between the
    calls, has no value to report, with a ``WARNING:`` that names it, and so
    has each ``**`` unpacking (it may hold one) -- none when *quiet*
    (default ``False``), for a caller re-reading the same file a second
    time, and none for a keyword not in *wanted* (``None``: all of them).
    """
    calls = setup_calls(tree)
    for unpacked in (kw for call in calls for kw in call.keywords if kw.arg is None):
        # Named only when a plain name: unparsing an expression recurses.
        held = unpacked.value.id if isinstance(unpacked.value, ast.Name) else "..."
        _warn_undeclared(file, KEYWORD_UNPACKED_LINE, quiet, name=f"**{held}")
    stated: dict[str, Any] = {}
    given: list[str] = []
    for name, values in _keyword_values(calls).items():
        first = values[0]
        if any(value is _UNRESOLVABLE for value in values):
            lines = KEYWORD_NOT_LITERAL_LINE, KEYWORD_COMPUTED_LINE
        elif any(type(v) is not type(first) or v != first for v in values):
            lines = KEYWORD_DIFFERS_LINE, KEYWORD_DIFFERS_UNKNOWN_LINE
        else:
            stated[name] = first
            continue
        if name in _OPTIONS:
            given.append(name)
            silent = quiet or (wanted is not None and name not in wanted)
            line = lines[0] if name in _ELSE_SETUP_CFG else lines[1]
            _warn_undeclared(file, line, silent, name=name)
    return SetupKeywords(stated, tuple(given))


#: A value of a type setuptools would not take for the option.
_UNREADABLE = object()


def _parse_str(raw: Any) -> Any:
    return raw.strip() if isinstance(raw, str) else _UNREADABLE


def _parse_version(raw: Any) -> Any:
    """setuptools takes a number for the version (``str(1.0)``); not one
    with no version text (``1e999``) or too long to convert."""
    if isinstance(raw, (int, float)):
        text = number_text(raw)
        return _UNREADABLE if text is None else text
    return _parse_str(raw)


def _parse_license(raw: Any) -> Any:
    """As written: the licence element builder normalises a text's ends."""
    return raw if isinstance(raw, str) else _UNREADABLE


def _parse_strings(raw: Any) -> Any:
    if not isinstance(raw, (list, tuple)) or not all(isinstance(x, str) for x in raw):
        return _UNREADABLE
    return [x.strip() for x in raw if x.strip()]


def _parse_requirements(raw: Any) -> Any:
    """A string or a list of strings, read as setuptools reads them
    (:func:`~pitloom.extract.project._requirements_files.requirement_lines`)."""
    if isinstance(raw, str):
        return requirement_lines(raw)
    strings = _parse_strings(raw)
    return strings if strings is _UNREADABLE else requirement_lines("\n".join(raw))


def _parse_extras(raw: Any) -> Any:
    """``extras_require``: extra name -> a string or a list of strings, each
    read as :func:`_parse_requirements` does."""
    if not isinstance(raw, dict) or not all(isinstance(k, str) for k in raw):
        return _UNREADABLE
    parsed = {key: _parse_requirements(value) for key, value in raw.items()}
    return _UNREADABLE if _UNREADABLE in parsed.values() else parsed


def _parse_setup_keywords(raw: Any) -> Any:
    """``setup(keywords=...)`` as a list: a string is split on commas and
    whitespace."""
    if isinstance(raw, str):
        return [k.strip() for k in raw.replace(",", " ").split() if k.strip()]
    return _parse_strings(raw)


def _parse_project_urls(raw: Any) -> Any:
    if not isinstance(raw, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in raw.items()
    ):
        return _UNREADABLE
    return dict(raw)


#: setuptools option -> (its provenance's keyword, parser).
_OPTIONS: dict[str, tuple[str, Callable[[Any], Any]]] = {
    "name": ("name", _parse_str),
    "version": ("version", _parse_version),
    "description": ("description", _parse_str),
    "long_description": ("long_description", _parse_str),
    "license_expression": ("license_expression", _parse_license),
    "license": ("license", _parse_license),
    "classifiers": ("classifiers", _parse_strings),
    "keywords": ("keywords", _parse_setup_keywords),
    "author": ("author", _parse_str),
    "author_email": ("author", _parse_str),
    "url": ("url", _parse_str),
    "project_urls": ("url", _parse_project_urls),
    "install_requires": ("install_requires", _parse_requirements),
    "python_requires": ("python_requires", _parse_str),
    "extras_require": ("extras_require", _parse_extras),
}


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
    label, parse = _OPTIONS[key]
    value = parse(raw)
    if value is _UNREADABLE:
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
        or (kw.arg == "extras_require" and _ast_literal(kw.value) is not None)
        for call in calls
        for kw in call.keywords
    )


def read_setup_py_options(
    project_dir: Path,
    *,
    quiet: bool = False,
    wanted: Collection[str] | None = None,
) -> SetupOptions:
    """The setuptools options ``setup.py``'s ``setup()`` call states as
    literals (see :func:`_extract_setup_kwargs`), ``name`` not required; one
    given in another way is
    :func:`~pitloom.extract.project._setuptools_options.unknown_option`, so
    ``setup.cfg``'s is not taken for it, but for the ``name``: a project needs
    one. Only the options *wanted*, when given.
    Extras it may declare but that cannot be read are marked
    (:func:`~pitloom.extract.project._setuptools_options.unread_extras`).

    ``quiet`` suppresses this read's own ``WARNING:`` lines (default
    ``False``) -- for a caller re-reading the same file a second time; see
    :func:`pitloom.extract.project.read_project`'s own ``quiet``.

    Raises:
        FileNotFoundError: no ``setup.py``.
        ValueError: ``setup.py`` cannot be read (``file-unreadable``) or
            parsed (``metadata-malformed``); a
            :class:`~pitloom.messages.CodedValueError`.
    """
    setup_py_path = project_dir / "setup.py"
    # A directory or a FIFO is none, as for setup.cfg.
    if not is_input_file(setup_py_path):
        raise input_not_found("setup.py", setup_py_path)
    try:
        # Bytes: the parser honours a BOM and a PEP 263 coding line.
        tree = parse_source(setup_py_path.read_bytes(), "setup.py")
    except FileNotFoundError:  # gone since the check
        raise input_not_found("setup.py", setup_py_path) from None
    except OSError as exc:
        raise file_unreadable_error(exc, file=setup_py_path, use=METADATA_USE) from None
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
    keywords = _extract_setup_kwargs(
        tree, file=setup_py_path, quiet=quiet, wanted=wanted
    )
    options = {
        key: _option(key, keywords.stated[key], setup_py_path, quiet)
        for key in _OPTIONS
        if key in keywords.stated and (wanted is None or key in wanted)
    }
    read = {key: option for key, option in options.items() if option is not None}
    if "extras_require" not in read and _hides_extras(tree):
        read.update(unread_extras())
    for key in keywords.given:
        if key not in _ELSE_SETUP_CFG and (wanted is None or key in wanted):
            read[key] = unknown_option()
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
