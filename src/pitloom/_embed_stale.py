# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which earlier SBOMs a wheel embed replaces.

See also: :mod:`pitloom._embed_wheel` (the embed, which calls
:func:`stale_sboms`).
"""

from __future__ import annotations

import logging
import zipfile

from pitloom._sbom_document import parsed_sbom
from pitloom._sbom_format import check_spdx3_name_version, detect_sbom_format
from pitloom._wheel_sbom_location import read_wheel_member, read_wheel_name_version
from pitloom.core.internal_error import reraise_internal
from pitloom.export.spdx3_json import SPDX3_JSONLD_EXTENSION
from pitloom.messages.wheel_sboms import KEPT_LINE, SAME_NAME_LINE, say_held_sbom

log = logging.getLogger(__name__)


def looks_like_pitloom_sbom(content: bytes) -> bool:
    """Check whether an SPDX 3 JSON-LD payload was created by Pitloom."""
    try:
        doc = parsed_sbom(content).value
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return False
    graph = doc.get("@graph") if isinstance(doc, dict) else None
    if not isinstance(graph, list):
        return False
    return any(
        isinstance(node, dict)
        and node.get("type") in ("Tool", "SoftwareAgent")
        and node.get("name") == "Pitloom"
        for node in graph
    )


#: The extensions an SBOM is embedded under (``embedded_extension``).
_EXTENSIONS = (SPDX3_JSONLD_EXTENSION, ".cdx.json", ".spdx.json")


def _stem(name: str) -> str | None:
    """*name* in lowercase without the extension of an SBOM's format; ``None``
    if it has none."""
    lower = name.lower()
    for extension in _EXTENSIONS:
        if lower.endswith(extension):
            return lower.removesuffix(extension)
    return None


#: ``software_sbomType`` values of an SBOM a re-embed supersedes.
_REPLACEABLE_SBOM_TYPES = frozenset({"build", "analyzed"})


def _is_replaceable_sbom(content: bytes, name: str | None, version: str | None) -> bool:
    """Whether *content*, a Pitloom SBOM (:func:`looks_like_pitloom_sbom`),
    is of type build or analyzed and for the wheel *name* and *version*: the
    SBOM a new embed supersedes. One of another type, or of another project
    or version (or one whose subject cannot be told), is somebody's own,
    shipped on purpose."""
    graph = parsed_sbom(content).value["@graph"]
    stated = [
        node.get("software_sbomType")
        for node in graph
        if isinstance(node, dict) and node.get("type") == "software_Sbom"
    ]
    types = {
        t
        for value in stated
        if isinstance(value, list)
        for t in value
        if isinstance(t, str)
    }
    if not types & _REPLACEABLE_SBOM_TYPES:
        return False
    mismatches, warnings = check_spdx3_name_version(
        name, version, content, detect_sbom_format(content)
    )
    return not mismatches and not warnings


def stale_sboms(
    zf: zipfile.ZipFile,
    members: dict[str, zipfile.ZipInfo],
    dist_info: str,
    keep: str,
    identity: tuple[str | None, str | None] | None,
    *,
    archive: str,
) -> frozenset[str]:
    """The Pitloom SBOMs under ``<dist_info>sboms/`` (other than *keep*) a
    new embed removes: those :func:`_is_replaceable_sbom` accepts. Any other
    Pitloom SBOM stays, with one ``WARNING:`` each
    (``wheel-sbom-conflict/held``), naming the wheel by *archive*, its file
    name as the caller was given it. So does an SBOM of *keep*'s name in
    another letter case or with another format's extension."""
    candidates = [
        (name, info)
        for name, info in members.items()
        if name.startswith(f"{dist_info}sboms/")
        and name.endswith(SPDX3_JSONLD_EXTENSION)
        and name != keep
    ]
    stale: set[str] = set()
    said: set[str] = set()
    wheel_id = identity
    for name, info in candidates:
        content = read_wheel_member(zf, info)
        if not looks_like_pitloom_sbom(content):
            continue
        if wheel_id is None:
            wheel_id = read_wheel_name_version(
                zf, dist_info, members=list(members.items())
            )
        if _is_replaceable_sbom(content, *wheel_id):
            stale.add(name)
        else:
            say_held_sbom(log, archive, name, KEPT_LINE)
            said.add(name)
    stem = _stem(keep)  # with its folder, <dist_info>sboms/
    for name in members if stem is not None else ():
        if name not in stale | said | {keep} and _stem(name) == stem:
            say_held_sbom(log, archive, name, SAME_NAME_LINE)
    return frozenset(stale)
