# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a Git address resolved to, written on the element the SBOM
describes: the commit read, as an external identifier of type ``swhid`` and
in the download location, each with its claim; and what the run record
keeps of the address asked for.

- ``swh:1:rev:<commit>;origin=<URL>``: the commit as a SWHID names it. A
  repository whose commits are SHA-256 has none (a SWHID holds SHA-1).
- ``git+<URL>@<commit>#subdirectory=<folder>``: SPDX 3 fixes no syntax for a
  version control location (gap FG-24); this is pip's and the PURL
  specification's.

See also: :class:`pitloom.core.git_state.GitState` (the record) and
:mod:`pitloom.assemble.spdx3.provenance_acquisition` (a package index).
"""

from __future__ import annotations

from typing import Final
from urllib.parse import quote

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.provenance import emit_provenance, resolve_encoder
from pitloom.assemble.spdx3.provenance_acquisition import DOWNLOAD_LOCATION_FIELD
from pitloom.core import claim
from pitloom.core.git_state import GitState
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.run_settings import run_record_text
from pitloom.export.spdx3_json import Spdx3JsonExporter

__all__ = [
    "SWHID_FIELD",
    "add_git_state",
    "add_model_git_state",
    "asked_of_git",
    "git_download_location",
    "git_provenance",
    "git_swhid",
]

#: The field of the external identifier that names the commit.
SWHID_FIELD: Final = "swhid"
#: The length of a SHA-1 commit id in hex digits, the only one a SWHID holds.
_SHA1_HEX: Final = 40
#: What a URL may hold unencoded; ``%`` too: the text is a URL already.
_URL_SAFE: Final = "%/:@!$&'()*+,;=~[]"


def _uri(url: str) -> str:
    """*url* with each character no URI may hold (white space, ``|``, a
    letter outside ASCII) percent-encoded; any other URL is unchanged."""
    return quote(url, safe=_URL_SAFE)


def git_swhid(state: GitState) -> str | None:
    """The SWHID of the commit read, qualified by the repository it is of;
    ``None`` for a SHA-256 commit id."""
    if len(state.commit) != _SHA1_HEX:
        return None
    # The two characters the qualifier's syntax takes, "%" first.
    origin = _uri(state.repository).replace("%", "%25").replace(";", "%3B")
    return f"swh:1:rev:{state.commit};origin={origin}"


def git_download_location(state: GitState) -> str:
    """The repository, the commit and the folder read, as one location. A
    model file's own name is not in it: the syntax names a folder."""
    location = f"git+{_uri(state.repository)}@{state.commit}"
    if state.subdir:
        # A name on disk, not URL text: a "%" of it is encoded too.
        location += f"#subdirectory={quote(state.subdir, safe='/*')}"
    return location


def _commit_claim(state: GitState, field: str) -> claim.Claim:
    """The repository's own record of the commit *field* holds: at the
    branch or tag asked for, by the rule ``default-branch`` when nothing
    was, and as given when the commit was."""
    return claim.Claim(
        field=field,
        source=claim.SourceRef(
            label=state.repository,
            kind=claim.KIND_REPOSITORY,
            location=state.asked_ref,
        ),
        asserter=claim.ORIGINATOR,
        basis=claim.DECLARED,
        rule=claim.RULE_DEFAULT_BRANCH if state.default_branch else None,
    )


def git_provenance(state: GitState) -> dict[str, str]:
    """The claims of the values :func:`add_git_state` writes, in a fixed
    order."""
    fields = [DOWNLOAD_LOCATION_FIELD]
    if git_swhid(state) is not None:
        fields.append(SWHID_FIELD)
    return {field: claim_entry(_commit_claim(state, field)) for field in fields}


def add_git_state(package: spdx3.software_Package, state: GitState) -> None:
    """Write the commit read on *package*, the element the SBOM describes:
    its download location (in place of any other) and, for a SHA-1 commit,
    one more external identifier."""
    package.software_downloadLocation = git_download_location(state)
    swhid = git_swhid(state)
    if swhid is not None:
        package.externalIdentifier.append(
            spdx3.ExternalIdentifier(
                externalIdentifierType=spdx3.ExternalIdentifierType.swhid,
                identifier=swhid,
            )
        )


def add_model_git_state(
    package: spdx3.ai_AIPackage,
    state: GitState,
    document: tuple[spdx3.CreationInfo, str, str],
    exporter: Spdx3JsonExporter,
    config: ProvenanceConfig,
) -> dict[str, str] | None:
    """:func:`add_git_state` and :func:`git_provenance` for the model an SBOM
    describes, added after every other element so that no other id moves;
    returns :func:`asked_of_git`. *document* is the creation information,
    name and UUID of the document."""
    creation_info, doc_name, doc_uuid = document
    add_git_state(package, state)
    emit_provenance(
        subject=package,
        provenance=git_provenance(state),
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=config,
        encoder=resolve_encoder(config.schema),
    )
    return asked_of_git(state)


def asked_of_git(state: GitState) -> dict[str, str] | None:
    """What the run record keeps of an address the SBOM differs from (key
    ``asked``): ``target`` alone for a repository the server moved, with
    ``revision`` for a revision named and not read; ``None`` when nothing
    differs.

    Raises:
        pitloom.core.internal_error.InternalError: A value is not one the
            run record may hold, which the Git route refuses
            (``git-url-invalid``).
    """
    if state.asked_target is None:
        return None
    asked = {"target": state.asked_target}
    if state.asked_revision is not None:
        asked["revision"] = state.asked_revision
    if not all(run_record_text(value) for value in asked.values()):
        raise InternalError("an address asked for the run record cannot hold")
    return asked
