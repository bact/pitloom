# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of the usage scan: the Python scripts that it did not
read, or did not read in full, recorded on each model whose use they might
say, so that an SBOM tells "no use found" from "not looked at".

See also: :mod:`pitloom.extract.scanner` (``attach_usage_references``: the
scripts read, and the cap on one), :mod:`pitloom.extract._usage_attach` (the
parse) and :mod:`pitloom.extract._source_outcomes` (those of a model file).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim import (
    OUTCOME_FAILED,
    OUTCOME_PARTIAL,
    OUTCOME_REFUSED,
    Outcome,
    SourceOutcome,
)
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.clone_mark import clone_path, in_remote_clone
from pitloom.core.run_settings import setting_reason
from pitloom.core.source_path import SourceNames, label_names
from pitloom.extract._format_only import source_outcome
from pitloom.extract._source_outcomes import reason_of_failure
from pitloom.messages.files import Cap

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import UsageSource

__all__ = ["MAX_SCRIPTS", "NOT_PARSED", "Cause", "ScriptsNotRead", "script_names"]

#: The most scripts one model names for one cause; the last says how many
#: more there are.
MAX_SCRIPTS: Final = 10

#: The ``Note`` of each: what Pitloom went to the script for.
_NOTE: Final = "usage scan"


class Cause(NamedTuple):
    """Why a script was not read, or not in full, as its outcome says it."""

    outcome: Outcome
    reason: str
    note: str = _NOTE

    @classmethod
    def over_file_cap(cls, cap: Cap) -> Cause:
        """The script is over *cap*, the limit on a whole script."""
        return cls(OUTCOME_REFUSED, setting_reason("reader_model_limit"), cap.note)

    @classmethod
    def over_part_cap(cls, cap: Cap) -> Cause:
        """What the script has of one thing is over *cap*; the rest is used."""
        return cls(OUTCOME_PARTIAL, setting_reason("reader_field_limit"), cap.note)

    @classmethod
    def read_failed(cls, exc: Exception) -> Cause:
        """The read of the script, or its decoding, raised *exc*."""
        return cls(OUTCOME_FAILED, reason_of_failure(exc))


#: The script's text is not Python this interpreter parses.
NOT_PARSED: Final = Cause(OUTCOME_FAILED, REASON_SOURCE_MALFORMED)


def script_names(path: Path, stable: str, project_dir: Path) -> SourceNames:
    """How an outcome names a project's script at *path*: by *stable*, its path
    in the project, in a Git URL's clone by its path in the repository."""
    if in_remote_clone():
        return SourceNames(clone_path(path) or stable)
    return label_names(stable, path, project_dir)


class ScriptsNotRead:
    """The scripts of one scan that were not read, or not in full.

    :meth:`add` each in the order of the scan, then :meth:`record` them.
    """

    def __init__(self) -> None:
        #: Each script once, by what names it, with its place in the scan.
        self._scripts: list[SourceOutcome] = []
        self._seen: set[SourceOutcome] = set()
        #: The places of those that may use any model, and of those that
        #: name the model of an ``id``.
        self._any: dict[Cause, list[int]] = {}
        self._named: dict[int, dict[Cause, list[int]]] = {}

    def add(
        self,
        source: UsageSource,
        cause: Cause,
        named: Iterable[AiModelMetadata] | None = None,
    ) -> None:
        """*source* was not read, or not in full, for *cause*. *named*: the
        models its text names (``None``: the text is not known, so it may
        name any). One file that the package holds twice counts once."""
        names = source.source_names()
        note = "; ".join(text for text in (source.container_note, cause.note) if text)
        script = source_outcome(
            names.label,
            cause.outcome,
            cause.reason,
            source.container,
            note,
            listed=names.listed,
        )
        if script in self._seen:
            return
        self._seen.add(script)
        place = len(self._scripts)
        self._scripts.append(script)
        if named is None:
            self._any.setdefault(cause, []).append(place)
            return
        for meta in named:
            self._named.setdefault(id(meta), {}).setdefault(cause, []).append(place)

    def record(self, models: Sequence[AiModelMetadata]) -> None:
        """Give each of *models* the outcomes of its scripts, in the order
        of the scan, at most :data:`MAX_SCRIPTS` for one cause."""
        for meta in models:
            named = self._named.get(id(meta), {})
            places = [
                place
                for cause in dict.fromkeys((*self._any, *named))
                for place in self._kept(cause, named)
            ]
            meta.source_outcome += [script for _, script in sorted(places, key=_first)]

    def _kept(
        self, cause: Cause, named: Mapping[Cause, list[int]]
    ) -> list[tuple[int, SourceOutcome]]:
        """The first scripts of *cause*, each with its place, for a model
        that the scripts *named* name; the last of more than
        :data:`MAX_SCRIPTS` has the number of the rest in its ``Note``."""
        places = self._any.get(cause, [])
        if cause in named:
            places = sorted((*places, *named[cause]))
        kept = [(place, self._scripts[place]) for place in places[:MAX_SCRIPTS]]
        more = len(places) - len(kept)
        if more:
            place, last = kept[-1]
            files = "file" if more == 1 else "files"
            note = f"{last.note}; {more} more {files}"
            kept[-1] = (place, replace(last, note=note))
        return kept


def _first(item: tuple[int, SourceOutcome]) -> int:
    """The place of a script in the scan."""
    return item[0]
