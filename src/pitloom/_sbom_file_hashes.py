# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Comparing the hashes an SBOM given to embed states with the wheel it is
embedded in, and with its files.

See also: :mod:`pitloom._sbom_format` (the name and version cross-check).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from packaging.utils import canonicalize_name

from pitloom._sbom_document import sbom_graph
from pitloom.core.hash_comments import (
    ARCHIVE_HASH_COMMENT,
    PAYLOAD_ROOT_COMMENT,
)
from pitloom.core.path_below import nfc
from pitloom.core.pep440 import parse_version
from pitloom.core.project import ProjectFile


def _stated_hashes(element: dict[str, Any]) -> list[tuple[str, str]]:
    """The SHA-256 and SHA-512 digests of *element*'s ``verifiedUsing``, each
    an algorithm and a lowercase digest."""
    used = element.get("verifiedUsing")
    found: list[tuple[str, str]] = []
    for item in used if isinstance(used, list) else []:
        if not isinstance(item, dict):
            continue
        algorithm, digest = item.get("algorithm"), item.get("hashValue")
        if algorithm in ("sha256", "sha512") and isinstance(digest, str):
            found.append((algorithm, digest.lower()))
    return found


def _one_release(stated: object, version: str | None) -> bool:
    """Whether *stated* is *version*, as PEP 440 compares them."""
    parsed = parse_version(stated)
    return stated == version or (
        parsed is not None and parsed == parse_version(version)
    )


def _wheel_hashes(element: Any, name: str, version: str | None) -> list[str]:
    """The SHA-256 of the wheel file that *element* states, if it is the package
    Pitloom writes for the wheel *name* *version*: the hash is then beside the
    wheel's Merkle root, which an sdist's is not."""
    if not isinstance(element, dict) or element.get("type") != "software_Package":
        return []
    if canonicalize_name(str(element.get("name"))) != canonicalize_name(name):
        return []
    used = element.get("verifiedUsing")
    if not isinstance(used, list) or not _one_release(
        element.get("software_packageVersion"), version
    ):
        return []
    stated = {
        str(item.get("comment")): str(item.get("hashValue"))
        for item in used
        if isinstance(item, dict)
    }
    if PAYLOAD_ROOT_COMMENT not in stated or ARCHIVE_HASH_COMMENT not in stated:
        return []
    return [stated[ARCHIVE_HASH_COMMENT]]


def wheel_hash_before_embed(
    sbom: bytes, digest: str, name: str | None, version: str | None
) -> str | None:
    """The SHA-256 of the wheel *name* *version* that *sbom*, about to be
    embedded in it, states: *digest*, the file's own, anywhere in an SBOM of any
    format, else the one the wheel's package has (of an earlier embed, or of
    another build; not looked for when *name* is ``None``). ``None`` for
    neither. The embed changes the file, so no such hash is the wheel's
    afterwards."""
    if digest.encode("ascii") in sbom.lower():
        return digest
    if name is None:
        return None
    for element in sbom_graph(sbom) or []:
        for stated in _wheel_hashes(element, name, version):
            return stated
    return None


def _file_hashes(file: ProjectFile) -> dict[str, set[str | None]]:
    """The digests an SBOM of *file*, a wheel's member, may state: those of
    its bytes and, for a Git LFS pointer, the ``oid`` an SBOM of the project
    states instead."""
    pointer = file.lfs_pointer
    return {
        "sha256": {file.digest_sha256, pointer.oid if pointer else None},
        "sha512": {file.digest_sha512},
    }


def files_with_other_hashes(sbom: bytes, files: Iterable[ProjectFile]) -> list[str]:
    """The names, sorted, of the wheel's *files* that the SPDX 3 document
    *sbom* lists by the same name with another SHA-256 or SHA-512: an SBOM
    of other content.

    A file the SBOM does not list, or lists with neither hash, is not
    compared, nor is one the wheel does not hold. Where several elements have
    one name, one that agrees is enough. Empty for a document that is not
    SPDX 3.
    """
    stated: dict[str, list[list[tuple[str, str]]]] = {}
    for element in sbom_graph(sbom) or []:
        if not isinstance(element, dict) or element.get("type") != "software_File":
            continue
        name, hashes = element.get("name"), _stated_hashes(element)
        if isinstance(name, str) and hashes:
            stated.setdefault(nfc(name), []).append(hashes)
    differing = []
    for file in files:
        actual = _file_hashes(file)
        listed = stated.get(nfc(file.distribution_path))
        if file.digest_sha256 is None or not listed:
            continue
        if not any(
            all(digest in actual[algorithm] for algorithm, digest in hashes)
            for hashes in listed
        ):
            differing.append(file.distribution_path)
    return sorted(differing)
