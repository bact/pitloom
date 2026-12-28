# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a ``setup.cfg`` key lives, and what a bad ``%`` in its value is.

setuptools (``Distribution.parse_config_files``, 84.0.0) and pbr read
``setup.cfg`` with :class:`configparser.ConfigParser`, whose
``BasicInterpolation`` makes ``%`` syntax: ``50% faster`` fails their own
build, so Pitloom reads it the same way and fails too, naming the section,
the key and the ``%%`` escape. ``$`` is not special.

See also: :mod:`pitloom.extract.project.setuptools_cfg`.
"""

from __future__ import annotations

import configparser
from pathlib import Path

from pitloom.log_masking import masked_text
from pitloom.logging_config import loggable, one_line

#: What every interpolation error says, and the fix for a stray '%' only: a
#: missing key or a reference cycle is not mended by '%%'.
_FAILS_TOO = "setuptools fails on it too"
_PERCENT_FIX = "; write a literal '%' as '%%'"


def section_declares_key(
    cfg: configparser.ConfigParser, section: str, key: str
) -> bool:
    """Return whether *section* itself declares *key*, ignoring any value
    only inherited from ``[DEFAULT]``.

    ``cfg.items(section)`` merges in ``[DEFAULT]``, so a shared value would
    make every section look as if it declared the key. ``cfg._sections``
    holds each section's own keys; the public API has no such accessor.
    """
    # pylint: disable-next=protected-access
    sections: dict[str, dict[str, str]] = cfg._sections  # type: ignore[attr-defined]
    return key in sections.get(section, {})


def read_uninterpolated(path: Path) -> configparser.ConfigParser | None:
    """*path* read as a ``setup.cfg`` without interpolation, to say where a
    value is written; ``None`` when it is not a readable config file."""
    cfg = configparser.ConfigParser(interpolation=None)
    try:
        cfg.read(path, encoding="utf-8")
    except (UnicodeDecodeError, configparser.Error):  # a missing file reads empty
        return None
    return cfg


def _syntax_reason(
    cfg: configparser.ConfigParser | None, exc: configparser.InterpolationError
) -> str:
    """The message of *exc*, a stray ``%``, without the rest of the value it
    quotes (``found: '%2Fword@host'``) when the value of *cfg* holds a
    credential, or cannot be asked: from the ``%`` on, nothing shows that the
    text is a password's."""
    value = None
    if cfg is not None:
        value = cfg.get(exc.section, exc.option, raw=True, fallback=None)
    if value is not None and masked_text(value) == value:
        return exc.message
    return exc.message.partition(", found: ")[0]


def interpolation_problem(
    cfg: configparser.ConfigParser | None, exc: configparser.InterpolationError
) -> str:
    """One line for *exc*, raised reading a value of *cfg*: ``[section]
    key: <what is wrong>; <the fix>``. A value inherited from ``[DEFAULT]``
    names ``[DEFAULT]``, where it is written. Without *cfg* (an error raised
    inside setuptools, which holds its own parser, and no file to ask) the
    section is the one the error names."""
    section = exc.section
    # *exc* may come from a case-keeping copy of *cfg* (extras' markers).
    if cfg is not None and not section_declares_key(
        cfg, section, cfg.optionxform(exc.option)
    ):
        section = configparser.DEFAULTSECT
    fix = ""
    if isinstance(exc, configparser.InterpolationMissingOptionError):
        reason = f"%({exc.reference})s names no key of [{exc.section}] or [DEFAULT]"
    elif isinstance(exc, configparser.InterpolationDepthError):
        reason = (
            f"%(...)s references nest deeper than "
            f"{configparser.MAX_INTERPOLATION_DEPTH} levels"
        )
    else:
        reason = _syntax_reason(cfg, exc)
        fix = _PERCENT_FIX
    where = loggable(f"[{section}] {exc.option}")
    return f"{where}: {one_line(reason)}; {_FAILS_TOO}{fix}"
