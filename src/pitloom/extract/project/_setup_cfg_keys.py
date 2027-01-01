# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The options a ``setup.cfg`` section states, under setuptools' names for
them, whichever spelling the file has (``home-page`` for ``url``).

setuptools reads ``-`` in a key as ``_`` (of two spellings of one key, the
last written has the value) and then takes the older names it knows
(``home_page``, ``summary``, ``classifier``): of two names of one option, the
first with a value.

See also: :mod:`pitloom.extract.project.setuptools_cfg` (the caller).
"""

from __future__ import annotations

import configparser
import logging
from collections.abc import Collection
from pathlib import Path
from typing import Final, NamedTuple

from pitloom.core.setup_cfg_length import SetupCfgParser, value_in_cap
from pitloom.logging_config import once_path
from pitloom.messages import Line, emit
from pitloom.messages.metadata import CFG_FILE_LINE, CFG_PERCENT_LINE, METADATA_INVALID

__all__ = ["CfgOption", "cfg_section_options", "interpolated_keys"]

log = logging.getLogger(__name__)

#: Older name -> setuptools' own, of ``[metadata]``
#: (``ConfigMetadataHandler.aliases``).
_ALIASES: Final = {
    "home_page": "url",
    "summary": "description",
    "classifier": "classifiers",
}

#: Section -> the options read of it.
_READ: Final = {
    "metadata": frozenset(
        {
            "name",
            "version",
            "description",
            "long_description",
            "license_expression",
            "license",
            "classifiers",
            "keywords",
            "author",
            "author_email",
            "url",
            "project_urls",
        }
    ),
    "options": frozenset({"install_requires", "python_requires"}),
}

#: The keys, but for setuptools' own names, whose ``%`` is interpolated.
_INTERPOLATED: Final = frozenset({"summary"})
#: The options read as written: one holding a ``%`` is not read.
_AS_WRITTEN: Final = frozenset({"license_expression"})
#: The options setuptools takes no ``file:`` for: it stops the build.
_NO_FILE: Final = frozenset({"license", "license_expression"})


class CfgOption(NamedTuple):
    """The *value* of an option and the *key* it is written under."""

    value: str
    key: str


def _spelled(cfg: configparser.RawConfigParser, section: str) -> dict[str, str]:
    """Each key of *section*, with ``_``, in order -> how it is written; of
    two spellings the last."""
    return {key.replace("-", "_"): key for key in cfg.options(section)}


def _as_written(option: str, key: str, raw: bool) -> bool:
    """Whether the *option* that *key* states is read as written."""
    own = key == option or key in _INTERPOLATED
    return raw or not own or option in _AS_WRITTEN


def _options_read(
    cfg: configparser.RawConfigParser, section: str, wanted: Collection[str] | None
) -> list[tuple[str, str]]:
    """``(option, key)`` for each key of *section* that states an option that
    is read, and *wanted* (``None``: any)."""
    if not cfg.has_section(section):
        return []
    aliases = _ALIASES if section == "metadata" else {}
    options = ((aliases.get(n, n), k) for n, k in _spelled(cfg, section).items())
    return [
        (option, key)
        for option, key in options
        if option in _READ[section] and (wanted is None or option in wanted)
    ]


def interpolated_keys(
    cfg: configparser.RawConfigParser, section: str, wanted: Collection[str] | None
) -> frozenset[str]:
    """The keys of ``[metadata]`` or ``[options]``, *section*, whose value,
    its references followed, :func:`cfg_section_options` may read."""
    return frozenset(
        key
        for option, key in _options_read(cfg, section, wanted)
        if not _as_written(option, key, False)
    )


def _refused(option: str, value: str | None, as_written: bool) -> Line | None:
    """The line that says why *value* of *option* is not read, if it is not:
    one read *as_written* that holds a ``%``, or a licence in a file; not of
    ``None``, a value over a cap, which has a line of its own."""
    if value is None:
        return None
    if option in _NO_FILE and value.strip().startswith("file:"):
        return CFG_FILE_LINE
    return CFG_PERCENT_LINE if as_written and "%" in value else None


def cfg_section_options(
    cfg: SetupCfgParser,
    section: str,
    path: Path,
    *,
    raw: bool = False,
    wanted: Collection[str] | None = None,
) -> dict[str, CfgOption]:
    """The options ``[metadata]`` or ``[options]``, *section*, of *cfg* (the
    file *path*) states, those *wanted* (``None``: all that are read).

    A key in an older spelling, and with *raw* every key, is read as written:
    one with a ``%`` is not read, with one ``WARNING:`` per file and process,
    and no other key is taken for it. So is a licence that is a ``file:``. One
    whose value is over a cap is not read either, which *cfg* keeps
    (:func:`~pitloom.core.setup_cfg_length.value_in_cap`)."""
    found: dict[str, CfgOption] = {}
    unread: set[str] = set()
    for option, key in _options_read(cfg, section, wanted):
        held = found.get(option)
        if option in unread or (held is not None and held.value):
            continue
        as_written = _as_written(option, key, raw)
        value = (
            cfg.get(section, key, raw=True)
            if as_written
            else value_in_cap(cfg, section, key)
        )
        line = _refused(option, value, as_written)
        if value is not None and line is None:
            found[option] = CfgOption(value, key)
            continue
        found.pop(option, None)
        unread.add(option)
        _say_unread(path, section, key, line)
    return found


def _say_unread(path: Path, section: str, key: str, line: Line | None) -> None:
    if line is None:
        return
    emit(
        log,
        METADATA_INVALID,
        logging.WARNING,
        line=line,
        once=f"setup-cfg-unread:{once_path(path)}\x00{section}.{key}",
        file=path,
        field=f"[{section}] {key}",
    )
