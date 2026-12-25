# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance record of a downloaded archive: the claims the index
makes of the values the main package holds because the archive was
downloaded.

The values: the package's download location, the exact URL of the file
fetched (``download_url``), its version as the index lists the
release (``version``, beside the claim of the archive's own metadata) and
the SHA-256 of the file (``verified_using``, beside the claim of a wheel's
Merkle root: :mod:`pitloom.assemble.spdx3._archive_hash`), measured from the
bytes and checked against the index's; and, of a yanked file, the sentence
that says so (``source_info``, the package's ``software_sourceInfo``). A local
archive has the claim of its SHA-256 alone (:func:`archive_file_provenance`).
Each is a typed claim in the claim form
(:func:`~pitloom.core.legacy_entry.claim_entry`), which
:func:`~pitloom.assemble.spdx3.provenance.emit_provenance` writes on the
main package. An entry is about a value the SBOM holds: the release page,
a pre-release status, a wheel's tags and the count of wheels passed over have
no entry, as no element holds them (gap FG-15).

The printer sanitises each value, so text from the index cannot add a
segment; only the claims of the hash write a value of their own.

See also: :class:`pitloom.core.acquisition.Acquisition` (the record),
:func:`pitloom.assemble.generate_pypi_sbom` (which sets it) and
:func:`asked_of` (what the run record keeps of the address asked for).
"""

from __future__ import annotations

from typing import Final

from pitloom.assemble.spdx3._archive_hash import archive_hash_entry
from pitloom.core import claim
from pitloom.core.acquisition import Acquisition, ArchiveFile
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.run_settings import run_record_text

__all__ = [
    "DOWNLOAD_URL_FIELD",
    "VERSION_FIELD",
    "acquisition_provenance",
    "archive_file_provenance",
    "asked_of",
]

#: The field of the main package's download location.
DOWNLOAD_URL_FIELD: Final = "download_url"
#: The field of the sentence that says the file is yanked.
SOURCE_INFO_FIELD: Final = "source_info"
#: The field of the main package's version.
VERSION_FIELD: Final = "version"


def _in_answer(acquisition: Acquisition, *keys: str) -> claim.SourceRef:
    """The index's answer, at *keys* of the file's place in its ``urls``
    when the record keeps that place."""
    pointer: str | None = None
    if acquisition.url_index is not None:
        pointer = "/".join(("#/urls", str(acquisition.url_index), *keys))
    return claim.SourceRef(
        label=acquisition.declared_by,
        kind=claim.KIND_REGISTRY,
        location=pointer,
    )


def _download_url(acquisition: Acquisition) -> claim.Claim:
    """The URL the file was downloaded from, which the index's answer lists
    (its own record), at the file's place in the answer's ``urls`` when
    the record keeps it; with its pick rule (*chosen_by*, a rule of the
    claim model) when other wheels matched too.

    Raises:
        pitloom.core.internal_error.InternalError: *chosen_by* is not a
            registered rule (:func:`~pitloom.core.legacy_entry.claim_entry`
            refuses the claim).
    """
    rule: str | None = None
    if acquisition.compatible_skipped:
        rule = acquisition.chosen_by
    return claim.Claim(
        field=DOWNLOAD_URL_FIELD,
        source=_in_answer(acquisition, "url"),
        asserter=claim.OTHER_PARTY,
        basis=claim.DECLARED,
        rule=rule,
    )


def yanked_text(acquisition: Acquisition) -> str | None:
    """The sentence that says the file is yanked and why, as the index states
    it, for ``software_sourceInfo``; ``None`` for a file not yanked."""
    if "yanked" not in acquisition.status:
        return None
    text = f"{acquisition.index} lists {acquisition.filename} as yanked"
    reason = " ".join((acquisition.yanked_reason or "").split())
    return f"{text}: {reason}" if reason else f"{text}, with no reason given"


def _yanked(acquisition: Acquisition) -> claim.Claim:
    """The project yanked the file; the index keeps its statement. The place is
    that of the yanked state: PyPI may give the reason with the release."""
    return claim.Claim(
        field=SOURCE_INFO_FIELD,
        source=_in_answer(acquisition, "yanked"),
        asserter=claim.ORIGINATOR,
        basis=claim.DECLARED,
    )


def archive_file_provenance(archive: ArchiveFile) -> dict[str, str]:
    """The provenance record of the local *archive*: the claim of its
    SHA-256."""
    return {VERIFIED_USING_FIELD: archive_hash_entry(archive.kind, archive.sha256)}


def _release_version(acquisition: Acquisition) -> claim.Claim:
    """The release as the index lists it (the uploader's version, relayed):
    the one the URL named, or the index's latest (rule ``latest``)."""
    rule: str | None = None
    if acquisition.requested_version is None:
        rule = claim.RULE_LATEST
    return claim.Claim(
        field=VERSION_FIELD,
        source=claim.SourceRef(
            label=acquisition.declared_by,
            kind=claim.KIND_REGISTRY,
            location="#/info/version",
        ),
        asserter=claim.ORIGINATOR,
        basis=claim.DECLARED,
        rule=rule,
    )


def acquisition_provenance(acquisition: Acquisition) -> dict[str, str]:
    """The provenance record of *acquisition*, in a fixed order: the claim
    of the download location, the index's claim of the version, those of the
    file's SHA-256, then its claim that the file is yanked, if it is."""
    record = {
        DOWNLOAD_URL_FIELD: claim_entry(_download_url(acquisition)),
        VERSION_FIELD: claim_entry(_release_version(acquisition)),
        VERIFIED_USING_FIELD: archive_hash_entry(
            acquisition.filename,
            acquisition.sha256,
            stated=_in_answer(acquisition, "digests", "sha256"),
        ),
    }
    if yanked_text(acquisition) is not None:
        record[SOURCE_INFO_FIELD] = claim_entry(_yanked(acquisition))
    return record


def asked_of(acquisition: Acquisition) -> dict[str, str] | None:
    """What the run record keeps of a request the SBOM differs from (key
    ``asked``, ruling Q9 of wiring step 6): the address asked for
    (``target``) when it names the project otherwise than the index was
    asked for it (another letter case, ``_`` for ``-``), and with it the
    version as it spelled it (``version``) when the index spells that
    release otherwise; each compared as text, as typed and as read.
    ``None`` when nothing differs, or the record keeps no address.

    Raises:
        pitloom.core.internal_error.InternalError: A value is not one the
            run record may hold
            (:func:`~pitloom.core.run_settings.run_record_text`), which
            :func:`~pitloom.extract.remote.pypi_url.parse_pypi_url` refuses.
    """
    target = acquisition.requested_url
    if target is None:
        return None
    asked: dict[str, str] = {}
    if acquisition.requested_name is not None and (
        acquisition.requested_name != acquisition.name
    ):
        asked["target"] = target
    requested = acquisition.requested_version
    if requested is not None and requested != acquisition.version:
        asked["target"] = target
        asked["version"] = requested
    if not asked:
        return None
    if not all(run_record_text(value) for value in asked.values()):
        raise InternalError("an address asked for the run record cannot hold")
    return asked
