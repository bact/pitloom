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
import logging
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import PureWindowsPath
from time import monotonic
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
from pitloom.extract._license_outcomes import Unread, over_cap, tried_files
from pitloom.extract.card_licence import CARD_LICENSE_POINTER, card_licences
from pitloom.extract.remote._hub_api import repo_page_url
from pitloom.extract.remote._hub_claims import HubRepo, card_claim
from pitloom.extract.remote._hub_files import FileKind, HubFiles
from pitloom.extract.remote._hub_outcomes import over_limit
from pitloom.messages import names_text
from pitloom.messages.files import NO_LICENCE, Cap, warn_over_cap

log = logging.getLogger(__name__)

__all__ = ["HubLicence", "card_licence", "licence_file_names", "read_licence_files"]

#: Seconds for the licence files of one model together, and for one of them.
_SECONDS: Final = 120
_FILE_SECONDS: Final = 30
_TIME_CAP: Final = Cap(_SECONDS, "second", "license-download")
_LICENCE_FILE: Final = FileKind(
    LICENSE_FILE_CAP,
    f"license file not read, {NO_LICENCE}",
    source_kind=cm.KIND_PACKAGE_FILE,
    deadline=_FILE_SECONDS,
    over_time=over_limit(Cap(_FILE_SECONDS, "second", "Hub-license-file")),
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
    failure = OSError(errno.EINVAL, os.strerror(errno.EINVAL))
    return say_unread(failure, shown, shown, licence_open=True)


def _late(names: Sequence[str], url: str) -> dict[str, Unread]:
    """Why each of *names*, licence files of the repository at *url*, is not asked
    for: the time for all has passed (:data:`_TIME_CAP`), said in one line."""
    names = list(map(escape_lone_surrogates, names))
    shown = names_text(names)
    warn_over_cap(log, _TIME_CAP, url, f"{shown} not read, {NO_LICENCE}")
    return dict.fromkeys(names, over_cap(_TIME_CAP))


def _downloaded(
    hub: HubFiles,
    repo_id: str,
    names: Sequence[str],
    repo: HubRepo,
    revision: str | None,
) -> tuple[dict[str, bytes], dict[str, Unread]]:
    """The bytes of each of *names*, licence files of the repository *repo_id* at
    *revision*, and why another was not read; none is asked for once the time for
    all has passed (:func:`_late`). One that the Hub did not give is in neither: it
    is said, and is among the outcomes of the Hub's files."""
    members: dict[str, bytes] = {}
    unread: dict[str, Unread] = {}
    until = monotonic() + _SECONDS
    for index, listed in enumerate(names):
        left = until - monotonic()
        if left <= 0:
            unread.update(_late(names[index:], repo.url))
            break
        name = escape_lone_surrogates(listed)
        shown = f"{repo_id}/{name}"
        refused = _refused(listed, shown)
        if refused is not None:
            unread[name] = refused
            continue
        kind = _LICENCE_FILE
        if left < _FILE_SECONDS:
            kind = replace(kind, deadline=left, over_time=over_cap(_TIME_CAP))
        path = hub.read(repo_id, name, revision=revision, kind=kind)
        if path is None:
            continue
        raw = read_license_bytes(path, shown=shown, say_pointer=True, licence_open=True)
        if isinstance(raw, Unread):
            unread[name] = raw
        elif raw is not None:
            members[name] = raw
    return members, unread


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
    or read is said, leaves the licence open, and the next is tried; no more are
    than of a folder (:func:`~pitloom.extract._license_detect.within_files_cap`),
    nor once the time for all has passed (:func:`_late`)."""
    if not hub.asks_hub or not names:
        return LicenceFilesRead()
    kept = within_files_cap(names, repo.url)
    members, unread = _downloaded(hub, repo_id, kept, repo, revision)
    candidates = license_candidates_from_members(members, repo.url)
    tried = tried_files(
        map(escape_lone_surrogates, kept),
        unread,
        repo.url,
        past=files_past_cap(names, kept),
    )
    # one not downloaded has its outcome with those of the Hub's other files
    lost = any(hub.outcomes.is_unread(("model", repo_id), name) for name in kept)
    return LicenceFilesRead(
        tuple(map(candidate_licence, candidates)),
        tried._replace(is_open=tried.is_open or lost),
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
