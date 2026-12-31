# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of a Hugging Face Hub model: those its card names, and the
licence files at the top of its repository.

The files are those a local model's folder is read for
(:func:`~pitloom.extract._license_file_name.pick_license_names`: no ``NOTICE``,
none in a sub-folder), downloaded whatever the card states and compared with it
when the SBOM is built, by the rules of a local model.

See also: :mod:`pitloom.extract.remote.huggingface_fetch` (the other files),
:mod:`pitloom.assemble.spdx3._model_licences` (what the two declare and
conclude) and :mod:`pitloom.extract._model_licence_files` (a local model's).
"""

from __future__ import annotations

import errno
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import PureWindowsPath
from typing import Any, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim_entry import claims_entry, record_claim
from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.stated_licence import LicenceFilesRead
from pitloom.core.untrusted_text import escape_lone_surrogates
from pitloom.extract._license_detect import (
    LICENSE_FILE_CAP,
    candidate_licence,
    files_past_cap,
    license_candidates_from_members,
    read_license_bytes,
    within_files_cap,
)
from pitloom.extract._license_file_name import pick_license_names
from pitloom.extract._license_link import say_unread
from pitloom.extract._license_outcomes import Unread, tried_files
from pitloom.extract.card_licence import CARD_LICENSE_POINTER, card_licences
from pitloom.extract.remote._hub_api import repo_page_url
from pitloom.extract.remote._hub_claims import HubRepo, card_claim
from pitloom.extract.remote._hub_files import FileKind, HubFiles

__all__ = ["HubLicence", "card_licence", "licence_file_names", "read_licence_files"]

_LICENCE_FILE: Final = FileKind(
    LICENSE_FILE_CAP, "license file not read", source_kind=cm.KIND_PACKAGE_FILE
)


class HubLicence(NamedTuple):
    """The licence the card of a Hub model states."""

    text: str | None
    #: The licences the card lists after *text*.
    further: FurtherLicences | None = None
    #: The card's value that names no licence (``other``), as written, for
    #: ``extra_data["hf.license_raw"]``.
    vague: str | None = None
    #: Whether a licence text of the card held a lone surrogate.
    lone: bool = False


def licence_file_names(files: Iterable[str]) -> list[str]:
    """The licence files at the top of a repository that holds *files*, in the
    order they are read; none with a drive or a backslash (``C:LICENSE``), which
    is a path on Windows."""
    names = [name for name in files if PureWindowsPath(name).name == name]
    return pick_license_names(names)


def _refused(name: str, shown: str) -> Unread | None:
    """Why the file *name*, said as *shown*, is not asked for: no URL and no
    file can have the name (a NUL, a lone surrogate). ``None`` for any other."""
    if "\0" not in name and escape_lone_surrogates(name) == name:
        return None
    return say_unread(OSError(errno.EINVAL, os.strerror(errno.EINVAL)), shown, shown)


def read_licence_files(
    hub: HubFiles,
    repo_id: str,
    names: Sequence[str] | None,
    repo: HubRepo,
    revision: str | None,
) -> LicenceFilesRead:
    """The licence files *names* (:func:`licence_file_names`; ``None`` when the
    Hub showed no file list) of the repository *repo_id* at *revision*, each
    with *repo* as the container of its claim. One that cannot be downloaded
    or read is said, and the next is tried; no more are than of a folder
    (:func:`~pitloom.extract._license_detect.within_files_cap`)."""
    if not hub.asks_hub or not names:
        return LicenceFilesRead()
    kept = within_files_cap(names, repo.url)
    members: dict[str, bytes] = {}
    unread: dict[str, Unread] = {}
    for listed in kept:
        name = escape_lone_surrogates(listed)
        refused = _refused(listed, f"{repo_id}/{name}")
        if refused is not None:
            unread[name] = refused
            continue
        path = hub.read(repo_id, name, revision=revision, kind=_LICENCE_FILE)
        if path is None:
            continue  # said, and kept with the outcomes of the Hub's files
        raw = read_license_bytes(path, shown=f"{repo_id}/{name}", say_pointer=True)
        if isinstance(raw, Unread):
            unread[name] = raw
        elif raw is not None:
            members[name] = raw
    candidates = license_candidates_from_members(members, repo.url)
    return LicenceFilesRead(
        tuple(map(candidate_licence, candidates)),
        tried_files(
            map(escape_lone_surrogates, kept),
            unread,
            repo.url,
            past=files_past_cap(names, kept),
        ),
        rule=repo.rule,
    )


def card_licence(
    card_data: Mapping[str, Any],
    repo_id: str,
    provenance: dict[str, str],
    repo: HubRepo,
) -> HubLicence:
    """The licences that the card of the model *repo_id* names
    (:func:`~pitloom.extract.card_licence.card_licences`), with their claims in
    *provenance*. A value that names no licence (``other``, ``unknown``) stands where
    the card states no other, as one of a local model's card does."""
    stated = card_licences(card_data, repo_page_url(repo_id))
    from_card = card_claim(cm.LICENSE_FIELD, CARD_LICENSE_POINTER, repo)
    if stated.other:
        provenance[cm.LICENSE_FIELD] = claims_entry(
            *(
                replace(card_claim(cm.LICENSE_FIELD, at, repo), value=text)
                for text, at in stated.stated
            )
        )
    elif stated.texts:
        record_claim(provenance, from_card)
    if stated.texts:
        return HubLicence(stated.texts[0], stated.further, stated.vague, stated.lone)
    if stated.vague:
        record_claim(provenance, from_card)
    return HubLicence(stated.vague, vague=stated.vague)
