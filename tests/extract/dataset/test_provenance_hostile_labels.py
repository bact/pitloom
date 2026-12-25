# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A hostile source label must not forge a provenance segment.

``read_croissant(label=...)`` and ``read_dataset_card(label=...)`` write the label into
every provenance string; a ``|`` in it would otherwise add an ``Evidence:``
or ``Source:`` segment that a merge acts on.

See also: tests/core/test_provenance_builders.py (the builders),
tests/extract/dataset/test_card.py, tests/extract/dataset/test_croissant.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core.provenance import parse_provenance_value
from pitloom.extract.dataset import read_croissant, read_dataset_card

FIXTURES = Path(__file__).parent.parent.parent / "fixtures" / "croissant"
BENIGN = "lab"
RLO = chr(0x202E)  # right-to-left override

#: label -> the label as the provenance writes it.
HOSTILE = {
    "pipe": (
        "a | Evidence: not_measured | Reason: over-cap",
        "a \\u007c Evidence: not_measured \\u007c Reason: over-cap",
    ),
    "semicolon": ("a; Field: b", "a; Field: b"),
    "newline": ("a\n| Field: b", "a\\u000a\\u007c Field: b"),
    "bidi": (f"a{RLO}b", "a\\u202eb"),
}


def _croissant(_tmp: Path, label: str) -> dict[str, str]:
    return read_croissant(FIXTURES / "full.json", label=label).provenance


def _card(tmp: Path, label: str) -> dict[str, str]:
    directory = tmp / "card"
    directory.mkdir(exist_ok=True)
    (directory / "README.md").write_bytes(
        b"---\nlicense:\n- mit\n- apache-2.0\npretty_name: Corpus\n"
        b"version: '1.0'\ntags:\n- nlp\n---\n"
    )
    meta = read_dataset_card(directory, label=label)
    assert meta is not None
    return meta.provenance


def _other_card(tmp: Path, label: str) -> dict[str, str]:
    directory = tmp / "other"
    directory.mkdir(exist_ok=True)
    (directory / "README.md").write_bytes(
        b"---\nlicense: other\nlicense_name: Custom\nlicense_link: u\n---\n"
    )
    meta = read_dataset_card(directory, label=label)
    assert meta is not None
    return meta.provenance


READERS = {
    "croissant": _croissant,
    "card": _card,
    "licence-other": _other_card,
}


@pytest.mark.parametrize("hostile", HOSTILE, ids=list(HOSTILE))
@pytest.mark.parametrize("reader", READERS, ids=list(READERS))
def test_hostile_label_keeps_provenance_shape(
    tmp_path: Path, reader: str, hostile: str
) -> None:
    """Every field's provenance parses to the keys of the benign run, and
    equals it with the label written escaped."""
    label, safe = HOSTILE[hostile]
    run = READERS[reader]
    benign = run(tmp_path, BENIGN)
    forged = run(tmp_path, label)
    assert len(benign) >= 1
    assert forged.keys() == benign.keys()
    suffix = "/README.md" if reader != "croissant" else ""
    for field, value in benign.items():
        # Guard against a vacuous pass: the benign value names the label.
        assert f"Source: {BENIGN}{suffix}" in value
        assert set(parse_provenance_value(forged[field])) == set(
            parse_provenance_value(value)
        )
        assert forged[field] == value.replace(BENIGN, safe, 1)
