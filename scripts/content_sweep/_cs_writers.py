# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The writers of a content fact's provenance (W1 to W9 of the plan) and
which of them the corpus reaches.

A record is attributed to a writer from its field, the words of its
provenance entry and the route of its run (a ``loom-`` run is the loom
library). The words are the ones a writer puts there; when no rule
matches, the record is ``unattributed`` rather than guessed, and a record
with no provenance entry has no writer to tell (``no-entry``). A source
outcome is no content fact: its record is ``source-outcome``.

See also: ``working-docs/design/provenance-taxonomy/wiring-step-2/content-facts.md``
("Who writes a content fact today"), ``_cs_report.py``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import NamedTuple

import _cs_constants as k
from _cs_facts import Fact
from _cs_segments import segments

#: The run-id prefix of the cases that call the loom library.
LOOM_PREFIX = "loom-"
NO_ENTRY = "no-entry"
UNATTRIBUTED = "unattributed"
#: The writer label of a source outcome's record (the model scanner's).
SOURCE_OUTCOME = "source-outcome"

#: Writer to the case that reaches it (``None``: the corpus cannot).
REACHED_BY: dict[str, str | None] = {
    "W1": (
        "model-safetensors-*, model-gguf-*, model-onnx-*, model-pytorch_pt2-*, "
        "model-tflite-*, model-coreml-*"
    ),
    "W2": "model-crfsuite-*",
    "W3": (
        "model-gguf-* (array lengths), model-gguf-array-over-bound "
        "(a bound stops the walk: Evidence: declared)"
    ),
    "W4": "model-keras-*, model-numpy-*",
    "W5": None,
    "W6": "project-lfs-pointer (a pointer file in the package)",
    "W7": "loom-plain (a pointer as dataset and as model)",
    "W8": "loom-plain (over the ceiling), loom-posix (unreadable, unlistable)",
    "W9": None,
}
#: Why the corpus cannot reach a writer.
UNREACHABLE: dict[str, str] = {
    "W5": (
        "needs a Hugging Face Hub: HF_ENDPOINT must be https on an allowed "
        "host, and the tests reach their fake Hub only by patching it in process"
    ),
    "W9": (
        "retired: a tree since step 6 writes no entry for a digest the SBOM "
        "does not hold; an older tree writes one for a PyPI URL"
    ),
}
WRITERS = tuple(REACHED_BY)
#: The writers a full corpus must show with a provenance entry.
DEFAULT_EXPECTED = tuple(w for w in WRITERS if REACHED_BY[w] is not None)


class WriterCount(NamedTuple):
    """Records a side has for a writer, and how many have an entry."""

    records: int
    with_entry: int


def entry_words(fact: Fact) -> dict[str, str]:
    """The words of the provenance entry of *fact*, lower-cased keys
    (``source``, ``method``, ``evidence``, ``reason``, ``field``...): from
    the annotation's JSON object, else from the ``Key: value | Key: value``
    text of either form. Read as words, not searched as text."""
    words: dict[str, str] = {}
    for text in (fact.comment, fact.annotation):
        if text is None:
            continue
        try:
            loaded = json.loads(text)
        except ValueError:
            loaded = None
        if isinstance(loaded, dict):
            words.update({str(key).lower(): str(val) for key, val in loaded.items()})
            continue
        for key, sep, value in segments(text):
            if sep:
                words[key.strip().lower()] = value.strip()
    return words


#: The Hub as the ``source`` of its own count: in a claim (``HUB_API`` of
#: ``pitloom.extract.remote._hub_claims``), and in the old form.
_HUB_SOURCES = ("Hugging Face Hub API", "Hugging Face Hub")
#: Claim-form ``technique`` of a count to its writer (``parameter_count``).
_PARAMETER_TECHNIQUES = {"tensor-element-sum": "W1", "stated-count": "W2"}
#: ``technique`` words of a size a loom run writes (W8).
_LOOM_SIZE_TECHNIQUES = ("file-stat", "byte-count")


def _count_writer(fact: Fact, words: dict[str, str]) -> str | None:
    """W1, W2 (``parameter_count`` summed from tensors or the feature
    count a header states), W5 (the Hub's own count), W3 (an array's
    length) and W4 (an archive's members), each by the ``Method`` (old
    form) or ``Technique`` (claim form) its writer sets."""
    method = words.get("method")
    technique = words.get("technique")
    if fact.field == k.PARAMETER_FIELD:
        if words.get("source") in _HUB_SOURCES:
            return "W5"
        if technique in _PARAMETER_TECHNIQUES:
            return _PARAMETER_TECHNIQUES[technique]
        return {"tensor_element_sum": "W1", "one_weight_per_feature": "W2"}.get(
            method or ""
        )
    if fact.field.endswith(".length") and (
        method == "array_length" or technique in ("element-count", "stated-count")
    ):
        return "W3"
    is_members = fact.field == f"{k.PROPERTIES_PREFIX}archive_member_count"
    counted = method == "member_count" or technique == "element-count"
    return "W4" if is_members and counted else None


def _loom_evidence_writer(fact: Fact, words: dict[str, str]) -> str | None:
    """W8: the loom dataset's evidence on a hash or a size: a hash or a
    size not measured with its reason, or a size taken from ``stat()`` or
    counted from the bytes read."""
    if words.get("reason") and "not_measured" in (
        words.get("evidence"),
        words.get("basis", "").replace("-", "_"),
    ):
        return "W8"
    if fact.kind != k.SIZE:
        return None
    if words.get("evidence") == "measured_stat":
        return "W8"
    return "W8" if words.get("technique") in _LOOM_SIZE_TECHNIQUES else None


def _digest_writer(words: dict[str, str]) -> str | None:
    """W9 on ``sha256`` or ``sha256_declared``: a value with a known
    evidence (old form) or a measured or detected basis (claim form)."""
    known = words.get("evidence") in ("measured_read", "declared") or (
        words.get("basis") in ("measured", "detected")
    )
    return "W9" if known and "value" in words else None


def _hash_or_size_writer(fact: Fact, words: dict[str, str]) -> str | None:
    loom = fact.run.startswith(LOOM_PREFIX)
    if words.get("method") == "lfs_pointer" or words.get("technique") == "pointer-oid":
        return "W7" if loom else "W6"
    if fact.field in k.PROV_OWN_DIGEST_KEYS:
        return _digest_writer(words)
    return _loom_evidence_writer(fact, words) if loom else None


def writer_of(fact: Fact) -> str:
    """The writer of *fact*: ``W1`` to ``W9``, ``no-entry`` for a record
    with no provenance entry, ``unattributed`` when no rule matches. Each
    rule reads the words its writer sets (see the page of the sweep); a
    source outcome's record is ``source-outcome``."""
    if fact.kind == k.OUTCOME:
        return SOURCE_OUTCOME
    if fact.annotation is None and fact.comment is None:
        return NO_ENTRY
    words = entry_words(fact)
    found = (
        _count_writer(fact, words)
        if fact.kind == k.COUNT
        else _hash_or_size_writer(fact, words)
    )
    return found or UNATTRIBUTED


def writer_counts(facts: Iterable[Fact]) -> dict[str, WriterCount]:
    """:class:`WriterCount` for each of :data:`WRITERS`, ``no-entry``,
    ``unattributed`` and ``source-outcome`` (zero when a side has none)."""
    every = list(facts)
    seen = Counter(writer_of(f) for f in every)
    entry = Counter(
        writer_of(f) for f in every if f.annotation is not None or f.comment is not None
    )
    names = (*WRITERS, NO_ENTRY, UNATTRIBUTED, SOURCE_OUTCOME)
    return {n: WriterCount(seen[n], entry[n]) for n in names}


def missing_writers(
    counts: Mapping[str, WriterCount], expected: Iterable[str]
) -> list[str]:
    """The writers of *expected* with no record that has a provenance
    entry on the side of *counts*."""
    return [w for w in expected if counts.get(w, WriterCount(0, 0)).with_entry == 0]
