# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of the Hugging Face Hub route: what happened at a
source that gave nothing, written with the element's provenance.

A source that the repository does not hold is silent (``unavailable``). A
request or a download that was tried and failed is ``failed``; one a rule
of this route stopped is ``refused``. Each has a reason of the claim
model's list; a failure whose reason that list does not hold yet leaves no
record (``None``), and its ``WARNING:`` is all that says it: a file
past a time limit (one socket operation's or the whole download's: the error
does not tell which), a file over the cap of ``max-download-bytes``, too
many redirects, a copy that could not be saved.

See also: :mod:`pitloom.extract.remote._hub_api` (the API request's
failure), :mod:`pitloom.extract.remote._hub_files` (a file's) and
:mod:`pitloom.extract.remote.huggingface_dataset` (the lookups not made).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.extract._license_outcomes import Unread
from pitloom.extract.remote._hub_claims import HUB_API
from pitloom.messages.files import Cap

__all__ = [
    "FAILURE_KEY",
    "FileOutcomes",
    "api_outcome",
    "file_outcome",
    "limit_outcome",
]

#: The key of an API answer's record that holds the outcome of a request
#: that failed, in place of the answer.
FAILURE_KEY: Final = "failure"

#: The outcome and reason behind the last part of a file download's error
#: code (``huggingface.<part>``).
_FILE_FAILURES: Final[Mapping[str, tuple[cm.Outcome, str]]] = {
    "access-denied": (cm.OUTCOME_FAILED, cm.REASON_ACCESS_DENIED),
    "download-failed": (cm.OUTCOME_FAILED, cm.REASON_DOWNLOAD_NETWORK_FAILED),
    "url-refused": (cm.OUTCOME_REFUSED, cm.REASON_ADDRESS_REFUSED),
}
_TOO_LARGE: Final = "too-large"
_API_SOURCE: Final = cm.SourceRef(label=HUB_API, kind=cm.KIND_REGISTRY)


def api_outcome(reason: str) -> cm.SourceOutcome:
    """The outcome of a request to the Hub's API that failed for *reason*."""
    return cm.SourceOutcome(
        source=_API_SOURCE, outcome=cm.OUTCOME_FAILED, reason=reason
    )


def limit_outcome(cap: Cap) -> cm.SourceOutcome:
    """The outcome of a request to the Hub's API that a fixed limit of the
    route, *cap*, stopped before it was made (the dataset lookups), the
    cap named by its :attr:`~pitloom.messages.files.Cap.note`."""
    return cm.SourceOutcome(
        source=_API_SOURCE,
        outcome=cm.OUTCOME_REFUSED,
        reason=cm.REASON_OVER_HUB_FETCH_LIMIT,
        note=cap.note,
    )


def file_outcome(
    code: str, source: cm.SourceRef, fixed_cap: Cap | None
) -> cm.SourceOutcome | None:
    """The outcome of the download of *source* (a file of a repository)
    that failed with the error *code* (``huggingface.<part>``); ``None``
    when no reason of the list fits (the module's docstring). *fixed_cap*:
    the cap of the file's kind when that was the cap in force, ``None``
    when ``max-download-bytes`` was."""
    part = code.rpartition(".")[2]
    if part == _TOO_LARGE and fixed_cap is not None:
        return cm.SourceOutcome(
            source=source,
            outcome=cm.OUTCOME_REFUSED,
            reason=cm.REASON_OVER_HUB_FETCH_LIMIT,
            note=fixed_cap.note,
        )
    found = _FILE_FAILURES.get(part)
    if found is None:
        return None
    outcome, reason = found
    return cm.SourceOutcome(source=source, outcome=outcome, reason=reason)


class FileOutcomes:
    """The outcomes of the files of Hub repositories that gave nothing, in
    the order tried, by repository."""

    def __init__(self) -> None:
        self._kept: dict[tuple[str, str], list[cm.SourceOutcome]] = {}
        self._unread: set[tuple[tuple[str, str], str]] = set()

    def mark_unread(self, repo: tuple[str, str], filename: str) -> None:
        """Mark *filename*, a file that *repo* holds, as not read, whether or not
        there is an outcome to :meth:`keep`."""
        self._unread.add((repo, filename))

    def is_unread(self, repo: tuple[str, str], filename: str) -> bool:
        """Whether *filename* of *repo* was marked (:meth:`mark_unread`)."""
        return (repo, filename) in self._unread

    def keep(self, repo: tuple[str, str], outcome: cm.SourceOutcome) -> None:
        """Keep *outcome*, of a file of *repo* (its type and id)."""
        self._kept.setdefault(repo, []).append(outcome)

    def keep_card(self, repo: tuple[str, str], unread: Iterable[Unread]) -> None:
        """Mark the card of *repo* as not read, and keep why, for each reason of
        *unread* (:func:`~pitloom.enrich.readme.read_card`)."""
        for why in unread:
            self.mark_unread(repo, "README.md")
            source = cm.SourceRef(label="README.md", kind=cm.KIND_CARD)
            self.keep(repo, cm.SourceOutcome(source=source, **why._asdict()))

    def keep_malformed(self, repo: tuple[str, str], source: cm.SourceRef) -> None:
        """Keep that *source*, a file of *repo*, was downloaded and is not
        what its format requires."""
        self.keep(
            repo,
            cm.SourceOutcome(
                source=source,
                outcome=cm.OUTCOME_FAILED,
                reason=REASON_SOURCE_MALFORMED,
            ),
        )

    def of(self, repo: tuple[str, str], container: str) -> list[cm.SourceOutcome]:
        """Those of *repo*, each naming *container* (the repository's page
        URL, as the claims of its files do)."""
        return [
            dataclasses.replace(
                kept, source=dataclasses.replace(kept.source, container=container)
            )
            for kept in self._kept.get(repo, ())
        ]
