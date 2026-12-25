# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A copy of a conflict record's value that is cut, normalised, encoded or
part of a longer text is masked too, and the text around it stays.

See also: tests/test_credential_surfaces_conflicts.py (the routes),
tests/export/test_spdx3_credentials_conflicts_pieces.py (the exporter).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from tests._author_routes import isolate
from tests._spdx3_validate import assert_spdx3_valid
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv
from tests.test_credential_surfaces_conflicts import _run

pytestmark = pytest.mark.platform  # files written and read

_SECRET = "Zq7SECRET"
_URL = f"https://user:{_SECRET}@h.example/x"
_MASKED = "https://***:***@h.example/x"


def _setup(tmp: Path, cfg: str, py: str) -> list[str]:
    (tmp / "pyproject.toml").write_text(
        '[build-system]\nrequires=["setuptools"]\n'
        'build-backend="setuptools.build_meta"\n',
        "utf-8",
    )
    (tmp / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nversion = 1.0\n{cfg}\n", "utf-8"
    )
    (tmp / "setup.py").write_text(
        f"from setuptools import setup\nsetup({py})\n", "utf-8"
    )
    return ["project", "."]


def _model(tmp: Path, in_file: str, in_card: str) -> list[str]:
    pairs = [
        text_kv("general.architecture", "llama"),
        text_kv("general.name", "m"),
        text_kv("general.base_model.0.repo_url", in_file),
        kv(b"general.base_model.count", UINT32, (1).to_bytes(4, "little")),
    ]
    (tmp / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    (tmp / "README.md").write_text(
        f"---\n{json.dumps({'base_model': [in_card]})}\n---\n", "utf-8"
    )
    return ["model", "m.gguf", "--enrich"]


_TERMS = f"See {_URL} for terms\nAll rights reserved."
_PROSE = f"see {_URL}?code=1 for more; the rest stays"
_CARD = f"https://user:{_SECRET}2@h.example/c/d"

#: Each case: the inputs, and texts the SBOM must state.
_CASES: dict[str, tuple[Callable[[Path], list[str]], list[str]]] = {
    "licence-first-line": (
        lambda d: _setup(d, "license = Internal", f"license={_TERMS!r}"),
        [f"See {_MASKED} for terms", "All rights reserved."],
    ),
    "prose-after-code": (
        lambda d: _setup(d, f"description = {_PROSE}", "description='kept'"),
        [f"see {_MASKED}?code=*** for more; the rest stays"],
    ),
    "password-with-space": (
        lambda d: _setup(
            d,
            "url = https://k.example/",
            f"url='https://h.example/x?password=a b{_SECRET}'",
        ),
        ["https://h.example/x?password=***", "https://k.example/"],
    ),
    "second-secret-name": (
        lambda d: _setup(
            d,
            "url = https://k.example/",
            f"url='https://h.example/x?token=1&Access Token={_SECRET}'",
        ),
        ["?token=***&Access Token=***"],
    ),
    "version-in-purl": (
        lambda d: _setup(d, "", f"version='1.0+{_URL}'"),
        ["pkg:pypi/demo@1.0"],
    ),
    "base-model-slash": (
        lambda d: _model(d, _URL + "/", _CARD + "/"),
        ["https://***:***@h.example/x"],
    ),
    "base-model-control": (
        lambda d: _model(d, _URL + "\x07q", _CARD + "\u200bq"),
        ["https://***:***@h.example/x"],
    ),
}


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize("case", sorted(_CASES))
def test_no_copy_states_the_credential(
    case: str,
    detail: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    make, stated = _CASES[case]
    argv = make(tmp_path)
    (tmp_path / "c.toml").write_text(
        f'[tool.pitloom.provenance]\ndetail = "{detail}"\n', "utf-8"
    )
    assert _run(monkeypatch, *argv, "--config", "c.toml", "-o", "o.json") == 0
    text = (tmp_path / "o.json").read_text("utf-8")
    seen = capsys.readouterr()
    assert _SECRET not in text
    said = (seen.out + seen.err).splitlines()
    if case == "second-secret-name":
        # A message masker reads no name with a space: the conflict's own
        # warning is outside this step, which masks the SBOM.
        said = [line for line in said if "[metadata-conflict]" not in line]
    assert _SECRET not in "\n".join(said)
    graph = json.loads(text)["@graph"]
    strings = json.dumps(graph, ensure_ascii=False)
    for part in stated:
        assert part in strings
    assert_spdx3_valid(tmp_path / "o.json")


def test_a_header_name_in_a_description_leaves_other_words(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    isolate(tmp_path, monkeypatch)
    said = "Handles the X-Api-Key: requests header"
    argv = _setup(
        tmp_path,
        "description = the requests library\n[options]\ninstall_requires = requests",
        f"description={said!r}",
    )
    assert _run(monkeypatch, *argv, "-o", "o.json") == 0
    graph = json.loads((tmp_path / "o.json").read_text("utf-8"))["@graph"]
    packages = [e["name"] for e in graph if e["type"] == "software_Package"]
    assert sorted(set(packages)) == ["demo", "requests"]
    assert any(e.get("relationshipType") == "dependsOn" for e in graph)
    records = [
        json.loads(e["statement"])
        for e in graph
        if e.get("contentType") == "application/json"
    ]
    description = next(r for r in records if r.get("field") == "description")
    assert "Handles the X-Api-Key: *** header" in json.dumps(description)
    held = description["candidate"]
    assert all({"source", "status", "value"} <= set(c) for c in held)
    assert_spdx3_valid(tmp_path / "o.json")


@pytest.mark.parametrize(
    "word, stays", [("requests", True), ("Zq7SECRET9x", False)], ids=["word", "random"]
)
def test_a_header_token_elsewhere_is_masked_only_when_random(
    word: str,
    stays: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    isolate(tmp_path, monkeypatch)
    terms = f"Authorization: Bearer {word}\nThe key {word} is above."
    argv = _setup(tmp_path, "license = Internal", f"version='1.0', license={terms!r}")
    (tmp_path / "setup.cfg").write_text(
        "[metadata]\nname = demo\nversion = 1.0\nlicense = Internal\n"
        "[options]\ninstall_requires = requests\n",
        "utf-8",
    )
    assert _run(monkeypatch, *argv, "-o", "o.json") == 0
    graph = json.loads((tmp_path / "o.json").read_text("utf-8"))["@graph"]
    assert "requests" in {e.get("name") for e in graph}
    text = next(
        e["simplelicensing_licenseText"]
        for e in graph
        if "simplelicensing_licenseText" in e
    )
    shown = word if stays else "***"
    assert text == f"Authorization: Bearer ***\nThe key {shown} is above."
    assert stays or word not in (tmp_path / "o.json").read_text("utf-8")
    assert_spdx3_valid(tmp_path / "o.json")
