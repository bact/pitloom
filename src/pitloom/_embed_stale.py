# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which earlier SBOMs a wheel embed replaces.

See also: :mod:`pitloom._embed_wheel` (the embed, which calls
:func:`stale_sboms` and :func:`replaces_foreign_sbom`).
"""

from __future__ import annotations

import logging
import zipfile
from typing import TYPE_CHECKING

from packaging.utils import canonicalize_name

from pitloom._sbom_document import parsed_sbom
from pitloom._sbom_format import extract_spdx3_subject_identity
from pitloom._wheel_sbom_location import read_wheel_member, read_wheel_name_version
from pitloom.core.document import UNKNOWN_NAME, stated_name
from pitloom.core.file_names import sbom_name_key
from pitloom.core.internal_error import reraise_internal
from pitloom.core.pep440 import parse_version
from pitloom.core.placeholder_words import stated_version
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.messages.wheel_sboms import (
    KEPT_LINE,
    NOT_COMPARABLE_LINE,
    SAME_NAME_LINE,
    say_held_sbom,
)
from pitloom.messages.wheels import WheelRefused

if TYPE_CHECKING:
    from pitloom.messages import Line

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
    """*name* without the extension of an SBOM's format, as
    :func:`~pitloom.core.file_names.sbom_name_key`; ``None`` if it has none."""
    lower = name.lower()
    for extension in _EXTENSIONS:
        if lower.endswith(extension):
            return sbom_name_key(lower.removesuffix(extension))
    return None


#: ``software_sbomType`` values of an SBOM a re-embed supersedes.
_REPLACEABLE_SBOM_TYPES = frozenset({"build", "analyzed"})

#: The size up to which a file an embed replaces is always read.
_REPLACED_READ_BYTES = 64 * 1024 * 1024


def _same_name(wheel: str | None, sbom: str | None) -> bool | None:
    """Whether the wheel's ``Name`` *wheel* and the subject's *sbom* are one
    name (PEP 503), or neither side states one (``UNKNOWN`` is none, and
    Pitloom names the package of such a wheel ``unknown``); ``None`` when only
    one does."""
    wheel, sbom = stated_name(wheel), stated_name(sbom)
    if wheel and sbom:
        return canonicalize_name(wheel) == canonicalize_name(sbom)
    if wheel is None and sbom in (None, UNKNOWN_NAME):
        return True
    return None


def _same_version(wheel: str | None, sbom: str | None) -> bool | None:
    """Whether the wheel's ``Version`` *wheel* and the subject's *sbom* are
    one version: equal text, PEP 440 versions that compare equal, or none on
    either side (``UNKNOWN`` is none); ``None`` when they cannot be
    compared."""
    wheel_text = (stated_version(wheel) or "").strip()
    sbom_text = (stated_version(sbom) or "").strip()
    if wheel_text == sbom_text:
        return True
    wheel_v, sbom_v = parse_version(wheel_text), parse_version(sbom_text)
    return None if wheel_v is None or sbom_v is None else wheel_v == sbom_v


def _kept_because(content: bytes, name: str | None, version: str | None) -> Line | None:
    """Why a new embed keeps *content*, a Pitloom SBOM
    (:func:`looks_like_pitloom_sbom`): the line that says so, or ``None`` for
    one it supersedes, of type build or analyzed and for the wheel *name* and
    *version*. One of another type, or of another project or version, is
    somebody's own, shipped on purpose; one that cannot be compared with the
    wheel may be."""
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
        return KEPT_LINE
    subject = extract_spdx3_subject_identity(content)
    if subject is None or subject.gap is not None:
        return NOT_COMPARABLE_LINE
    same = (_same_name(name, subject.name), _same_version(version, subject.version))
    if False in same:
        return KEPT_LINE
    return NOT_COMPARABLE_LINE if None in same else None


def replaces_foreign_sbom(
    zf: zipfile.ZipFile, info: zipfile.ZipInfo | None, new: bytes
) -> bool:
    """Whether an embed of *new* overwrites a file that does not say Pitloom
    made it (:func:`looks_like_pitloom_sbom`): *info*, the
    member under the new SBOM's own name (``None``: there is none), whose
    content is not *new* itself. One that cannot be read counts as one, and so
    does one far larger than *new* (over :data:`_REPLACED_READ_BYTES` and twice
    its size), which is not read: the embed replaces it all the same."""
    if info is None:
        return False
    if info.file_size > max(_REPLACED_READ_BYTES, 2 * len(new)):
        return True
    try:
        content = read_wheel_member(zf, info)
    except WheelRefused:
        return True
    return content != new and not looks_like_pitloom_sbom(content)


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
    new embed removes: those :func:`_kept_because` gives no reason for. Any other
    Pitloom SBOM stays, with one ``WARNING:`` each
    (``wheel-sbom-conflict/held``), naming the wheel by *archive*, its file
    name as the caller was given it. So does an SBOM of *keep*'s name in
    another spelling (:func:`~pitloom.core.file_names.sbom_name_key`) or with
    another format's extension."""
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
            ) or (None, None)
        kept = _kept_because(content, *wheel_id)
        if kept is None:
            stale.add(name)
        else:
            say_held_sbom(log, archive, name, kept)
            said.add(name)
    stem = _stem(keep)  # with its folder, <dist_info>sboms/
    for name in members if stem is not None else ():
        if name not in stale | said | {keep} and _stem(name) == stem:
            say_held_sbom(log, archive, name, SAME_NAME_LINE)
    return frozenset(stale)
