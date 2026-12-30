# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``setup()`` keywords Pitloom reads, and the value of each.

See also: :mod:`pitloom.extract.project.setuptools_py` (the caller).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from pitloom.core.pep440 import parse_version
from pitloom.extract.project._requirements_files import requirement_lines
from pitloom.extract.project._static_module import number_text

__all__ = ["SETUP_OPTIONS", "UNREADABLE", "same_value"]

#: A value of a type setuptools would not take for the option.
UNREADABLE: Final = object()


def _parse_str(raw: Any) -> Any:
    return raw.strip() if isinstance(raw, str) else UNREADABLE


def _parse_version(raw: Any) -> Any:
    """setuptools takes a number for the version (``str(1.0)``); not one
    with no version text (``1e999``) or too long to convert."""
    if isinstance(raw, (int, float)):
        text = number_text(raw)
        return UNREADABLE if text is None else text
    return _parse_str(raw)


def _parse_license(raw: Any) -> Any:
    """As written: the licence element builder normalises a text's ends."""
    return raw if isinstance(raw, str) else UNREADABLE


def _parse_strings(raw: Any) -> Any:
    if not isinstance(raw, (list, tuple)) or not all(isinstance(x, str) for x in raw):
        return UNREADABLE
    return [x.strip() for x in raw if x.strip()]


def _parse_requirements(raw: Any) -> Any:
    """A string or a list of strings, read as setuptools reads them
    (:func:`~pitloom.extract.project._requirements_files.requirement_lines`)."""
    if isinstance(raw, str):
        return requirement_lines(raw)
    strings = _parse_strings(raw)
    return strings if strings is UNREADABLE else requirement_lines("\n".join(raw))


def _parse_extras(raw: Any) -> Any:
    """``extras_require``: extra name -> a string or a list of strings, each
    read as :func:`_parse_requirements` does."""
    if not isinstance(raw, dict) or not all(isinstance(k, str) for k in raw):
        return UNREADABLE
    parsed = {key: _parse_requirements(value) for key, value in raw.items()}
    return UNREADABLE if UNREADABLE in parsed.values() else parsed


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
        return UNREADABLE
    return dict(raw)


#: setuptools option -> (its provenance's keyword, parser).
SETUP_OPTIONS: Final[dict[str, tuple[str, Callable[[Any], Any]]]] = {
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


def same_value(key: str, one: Any, other: Any) -> bool:
    """Whether *one* and *other*, literals two ``setup()`` calls give the
    keyword *key*, are one value however written: ``"a b"`` and ``["a", "b"]``
    as ``keywords``, ``1.0`` and ``"1.0.0"`` as ``version``. ``None``,
    setuptools' own "not set", is as an empty one."""
    _, parse = SETUP_OPTIONS[key]
    values = [None if raw is None else parse(raw) for raw in (one, other)]
    if UNREADABLE in values:
        return type(one) is type(other) and bool(one == other)
    first, second = values
    if (first or None) == (second or None):
        return True
    version = parse_version(first) if key == "version" else None
    return version is not None and version == parse_version(second)
