# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A key a model file holds becomes a claim's field and location: with a
line feed, a pipe, a control character and a lone surrogate in it, every
model entry stays a claim (one comment line, a record in ``field``), the
SBOM is valid and the same bytes on every run.

See also: tests/assemble/test_provenance_comment_escape.py (a forged
entry in either comment form), tests/core/test_untrusted_text.py.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.creation import CreationMetadata
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform  # model files written and read

#: A line feed, a pipe, an escape (a control character) and a lone
#: surrogate, which ``json.loads`` accepts from ``"\\ud800"``.
_KEY = "a|b\nc\x1bd\ud800e"
_FIXED = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")


def _keras(path: Path) -> Path:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        # ZipInfo, not a name: writestr(name) stamps the clock, so two
        # files made a second apart would differ.
        meta = zipfile.ZipInfo("metadata.json", date_time=(2026, 1, 1, 0, 0, 0))
        zf.writestr(meta, json.dumps({"keras_version": "3.0.0"}))
        config = {"class_name": "Sequential", "config": {_KEY: "v"}}
        info = zipfile.ZipInfo("config.json", date_time=(2026, 1, 1, 0, 0, 0))
        zf.writestr(info, json.dumps(config))
    path.write_bytes(buf.getvalue())
    return path


def _model(sbom: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The model element of *sbom* and its fields statement."""
    graph = json.loads(sbom)["@graph"]
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    (statement,) = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation"
        and e["subject"] == model["spdxId"]
        and '"kind":"fields"' in e["statement"]
    ]
    return model, statement


def test_a_hostile_key_keeps_every_entry_a_claim(tmp_path: Path) -> None:
    path = _keras(tmp_path / "m.keras")
    sbom = generate_model_sbom(path, creation_metadata=_FIXED)
    model, statement = _model(sbom)
    assert "legacy" not in statement
    (hostile,) = [k for k in statement["field"] if k.startswith("hyperparameter.")]
    location = statement["field"][hostile]["location"]
    # The control and the surrogate as escapes; the line feed as itself in
    # the record (JSON escapes it). KNOWN DEFECT, inventory item S8 of
    # wiring step 9: the pipe is written "/", so the pointer names the
    # nested key a -> b, another address, until the lossless pipe (Q13).
    known_defect_s8 = "config.json#/config/a/b\nc\\u001bd\\ud800e"
    assert location == known_defect_s8
    assert not any("\ud800" <= ch <= "\udfff" or ch == "\x1b" for ch in location)
    (line,) = model["comment"].split("\n")
    assert line.startswith("Metadata provenance/2: ")
    entries = line.removeprefix("Metadata provenance/2: ").split("; ")
    assert len(entries) == len(statement["field"])
    for entry in entries:
        _, _, text = entry.partition(": ")
        assert not cm.parse_claim_string(text, field="").problems, entry
    assert "Location: config.json#/config/a/b\\u000ac\\u001bd\\ud800e |" in line
    out = tmp_path / "sbom.json"
    out.write_text(sbom, encoding="utf-8")
    assert_spdx3_valid(out)


def test_the_claims_are_the_same_bytes_on_every_run(tmp_path: Path) -> None:
    """Two runs, the model file in two folders: one SBOM."""
    runs = []
    for folder in (tmp_path / "a", tmp_path / "bb"):
        folder.mkdir()
        path = _keras(folder / "m.keras")
        runs.append(generate_model_sbom(path, creation_metadata=_FIXED))
    assert runs[0] == runs[1]
    assert len(_model(runs[0])[1]["field"]) > 1
