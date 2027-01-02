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
record (``None``), and its ``WARNING:`` is all that says it: a file over the cap
of ``max-download-bytes``, too many redirects, a copy that could not be saved.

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
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages.files import Cap

__all__ = [
    "FAILURE_KEY",
    "FileOutcomes",
    "api_outcome",
    "file_outcome",
    "limit_outcome",
    "over_limit",
]

#: The key of an API answer's record that holds the outcome of a request
#: that failed, in place of the answer.
FAILURE_KEY: Final = "failure"

#: The outcome and reason behind the last part of a file download's error
#: code (``huggingface.<part>``).
_FILE_FAILURES: Final[Mapping[str, tuple[cm.Outcome, str]]] = {
    "access-denied": (cm.OUTCOME_FAILED, cm.REASON_ACCESS_DENIED),
    "download-timeout": (cm.OUTCOME_FAILED, cm.REASON_OVER_HUB_TIMEOUT),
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
    return cm.SourceOutcome(source=_API_SOURCE, **over_limit(cap)._asdict())


def over_limit(cap: Cap) -> Unread:
    """The refusal of a file past *cap*, a fixed limit of the route."""
    return Unread(cm.OUTCOME_REFUSED, cm.REASON_OVER_HUB_FETCH_LIMIT, cap.note)


def file_outcome(
    error: RemoteSourceError,
    source: cm.SourceRef,
    fixed_cap: Cap | None,
    over_time: Unread,
) -> cm.SourceOutcome | None:
    """The outcome of the download of *source* (a file of a repository)
    that failed with *error* (code ``huggingface.<part>``); ``None``
    when no reason of the list fits (the module's docstring). *fixed_cap*:
    the cap of the file's kind when that was the cap in force, ``None``
    when ``max-download-bytes`` was. *over_time*: why, when the time for the
    whole download had passed."""
    part = error.code.rpartition(".")[2]
    if error.past_deadline:
        return cm.SourceOutcome(source=source, **over_time._asdict())
    if part == _TOO_LARGE and fixed_cap is not None:
        return cm.SourceOutcome(source=source, **over_limit(fixed_cap)._asdict())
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
