# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a value was stated -- a file and a field of it -- as typed facts,
and the provenance entry made from them.

A project-metadata writer builds a typed :class:`~pitloom.core.claim.Claim`
(:func:`stated_claim`) and writes it in the claim form
(:func:`stated_claim_entry`, :func:`table_entry`); the ``dependencies``
entry, which the dependencies step converts, is still written as today's
string (:func:`field_provenance`, :func:`stated_entry`). A reader that
needs the file or the field again reads them here, never back out of the
string.

See also: :mod:`pitloom.core.lock_origin` (the same for a lock source) and
:mod:`pitloom.core.legacy_entry`.
"""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Iterable
from importlib.metadata import version
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.installed_tool import versioned_tool
from pitloom.core.legacy_entry import (
    PLAIN_FORM,
    LegacyForm,
    claims_entry,
    legacy_claim_entry,
)

__all__ = [
    "DOWNLOAD_LOCATION_LABELS",
    "HOME_PAGE_LABEL",
    "PROJECT_URL_FIELD",
    "FieldOrigin",
    "backend_tool",
    "dotted_key",
    "field_provenance",
    "json_pointer",
    "located",
    "origin_source",
    "project_url_field",
    "split_claim",
    "stated_claim",
    "stated_claim_entry",
    "stated_entry",
    "table_entry",
    "toml_path",
]

#: The field of a part of a project's URL table: ``project_url.<label>``
#: (proposed, not ruled: a model has a field ``url``).
PROJECT_URL_FIELD: Final = "project_url"
#: A key TOML writes bare in a dotted key; any other is quoted.
_BARE_KEY: Final = re.compile(r"[A-Za-z0-9_-]+")

#: The registered technique of a text split into several values.
_LIST_SPLIT: Final = "list-split"


class FieldOrigin(NamedTuple):
    """The file and the field of it that state a value.

    Attributes:
        file: The file's name as provenance shows it (``"setup.cfg"``).
        field: The field's label (``"options.install_requires"``,
            ``"setup(install_requires=...)"``).
    """

    file: str
    field: str


def origin_source(
    origin: FieldOrigin, kind: cm.SourceKind = cm.KIND_MANIFEST
) -> cm.SourceRef:
    """*origin* as the source of a claim: its file, of the kind *kind*, and
    its field."""
    return cm.SourceRef(label=origin.file, kind=kind, location=origin.field)


def stated_claim(field: str, source: cm.SourceRef) -> cm.Claim:
    """The claim that *source* states the value of *field*: ``originator``,
    ``declared``, read (no method class written), no technique."""
    return cm.Claim(
        field=field, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )


def split_claim(claim: cm.Claim) -> cm.Claim:
    """*claim* for a value split into several (authors): ``parsed``,
    ``list-split``."""
    return dataclasses.replace(claim, method=cm.PARSED, technique=_LIST_SPLIT)


def backend_tool(distribution: str) -> str:
    """The ``Tool`` of a value a build backend's library read:
    *distribution* and its installed version (``flit-core 4.2.0``)."""
    return versioned_tool(distribution, version(distribution))


# The URL labels of the main package's home page and download location, exact
# spelling: the fixed mapping from a project's URL table to the package
# (ruled 2026-12-08, Q8 point 1).
#: The URL label of the home page.
HOME_PAGE_LABEL: Final = "Homepage"
#: The URL labels its download location is taken from, the first stated one
#: first. With :data:`HOME_PAGE_LABEL`, the only labels an element holds.
DOWNLOAD_LOCATION_LABELS: Final = ("Source", HOME_PAGE_LABEL)


def project_url_field(label: str) -> str:
    """The field of the URL labelled *label*: ``project_url.<label>``."""
    return f"{PROJECT_URL_FIELD}.{label}"


def dotted_key(*keys: str) -> str:
    """*keys* as one dotted key, each written as TOML writes it: bare when
    it may be, else quoted as a basic string (``project.urls."Bug
    Tracker"``), so a key that holds a dot or a comma stays one key."""
    return ".".join(_toml_key(key) for key in keys)


def toml_path(keys: Iterable[str | int]) -> str:
    """The value at *keys* of a TOML document: :func:`dotted_key`, with a
    place in a list as ``[<n>]`` (``package[3].wheels[0].hash``)."""
    text = ""
    for key in keys:
        if isinstance(key, int):
            text += f"[{key}]"
        else:
            text += f".{_toml_key(key)}" if text else _toml_key(key)
    return text


def json_pointer(*parts: str | int) -> str:
    """*parts* as a JSON Pointer (RFC 6901): each after a ``/``, with
    ``~`` written ``~0`` and ``/`` written ``~1``."""
    return "".join(
        "/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts
    )


def _toml_key(key: str) -> str:
    """*key* as TOML writes it in a dotted key: bare when it may be, else
    a quoted basic string."""
    if _BARE_KEY.fullmatch(key):
        return key
    return json.dumps(key, ensure_ascii=False)


def located(keys: Iterable[str]) -> str | tuple[str, ...] | None:
    """*keys*, the keys of one source that gave a value, as a location:
    ``None`` for none, the key for one, the tuple of several (a list in the
    JSON record)."""
    found = tuple(keys)
    if not found:
        return None
    if len(found) == 1:
        return found[0]
    return found


def stated_claim_entry(field: str, source: cm.SourceRef) -> ce.ClaimEntry:
    """:func:`stated_claim` as its entry in the claim form.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claims_entry`.
    """
    return claims_entry(stated_claim(field, source))


def table_entry(
    table: cm.Claim, parts: Iterable[tuple[str, cm.Claim]]
) -> ce.ClaimEntry:
    """The entry of a table field (the URL table): a claim per part, its
    field the part's (:func:`project_url_field`), or *table*, the claim of
    the table itself, when it has none. The SBOM's writer keeps the parts
    whose value an element holds; *table* says only that the table was
    stated (an empty one stops a fallback).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claims_entry`.
    """
    claims = [
        dataclasses.replace(claim, field=project_url_field(label))
        for label, claim in parts
    ]
    return claims_entry(*(claims or [table]))


def stated_entry(
    field: str, source: cm.SourceRef, form: LegacyForm = PLAIN_FORM
) -> str:
    """:func:`stated_claim` written as today's entry, in *form*
    (``Source``, ``File`` for the container, ``Field`` for the location).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    return legacy_claim_entry(stated_claim(field, source), form)


def field_provenance(
    origin: FieldOrigin, field: str, kind: cm.SourceKind = cm.KIND_MANIFEST
) -> str:
    """The entry of *field* as *origin*, a file of the kind *kind*, states
    it: ``Source: <file> | Field: <field>``."""
    return stated_entry(field, origin_source(origin, kind))
