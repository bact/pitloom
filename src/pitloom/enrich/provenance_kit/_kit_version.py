# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The version of the Model Provenance Kit installed behind a
``provenancekit`` executable, read without running any program: the kit has
no ``--version`` flag, and running its interpreter would run its site
hooks (``.pth`` files).

The executable is a console script of an installation prefix (a virtual
environment, a ``pipx`` environment, ``pip install --user``): ``bin/`` or
``Scripts/`` below the prefix, or a script whose first line names the
interpreter of one (``#!/venv/bin/python``, or pip's ``/bin/sh``
trampoline for a long path). The ``cisco-ai-provenance-kit`` distribution's
``METADATA`` is looked for in that prefix's ``site-packages`` (or
``dist-packages``); its ``Version:`` is the version when every match states
the same one. None found, several that disagree, or one not in the form
:data:`_VERSION_RE` takes (``v1.2.0``, over 64 characters): ``None``, never
a guess.

:func:`warn_if_unsupported` compares it with
:data:`SUPPORTED_KIT_VERSIONS`, the versions Pitloom supports (those it
was tested with): one outside them, one that cannot be told, or one in
that form that is no PEP 440 version (kept as stated: a claim's ``Tool``
says what the kit's metadata says), is one ``WARNING:``
(``provenance-kit-unsupported``); the scan runs either way.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller) and
:mod:`pitloom.enrich.provenance_kit._kit_reference` (the kit's reference
set, found below the same prefixes).
"""

from __future__ import annotations

import glob
import logging
import os
import re
from typing import Final

from pitloom.core.kit_report import KIT_TOOL
from pitloom.core.path_confine import open_regular_file
from pitloom.core.pep440 import (
    parse_specifier_set,
    parse_version,
    specifier_contains,
)
from pitloom.messages.provenance_kit import warn_kit_unsupported

__all__ = [
    "KIT_DISTRIBUTION",
    "SUPPORTED_KIT_VERSIONS",
    "installed_paths",
    "kit_version",
    "warn_if_unsupported",
]

log = logging.getLogger(__name__)

#: The kit's PyPI distribution.
KIT_DISTRIBUTION: Final = KIT_TOOL

#: The kit versions Pitloom supports: those it was tested with. Only 1.2.0
#: was measured (its reports are the captures in
#: ``tests/fixtures/provenance-kit/``); the range takes its patch releases
#: and the 1.2 pre-releases, not 1.3.
SUPPORTED_KIT_VERSIONS: Final = parse_specifier_set("==1.2.*")

#: The most bytes read of a script's start, and of a ``METADATA`` file.
_HEAD_BYTES: Final = 4096
_METADATA_BYTES: Final = 64 * 1024

#: Where a prefix keeps its packages, below the prefix.
_SITE_DIRS: Final = (
    ("lib", "python*", "site-packages"),
    ("lib64", "python*", "site-packages"),
    ("lib", "python*", "dist-packages"),
    ("Lib", "site-packages"),
    ("lib", "site-packages"),
)
#: A distribution's metadata directory, by its normalised name.
_DIST_DIRS: Final = ("cisco_ai_provenance_kit-*.dist-info",)

#: A version as a ``METADATA`` file may state it (PEP 440 and some slack),
#: short: anything else is not taken.
_VERSION_RE: Final = re.compile(r"[0-9][0-9A-Za-z.+!_-]{0,63}")
#: A quoted interpreter path on the second line of pip's ``/bin/sh``
#: trampoline (``'''exec' "/long/path/python" "$0" "$@"``).
_TRAMPOLINE_RE: Final = re.compile(r"""exec'?\s+"([^"]+)\"""")


def _normalised(name: str) -> str:
    """*name* as PEP 503 compares a distribution's name."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _interpreter(executable: str) -> str | None:
    """The interpreter the script *executable* names on its first lines, or
    ``None`` (a binary launcher, ``/usr/bin/env``, no script)."""
    try:
        with open_regular_file(executable) as handle:
            head = handle.read(_HEAD_BYTES)
    except OSError:
        return None
    lines = head.decode("utf-8", "replace").splitlines()
    if not lines or not lines[0].startswith("#!"):
        return None
    first = lines[0][2:].strip()
    if first.split(" ", 1)[0].endswith("/sh") and len(lines) > 1:
        found = _TRAMPOLINE_RE.search(lines[1])
        return found.group(1) if found else None
    program = first.split(" ", 1)[0]
    if not program or os.path.basename(program) == "env":
        return None
    return program


def _prefixes(executable: str) -> list[str]:
    """The installation prefixes *executable* may belong to, each once."""
    found: list[str] = []
    paths = [executable, os.path.realpath(executable)]
    interpreter = _interpreter(executable)
    if interpreter is not None:
        paths.append(interpreter)
    for path in paths:
        prefix = os.path.dirname(os.path.dirname(os.path.abspath(path)))
        if prefix and prefix not in found:
            found.append(prefix)
    return found


def _stated(metadata: str) -> tuple[str | None, str | None]:
    """The ``Name:`` and ``Version:`` of the ``METADATA`` file *metadata*
    (its header, up to the first blank line)."""
    name = version = None
    try:
        with open_regular_file(metadata) as handle:
            text = handle.read(_METADATA_BYTES).decode("utf-8", "replace")
    except OSError:
        return None, None
    for line in text.splitlines():
        if not line.strip():
            break
        key, _, value = line.partition(":")
        if key == "Name" and name is None:
            name = value.strip()
        elif key == "Version" and version is None:
            version = value.strip()
    return name, version


def installed_paths(executable: str, *tail: str) -> list[str]:
    """Each path *tail* (its parts; the first may be a glob pattern, the
    others are names) that is there below a ``site-packages`` of a prefix
    *executable* may belong to, in a fixed order, each file or directory
    once: one reached by two spellings (``lib64`` a link to ``lib``;
    ``Lib`` and ``lib`` where names have no letter case) is the first.
    Reads directory listings only; never raises."""
    found: dict[str, str] = {}
    for prefix in _prefixes(executable):
        for site in _SITE_DIRS:
            pattern = os.path.join(
                glob.escape(prefix), *site, tail[0], *map(glob.escape, tail[1:])
            )
            for path in sorted(glob.glob(pattern)):
                found.setdefault(os.path.normcase(os.path.realpath(path)), path)
    return list(found.values())


def _stated_versions(executable: str) -> list[str | None]:
    """The version each :data:`KIT_DISTRIBUTION` ``METADATA`` file behind
    *executable* states: ``None`` for one that states no version string."""
    found: list[str | None] = []
    for dist in _DIST_DIRS:
        for metadata in installed_paths(executable, dist, "METADATA"):
            name, version = _stated(metadata)
            if name is None or _normalised(name) != KIT_DISTRIBUTION:
                continue
            valid = version is not None and _VERSION_RE.fullmatch(version)
            found.append(version if valid else None)
    return found


def kit_version(executable: str) -> str | None:
    """The version of :data:`KIT_DISTRIBUTION` installed behind
    *executable*, or ``None`` when it cannot be told (see the module
    docstring). Reads files only; never raises."""
    stated = _stated_versions(executable)
    versions = set(stated)
    if None in versions or len(versions) != 1:
        return None  # none, one that is no version, or several: not a guess
    return versions.pop()


def warn_if_unsupported(version: str | None) -> bool:
    """One ``WARNING:`` when *version* (:func:`kit_version`'s answer) is not
    in :data:`SUPPORTED_KIT_VERSIONS` (a pre-release of a version in it is
    in it), is ``None`` (support unconfirmed), or cannot be compared: no PEP 440
    version, or one :func:`~pitloom.core.pep440.specifier_contains` cannot
    judge (support unconfirmed; the line names it as stated, as a claim's
    ``Tool`` keeps it); nothing for a supported one. Whether it warned."""
    supported = str(SUPPORTED_KIT_VERSIONS)
    if version is None:
        warn_kit_unsupported(log, None, supported)
        return True
    inside = None
    if parse_version(version) is not None:
        inside = specifier_contains(SUPPORTED_KIT_VERSIONS, version)
    if inside is None:  # no PEP 440 version, or one too long to compare
        warn_kit_unsupported(log, version, supported, comparable=False)
    elif not inside:
        warn_kit_unsupported(log, version, supported)
    return not inside
