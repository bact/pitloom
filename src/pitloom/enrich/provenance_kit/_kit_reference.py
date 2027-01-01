# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What identifies the Model Provenance Kit's reference set, the models a
scan compares with: read from the files of the kit's database, never by
running it (its reports name no reference set).

The database is the directory ``PROVENANCEKIT_DB_ROOT`` names
(:func:`db_root`: as an absolute path, the one the kit is passed, since it
runs in another working directory; a blank value names none), else
``provenancekit/data/database`` of the kit's installation. It holds a
catalogue (``catalog/``), which ships inside the kit's package, and the
weight fingerprints (``features/deep-signals/``), which ship apart: the
user installs them with a download of their own, which also replaces the
catalogue's families and leaves a marker file,
``.deep-signals-installed``, stating the archive it installed
(``installed_from=<URL>``) and that archive's SHA-256 (``sha256=<hex>``).

:func:`reference_set` gives the identity a claim writes as ``Reference``:

- with a marker: the archive's name (the last part of its URL, without
  ``.zip``) and its digest, ``deep-signals-v2 sha256:<hex>``: both as the
  marker declares them, neither checked against the files;
- with no marker and ``PROVENANCEKIT_DB_ROOT`` set: ``catalog`` and the
  SHA-256 of the catalogue's ``manifest.json``, measured here;
- with no marker and the kit's own database: ``None``. The catalogue is
  then the one the kit's version shipped, and the tool's version
  identifies it.

:func:`holds_fingerprints` tells whether the database holds any weight
fingerprint: a scan with none compares no weights. It looks for the files
(``.parquet``, anywhere in the database), not for the marker.

Both look at the database Pitloom's environment and the kit's installation
name: a wrapper script that has the kit use another one is not seen through.

A marker or a manifest that cannot be read, is no regular file (a FIFO
is never waited on), or is not of that form, gives ``None``: no identity is
better than a guessed one.

See also: :mod:`pitloom.enrich.provenance_kit._kit_version` (where the
kit's installation is found).
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Mapping
from typing import Final

from pitloom.core.path_confine import open_regular_file
from pitloom.enrich.provenance_kit._kit_version import installed_paths

__all__ = ["DB_ROOT_VARIABLE", "db_root", "holds_fingerprints", "reference_set"]

#: The variable that names another database than the kit's own.
DB_ROOT_VARIABLE: Final = "PROVENANCEKIT_DB_ROOT"

#: The kit's own database, below a ``site-packages``.
_OWN_DATABASE: Final = ("provenancekit", "data", "database")
#: The marker of the installed weight fingerprints, below the database.
_MARKER: Final = ("features", "deep-signals", ".deep-signals-installed")
#: The catalogue's manifest, below the database.
_MANIFEST: Final = ("catalog", "manifest.json")

#: The most bytes read of a marker, and of a manifest.
_MARKER_BYTES: Final = 4096
_MANIFEST_BYTES: Final = 16 * 1024 * 1024
_CHUNK: Final = 64 * 1024
#: The most names looked at of a database; a whole one holds some 400.
_MAX_NAMES: Final = 20_000
#: The suffix of a weight fingerprint's file.
_FINGERPRINT_SUFFIX: Final = ".parquet"

#: An archive's name, and a SHA-256, as a marker may state them.
_NAME_RE: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_SHA256_RE: Final = re.compile(r"[0-9a-f]{64}")
_ARCHIVE_SUFFIX: Final = ".zip"


def db_root(source: Mapping[str, str]) -> str | None:
    """The database :data:`DB_ROOT_VARIABLE` names in *source*, as an
    absolute path (a relative one is of this process's working directory:
    the kit runs in another); ``None`` when unset or blank."""
    named = source.get(DB_ROOT_VARIABLE)
    if named is None or not named.strip():
        return None
    return os.path.abspath(named)


def _database(executable: str, source: Mapping[str, str]) -> tuple[str | None, bool]:
    """The kit's database directory and whether :data:`DB_ROOT_VARIABLE`
    names it; no directory when the installation holds none, or several."""
    named = db_root(source)
    if named is not None:
        return named, True
    found = installed_paths(executable, *_OWN_DATABASE)
    return (found[0] if len(found) == 1 else None), False


def _marker_identity(database: str) -> str | None:
    """The identity the marker below *database* declares, or ``None``."""
    try:
        with open_regular_file(os.path.join(database, *_MARKER)) as handle:
            text = handle.read(_MARKER_BYTES).decode("utf-8", "replace")
    except OSError:
        return None
    stated: dict[str, str] = {}
    for line in text.splitlines():
        key, equals, value = line.partition("=")
        if equals and key not in stated:
            stated[key] = value.strip()
    name = stated.get("installed_from", "").rstrip("/").rpartition("/")[2]
    if name.lower().endswith(_ARCHIVE_SUFFIX):
        name = name[: -len(_ARCHIVE_SUFFIX)]
    digest = stated.get("sha256", "").lower()
    if _NAME_RE.fullmatch(name) is None or _SHA256_RE.fullmatch(digest) is None:
        return None
    return f"{name} sha256:{digest}"


def _manifest_identity(database: str) -> str | None:
    """``catalog`` and the SHA-256 of the manifest below *database*, or
    ``None`` when it cannot be read whole within the cap."""
    digest = hashlib.sha256()
    size = 0
    try:
        with open_regular_file(os.path.join(database, *_MANIFEST)) as handle:
            while block := handle.read(_CHUNK):
                size += len(block)
                if size > _MANIFEST_BYTES:
                    return None
                digest.update(block)
    except OSError:
        return None
    return f"catalog sha256:{digest.hexdigest()}"


def reference_set(
    executable: str, source: Mapping[str, str] | None = None
) -> str | None:
    """What identifies the reference set of the kit behind *executable*, as
    the module docstring states it, in the environment *source* (default:
    this process's); ``None`` when the tool's version identifies it, or
    nothing can be told. Reads files only; never raises."""
    database, named = _database(executable, os.environ if source is None else source)
    if database is None:
        return None
    declared = _marker_identity(database)
    if declared is not None or not named:
        return declared
    return _manifest_identity(database)


def holds_fingerprints(
    executable: str, source: Mapping[str, str] | None = None
) -> bool | None:
    """Whether the database of the kit behind *executable* holds a weight
    fingerprint to compare with, in the environment *source* (default: this
    process's); ``None`` when that cannot be told: no database found, a
    directory of it that cannot be listed or is a link (not followed), or
    more than :data:`_MAX_NAMES` names. Lists directories only; never
    raises."""
    database, _named = _database(executable, os.environ if source is None else source)
    if database is None:
        return None
    unlisted: list[OSError] = []
    names = 0
    linked = False
    for parent, folders, files in os.walk(database, onerror=unlisted.append):
        if any(name.lower().endswith(_FINGERPRINT_SUFFIX) for name in files):
            return True
        names += len(folders) + len(files)
        if names > _MAX_NAMES:
            return None
        linked |= any(os.path.islink(os.path.join(parent, name)) for name in folders)
    return None if unlisted or linked else False
