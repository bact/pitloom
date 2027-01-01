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

A value that its references make longer than any metadata is held as one the
file does not state (:func:`say_overlong`).

See also: :mod:`pitloom.extract.project.setuptools_cfg`,
:mod:`pitloom.core.setup_cfg_length`.
"""

from __future__ import annotations

import configparser
import logging
import re
from pathlib import Path
from typing import Final

from pitloom.core.discovery_limit import first_in_run
from pitloom.core.setup_cfg_length import SetupCfgParser
from pitloom.logging_config import loggable, one_line
from pitloom.messages.files import Cap, warn_over_cap

log = logging.getLogger(__name__)

_DEFAULT: Final = configparser.DEFAULTSECT
#: What every interpolation error says, and the fix for a stray '%' only: a
#: missing key or a reference cycle is not mended by '%%'.
_FAILS_TOO = "setuptools fails on it too"
_PERCENT_FIX = "; write a literal '%' as '%%'"
#: What a URL, an address or a named secret holds, percent-encoded or not.
_ADDRESS_RE = re.compile(r"[@:=]|//|%(?:25){0,5}(?:40|3[Aa]|2[Ff])")
#: The text a ``configparser`` message quotes, at its end.
_QUOTED_RE = re.compile(r"(?:, found:|(?<= reference)) .*\Z", re.DOTALL)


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


def _may_quote(
    cfg: configparser.ConfigParser | None, exc: configparser.InterpolationError
) -> bool:
    """Whether a message may quote what *exc* says of a ``%`` in a value of
    *cfg*: not when it may be a password's (``found: '%2Fword@host'``), which
    nothing in the quoted text shows. The value may be one that the failing
    one refers to, so no value of the section with a ``%`` may hold a URL, an
    address or ``name: secret``."""
    if cfg is None or not cfg.has_section(exc.section):
        return False
    values = [value or "" for _, value in cfg.items(exc.section, raw=True)]
    return not any("%" in value and _ADDRESS_RE.search(value) for value in values)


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
        section = _DEFAULT
    fix = ""
    quote = _may_quote(cfg, exc)
    if isinstance(exc, configparser.InterpolationMissingOptionError):
        reference = f"%({exc.reference})s" if quote else "a %(...)s reference"
        reason = f"{reference} names no key of [{exc.section}] or [DEFAULT]"
    elif isinstance(exc, configparser.InterpolationDepthError):
        reason = (
            f"%(...)s references nest deeper than "
            f"{configparser.MAX_INTERPOLATION_DEPTH} levels"
        )
    else:
        reason = exc.message if quote else _QUOTED_RE.sub("", exc.message)
        fix = _PERCENT_FIX
    where = loggable(f"[{section}] {exc.option}")
    return f"{where}: {one_line(reason)}; {_FAILS_TOO}{fix}"


def say_overlong(cfg: SetupCfgParser, where: str) -> None:
    """Say in one ``over-cap`` ``WARNING:`` per run, file and cap which values read
    from *cfg*, the ``setup.cfg`` *where*, were over it, each in the section it
    was read for: the same key of ``[DEFAULT]`` may be read for another."""
    over: dict[Cap, list[str]] = {}
    for (section, key), cap in cfg.overlong.items():
        # An extra is kept as written.
        own = section_declares_key(cfg, section, cfg.optionxform(key))
        place = f"[{section}] {key}" + ("" if own else f" (of [{_DEFAULT}])")
        over.setdefault(cap, []).append(place)
    for cap, places in over.items():
        more = f" and {len(places) - 1} more" if len(places) > 1 else ""
        outcome = f"{loggable(places[0])}{more} held as not stated"
        if first_in_run(cap, where, outcome):
            warn_over_cap(log, cap, where, outcome)
