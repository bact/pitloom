# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reader of a Model Provenance Kit report: ``provenancekit scan
--json`` or ``provenancekit compare --json`` standard output, as bytes.

:func:`read_report` takes the bytes and a display name (a file's path as
given, or whatever names the bytes), so a later caller that runs the kit
feeds its captured output the same way :func:`load_report` feeds a file.
The shape is the one measured from kit 1.2.0
(``tests/fixtures/provenance-kit/``): a key Pitloom does not know is
ignored; a known key holding another type than the kit writes makes the
whole report malformed (``provenance-report-malformed``), never half read.
An unknown string where the kit writes one of a few (a ``verification``, a
decision) is kept as stated and never counts as confirmed. A lone surrogate
in a key or a string, which no SBOM can hold, is written as the text
``\\udXXX`` (:func:`~pitloom.enrich.provenance_kit._shape.text_safe`) with one
``text-malformed`` ``WARNING:`` per report, a file's or a run's, as a model's
own metadata is.

Errors, each raised before any model is changed: a file that is not there
(``input-not-found``) or cannot be read (``file-unreadable``), bytes that
are no JSON or no JSON object (``json-malformed``), and a report of another
shape (``provenance-report-malformed``). A file over
:data:`PROVENANCE_REPORT_CAP` is not read, with one ``over-cap``
``WARNING:``.

See also: :mod:`pitloom.core.provenance_finding` (what is kept) and
:mod:`pitloom.enrich.provenance_kit._shape` (the typed reads).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import os
from pathlib import PurePath
from typing import Any, Final

from pitloom.core.canonical_json import canonical_json_bytes
from pitloom.core.given_path import given_spelling
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.provenance_finding import (
    KIT_NAME,
    SCORE_KEYS,
    ConfigInconsistency,
    KitCandidate,
    KitModel,
    KitModelInfo,
    KitReport,
)
from pitloom.enrich.provenance_kit._shape import (
    Table,
    json_text,
    parse_json,
    text_safe,
)
from pitloom.messages import CodedValueError
from pitloom.messages.files import Cap, file_unreadable_error, warn_over_cap
from pitloom.messages.provenance_kit import not_a_report_error
from pitloom.messages.targets import input_not_found
from pitloom.messages.text import (
    JSON_MALFORMED,
    NOT_JSON_LINE,
    NOT_OBJECT_LINE,
    warn_lone_surrogates,
)

__all__ = [
    "PROVENANCE_REPORT_CAP",
    "REPORT_KIND",
    "REPORT_USE",
    "finding_provenance",
    "load_report",
    "read_report",
    "read_run_report",
    "report_provenance",
]

log = logging.getLogger(__name__)

#: The most bytes of one report read. A real report is a few KiB (a scan
#: lists three matches); 16 MiB leaves room for orders of magnitude more
#: while a crafted file of gigabytes is never parsed.
PROVENANCE_REPORT_MAX_BYTES: Final = 16 * 1024 * 1024
#: :data:`PROVENANCE_REPORT_MAX_BYTES` as an ``over-cap`` line names it.
PROVENANCE_REPORT_CAP: Final = Cap(
    PROVENANCE_REPORT_MAX_BYTES, "byte", "provenance-report"
)
#: What a report is read for, as its lines say it.
REPORT_USE: Final = "for the provenance report"
#: What a missing report is named as (``input-not-found``).
REPORT_KIND: Final = "provenance report"

#: The integer fields of ``model_info``.
_WHOLE_INFO: Final = (
    "hidden_size",
    "num_hidden_layers",
    "num_attention_heads",
    "num_key_value_heads",
    "head_dim",
    "intermediate_size",
    "vocab_size",
    "num_parameters",
)
#: The string fields of ``model_info``.
_TEXT_INFO: Final = (
    "model_type",
    "hidden_act",
    "arch_hash",
    "family_hash",
    "param_bucket",
)


def report_provenance(name: str, sha256: str) -> str:
    """The provenance string of the report named *name* whose bytes have
    the SHA-256 *sha256*: the kit, the report's file name, its digest."""
    source = provenance_source(KIT_NAME, file=name)
    return provenance_segment(source, "Value", f"sha256:{sha256}")


#: The keys of a report that differ on every run of the kit: dropped from
#: what the SHA-256 of a run's output is taken over.
_TIMING_KEYS: Final = frozenset(
    {"time_seconds", "timing", "elapsed_ms", "extract_seconds", "lookup_seconds"}
)
#: The kit's distribution, as the provenance of a run names its version.
_KIT_DISTRIBUTION: Final = "cisco-ai-provenance-kit"


def run_provenance(command: str, sha256: str, version: str | None) -> str:
    """The provenance string of the run *command* (as stated) whose output
    has the steady SHA-256 *sha256*: the kit, the run, the kit's *version*
    when known, the digest."""
    source = provenance_segment(provenance_source(KIT_NAME), "Method", command)
    if version is not None:
        source = provenance_segment(source, "Tool", f"{_KIT_DISTRIBUTION}=={version}")
    return provenance_segment(source, "Value", f"sha256:{sha256}")


def finding_provenance(report: KitReport) -> str:
    """The provenance string of *report*: a file's
    (:func:`report_provenance`) or a run's (:func:`run_provenance`)."""
    if report.command is None:
        return report_provenance(report.name, report.sha256)
    return run_provenance(report.command, report.sha256, report.tool_version)


def _without_timing(value: object) -> object:
    """*value* (parsed JSON) without the keys of :data:`_TIMING_KEYS`, at
    any depth."""
    if isinstance(value, dict):
        return {
            k: _without_timing(v) for k, v in value.items() if k not in _TIMING_KEYS
        }
    if isinstance(value, list):
        return [_without_timing(v) for v in value]
    return value


def _without_folder(value: object, folder: str, name: str) -> object:
    """*value* (parsed JSON) with *folder*, the absolute model folder a run
    was given, as *name* wherever a string states it or a path below it."""
    if isinstance(value, dict):
        return {k: _without_folder(v, folder, name) for k, v in value.items()}
    if isinstance(value, list):
        return [_without_folder(v, folder, name) for v in value]
    if isinstance(value, str) and (
        value == folder or value.startswith((folder + "/", folder + "\\"))
    ):
        return name + value[len(folder) :]
    return value


def read_run_report(
    raw: bytes,
    shown: str,
    *,
    command: str,
    version: str | None,
    folder: tuple[str, str] | None = None,
) -> KitReport:
    """The report a run of the kit wrote to its standard output, *raw*,
    read as a report file is (:func:`read_report`), named *shown* in
    messages and *command* (the run as stated, never a path) in the SBOM.
    Its SHA-256 is of its RFC 8785 form without the timing fields
    (:data:`_TIMING_KEYS`) and with *folder* (the absolute model folder the
    run was given, and the name that stands for it) as that name, so the
    same run on the same input gives the same digest wherever the folder
    is; *version* is the kit's, when known. A lone surrogate is written as
    text there too (:func:`~._shape.text_safe`), after the folder is
    replaced.

    Raises:
        pitloom.messages.CodedValueError: As :func:`read_report`.
    """
    report = read_report(raw, shown, name=command)
    # NaN and Infinity, which JSON text has no number for, as text.
    parsed = json.loads(raw, parse_constant=str)
    steady_form = _without_timing(parsed)
    if folder is not None:
        steady_form = _without_folder(steady_form, *folder)
    steady = canonical_json_bytes(text_safe(steady_form)[0])
    return dataclasses.replace(
        report,
        sha256=hashlib.sha256(steady).hexdigest(),
        command=command,
        tool_version=version,
    )


def _scores(*tables: Table | None) -> dict[str, str | None]:
    """Each key of :data:`SCORE_KEYS` *tables* hold (the first that holds
    it) -> its number as spelt, ``None`` for ``null``."""
    found: dict[str, str | None] = {}
    for table in tables:
        if table is None:
            continue
        for key in SCORE_KEYS:
            if key not in found and table.has(key):
                found[key] = table.number(key)
    return {key: found[key] for key in SCORE_KEYS if key in found}


def _inconsistencies(holder: Table) -> tuple[ConfigInconsistency, ...]:
    """The ``config_inconsistent`` entries *holder* lists."""
    entries = []
    for index, entry in enumerate(holder.items("config_inconsistent")):
        place = holder.key(f"config_inconsistent[{index}]")
        table = Table(entry, place, holder.shown)
        declared = table.raw("declared")
        entries.append(
            ConfigInconsistency(
                field=str(table.text("field", required=True)),
                declared=None if declared is None else json_text(declared),
                observed=tuple(json_text(v) for v in table.items("observed")),
                model=table.text("model"),
            )
        )
    return tuple(entries)


def _model_info(info: Table) -> KitModelInfo:
    """A ``scan``'s ``model_info``."""
    wholes: dict[str, Any] = {key: info.whole(key) for key in _WHOLE_INFO}
    texts: dict[str, Any] = {key: info.text(key) for key in _TEXT_INFO}
    return KitModelInfo(
        architectures=info.texts("architectures"),
        tie_word_embeddings=info.flag("tie_word_embeddings"),
        has_weight_signals=info.flag("has_weight_signals"),
        **wholes,
        **texts,
    )


def _match(entry: object, path: str, shown: str) -> KitCandidate:
    """One ``scan`` match."""
    match = Table(entry, path, shown)
    scores = match.table("scores")
    return KitCandidate(
        other=KitModel(
            model_id=str(match.text("model_id", required=True)),
            asset_id=match.text("asset_id"),
            family_id=match.text("family_id"),
            family_name=match.text("family_name"),
            param_bucket=match.text("param_bucket"),
        ),
        scores=_scores(scores),
        match_type=match.text("match_type"),
        mfi_match=None if scores is None else scores.text("mfi_match_type"),
        verification=None if scores is None else scores.text("verification"),
        decision=match.text("provenance_decision"),
    )


def _scan(top: Table, name: str, digest: str, shown: str) -> KitReport:
    """A ``scan`` report."""
    info = top.table("model_info", required=True)
    if info is None:  # required: Table() raised already
        raise not_a_report_error(shown, top.place("model_info"))
    matches = top.items("matches", required=True)
    return KitReport(
        kind="scan",
        name=name,
        shown=shown,
        sha256=digest,
        subjects=(str(info.text("model_path", required=True)),),
        candidates=tuple(
            _match(entry, top.key(f"matches[{index}]"), shown)
            for index, entry in enumerate(matches)
        ),
        config_inconsistent=_inconsistencies(info),
        model_info=_model_info(info),
    )


def _compare(top: Table, name: str, digest: str, shown: str) -> KitReport:
    """A ``compare`` report: one candidate, its other model ``model_b``
    until a binding names the subject."""
    model_a = str(top.text("model_a", required=True))
    model_b = str(top.text("model_b", required=True))
    scores = top.table("scores", required=True)
    if scores is None:  # required: Table() raised already
        raise not_a_report_error(shown, top.place("scores"))
    interpretation = top.table("interpretation")
    candidate = KitCandidate(
        other=KitModel(model_id=model_b),
        scores=_scores(scores, top.table("signals")),
        mfi_match=scores.text("mfi_match"),
        verification=scores.text("verification"),
        decision=scores.text("provenance_decision"),
        label=None if interpretation is None else interpretation.text("label"),
    )
    return KitReport(
        kind="compare",
        name=name,
        shown=shown,
        sha256=digest,
        subjects=(model_a, model_b),
        candidates=(candidate,),
        config_inconsistent=_inconsistencies(top),
    )


def read_report(raw: bytes, shown: str, *, name: str | None = None) -> KitReport:
    """The report *raw* holds, named *shown* in messages and *name* (default:
    *shown*'s last path part) in the SBOM's provenance. A lone surrogate
    in it is written as text, said once (``text-malformed``).

    Raises:
        pitloom.messages.CodedValueError: *raw* is not JSON, or no JSON
            object (``json-malformed``), or not a kit report's shape
            (``provenance-report-malformed``, naming the first key that is
            missing or of the wrong type).
    """
    digest = hashlib.sha256(raw).hexdigest()
    try:
        data = parse_json(raw)
    # Any ValueError: a JSONDecodeError, bytes that are no UTF-8; a
    # RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        raise CodedValueError(
            JSON_MALFORMED, line=NOT_JSON_LINE, file=shown, use=REPORT_USE, failure=exc
        ) from None
    if not isinstance(data, dict):
        raise CodedValueError(
            JSON_MALFORMED, line=NOT_OBJECT_LINE, file=shown, use=REPORT_USE
        )
    data, lone = text_safe(data)
    shown_name = (PurePath(shown).name or shown) if name is None else name
    top = Table(data, "top level", shown)
    if top.has("model_info") or top.has("matches"):
        report = _scan(top, shown_name, digest, shown)
    elif top.has("model_a") or top.has("model_b"):
        report = _compare(top, shown_name, digest, shown)
    else:
        raise not_a_report_error(shown, top.place(None))
    if lone:  # said of a report read, never before a refusal
        warn_lone_surrogates(log, file=shown)
    return report


def load_report(path: str | os.PathLike[str]) -> KitReport | None:
    """The report in the file *path* (named as given), read up to
    :data:`PROVENANCE_REPORT_CAP`; ``None``, with one ``over-cap``
    ``WARNING:``, when it is larger.

    Raises:
        pitloom.messages.CodedFileNotFoundError: *path* is no regular file
            (``input-not-found``).
        pitloom.messages.CodedValueError: It cannot be read
            (``file-unreadable``), or :func:`read_report` refuses it.
    """
    shown = os.fspath(given_spelling(path))
    if not os.path.isfile(path):  # never raises; a FIFO is no file to wait on
        raise input_not_found(REPORT_KIND, given_spelling(path), at=path)
    try:
        with open(path, "rb") as handle:
            raw = handle.read(PROVENANCE_REPORT_MAX_BYTES + 1)
    except OSError as exc:
        if is_missing_errno(exc):  # gone since the look
            raise input_not_found(REPORT_KIND, given_spelling(path), at=path) from None
        raise file_unreadable_error(exc, file=shown, use=REPORT_USE) from exc
    if len(raw) > PROVENANCE_REPORT_MAX_BYTES:
        warn_over_cap(log, PROVENANCE_REPORT_CAP, shown, "not read", once=True)
        return None
    return read_report(raw, shown)
