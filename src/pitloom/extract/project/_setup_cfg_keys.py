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

from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.metadata import CFG_PERCENT_LINE, METADATA_INVALID

__all__ = ["CfgOption", "cfg_section_options"]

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


class CfgOption(NamedTuple):
    """The *value* of an option and the *key* it is written under."""

    value: str
    key: str


def _spelled(cfg: configparser.RawConfigParser, section: str) -> dict[str, str]:
    """Each key of *section*, with ``_``, in order -> how it is written; of
    two spellings the last."""
    return {key.replace("-", "_"): key for key in cfg.options(section)}


def cfg_section_options(
    cfg: configparser.RawConfigParser,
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
    and no other key is taken for it."""
    if not cfg.has_section(section):
        return {}
    found: dict[str, CfgOption] = {}
    unread: set[str] = set()
    for name, key in _spelled(cfg, section).items():
        option = _ALIASES.get(name, name) if section == "metadata" else name
        if option not in _READ[section] or not (wanted is None or option in wanted):
            continue
        held = found.get(option)
        if option in unread or (held is not None and held.value):
            continue
        own = key == option or key in _INTERPOLATED
        if own and not raw and option not in _AS_WRITTEN:
            found[option] = CfgOption(cfg.get(section, key), key)
            continue
        value = cfg.get(section, key, raw=True)
        if "%" in value:
            found.pop(option, None)
            unread.add(option)
            _say_unread(path, section, key)
            continue
        found[option] = CfgOption(value, key)
    return found


def _say_unread(path: Path, section: str, key: str) -> None:
    emit(
        log,
        METADATA_INVALID,
        logging.WARNING,
        line=CFG_PERCENT_LINE,
        once=f"setup-cfg-percent:{once_path(path)}\x00{section}.{key}",
        file=path,
        field=f"[{section}] {key}",
    )
