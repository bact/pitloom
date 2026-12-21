# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shapes of each writer's records that the corpus is expected to
reach, and the guard that fails a sweep which no longer reaches one.

A shape is how a writer's entry differs from its other entries: the
reason a hash was not measured (``W8:not_measured/over-cap``), a count
declared and not measured (``W3:declared``), a size taken from the file
system (``W8:measured_stat``). Which shapes are expected is computed from
the cases planned on this platform (:data:`EXPECTED`), so that a platform
that cannot run a case (:func:`_cs_corpus.skipped_cases`) expects less,
openly, and one that can must show every shape. The expected shapes are in
the old words (the base side); an entry in the claim form is named from its
``Technique`` (``W1:tensor-element-sum``) and :data:`CLAIM_NAMES` maps an old
name to its new one, so a renamed shape is not reported lost.

See also: ``_cs_writers.py`` (the writers), ``__main__.py``.
"""

from __future__ import annotations

import fnmatch
from collections.abc import Iterable

from _cs_facts import Fact
from _cs_writers import entry_words, writer_of

__all__ = [
    "CLAIM_NAMES",
    "EXPECTED",
    "expected_shapes",
    "lost_shapes",
    "missing_shapes",
    "shape_of",
    "shapes_of",
    "uncovered_shapes",
]

#: ``(case id pattern, case id pattern excluded, shapes it reaches)``.
EXPECTED: tuple[tuple[str, str | None, tuple[str, ...]], ...] = (
    ("model-safetensors-*", None, ("W1:tensor_element_sum",)),
    ("model-tflite-*", None, ("W1:tensor_element_sum",)),
    ("model-coreml-*", None, ("W1:tensor_element_sum",)),
    ("model-crfsuite-*", None, ("W2:one_weight_per_feature",)),
    ("model-gguf-*", "model-gguf-array-over-bound", ("W3:measured",)),
    ("model-gguf-array-over-bound", None, ("W3:declared",)),
    ("model-keras-*", None, ("W4:member_count",)),
    ("project-lfs-pointer", None, ("W6:lfs_pointer",)),
    (
        "loom-plain",
        None,
        (
            "W7:lfs_pointer",
            "W8:measured_stat",
            "W8:not_measured/over-cap",
        ),
    ),
    (
        "loom-posix",
        None,
        ("W8:not_measured/file-unreadable", "W8:not_measured/dir-unlistable"),
    ),
    # The cases of --network (``_cs_network``): planned only with the flag.
    ("network-hub-*", None, ("W5:tensor_element_sum",)),
    ("network-pypi-*", None, ("W9:measured_read", "W9:declared")),
)


#: A shape the base names in the old words, to the head's name for it in the
#: claim form (any one of the names: ``over-cap`` was split in two reasons).
CLAIM_NAMES: dict[str, tuple[str, ...]] = {
    "W1:tensor_element_sum": ("W1:tensor-element-sum",),
    "W2:one_weight_per_feature": ("W2:stated-count",),
    "W3:declared": ("W3:stated-count",),
    "W4:member_count": ("W4:element-count",),
    "W5:tensor_element_sum": ("W5:detected",),
    "W6:lfs_pointer": ("W6:pointer-oid",),
    "W7:lfs_pointer": ("W7:pointer-oid",),
    "W8:not_measured/over-cap": (
        "W8:not-measured/over-dataset-hash-size",
        "W8:not-measured/over-size-number-limit",
    ),
    "W8:measured_stat": ("W8:file-stat",),
    "W8:not_measured/file-unreadable": ("W8:not-measured/file-unreadable",),
    "W8:not_measured/dir-unlistable": ("W8:not-measured/dir-unlistable",),
    "W9:measured_read": ("W9:content-hash",),
    "W9:declared": ("W9:detected",),
}


def _claim_shape(writer: str, words: dict[str, str]) -> str:
    """The shape of a claim-form entry (it has a ``technique``)."""
    technique = words.get("technique", "")
    basis = words.get("basis", "")
    if writer == "W3":
        return "measured" if basis == "measured" else technique
    if writer == "W5":
        return basis or technique
    if writer == "W8" and basis == "not-measured":
        return f"not-measured/{words.get('reason', '')}"
    if writer == "W9" and technique != "content-hash":
        return basis or technique
    return technique


def shape_of(fact: Fact) -> str | None:
    """The shape of *fact*: ``<writer>:<shape>``, or ``None`` for a record
    with no writer (no entry, or ``unattributed``)."""
    writer = writer_of(fact)
    if not writer.startswith("W"):
        return None
    words = entry_words(fact)
    if "technique" in words or "basis" in words:
        return f"{writer}:{_claim_shape(writer, words) or 'entry'}"
    evidence = words.get("evidence", "")
    if writer == "W3":
        shape = "declared" if evidence == "declared" else "measured"
    elif writer == "W8":
        shape = (
            f"not_measured/{words.get('reason', '')}"
            if evidence == "not_measured"
            else evidence
        )
    else:
        shape = words.get("method") or evidence or "entry"
        if writer in ("W6", "W7"):
            shape = "lfs_pointer"
    return f"{writer}:{shape}"


def shapes_of(facts: Iterable[Fact]) -> set[str]:
    """Every shape the *facts* have."""
    return {shape for fact in facts if (shape := shape_of(fact)) is not None}


def _provided(case_ids: Iterable[str]) -> set[str]:
    ids = list(case_ids)
    return {
        shape
        for pattern, excluded, shapes in EXPECTED
        for shape in shapes
        if any(
            fnmatch.fnmatchcase(case, pattern)
            and not (excluded and fnmatch.fnmatchcase(case, excluded))
            for case in ids
        )
    }


def expected_shapes(case_ids: Iterable[str], writers: Iterable[str]) -> list[str]:
    """The shapes of *writers* the planned cases *case_ids* reach, sorted."""
    wanted = set(writers)
    return sorted(s for s in _provided(case_ids) if s.split(":")[0] in wanted)


def uncovered_shapes(
    planned: Iterable[str], skipped: Iterable[str], writers: Iterable[str]
) -> list[str]:
    """The shapes of *writers* that only the *skipped* cases reach (so the
    planned ones do not): what this platform leaves uncovered, sorted."""
    left = set(expected_shapes(skipped, writers)) - set(
        expected_shapes(planned, writers)
    )
    return sorted(left)


def _present(shape: str, have: set[str]) -> bool:
    """Whether *shape* or a claim-form name of it is in *have*."""
    return shape in have or any(n in have for n in CLAIM_NAMES.get(shape, ()))


def missing_shapes(facts: Iterable[Fact], expected: Iterable[str]) -> list[str]:
    """The shapes of *expected* that none of the *facts* has, under its old
    name or its claim-form name (:data:`CLAIM_NAMES`)."""
    have = shapes_of(facts)
    return [shape for shape in expected if not _present(shape, have)]


def lost_shapes(
    base: Iterable[Fact], head: Iterable[Fact]
) -> tuple[list[str], list[str]]:
    """What the base side has and the head side has not: the shapes, and
    the writers with no shape left (both sorted)."""
    before, after = shapes_of(base), shapes_of(head)
    lost = sorted(s for s in before - after if not _present(s, after))
    writers = sorted(
        {s.split(":")[0] for s in before} - {s.split(":")[0] for s in after}
    )
    return lost, writers
