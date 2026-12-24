# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The value of a ``code`` or ``model_key`` parameter is masked in every
URL, name, version and id Pitloom states, on every surface, and free text is
stated as written with a warning (owner ruling, 2026-12-22).

See also: tests/test_credential_surfaces.py (the surfaces),
tests/core/test_unkept_params.py (the reading) and
tests/export/test_spdx3_credentials_mask.py (the exporter's step).
"""

from __future__ import annotations

import json
import re
import sys
import tarfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core.unkept_params import mask_unkept
from tests._author_routes import isolate, write_wheel
from tests.extract.ai_model.gguf_builders import gguf_file, text_kv
from tests.test_credential_surfaces import SURFACES

pytestmark = pytest.mark.platform  # files written and read

_URL = "https://e.example/h?code=SECRETA;SECRETB&MODELKEY=SECRETC&model+key=SECRETD"
_MASKED = "https://e.example/h?code=***&MODELKEY=***&model+key=***"
_PROJECT = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    "[project]\nname = 'testpkg'\nversion = '0.1.0'\n"
)
_INFO = "[credentials-unsafe/masked]"
_WARNING = "[credentials-unsafe]"


def _run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert main() == 0


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    return graph


def _dangling(graph: list[dict[str, Any]]) -> set[str]:
    """Each id of *graph*'s document a string names and no element has."""
    text = json.dumps(graph)
    ids = {e.get("spdxId") for e in graph}
    namespace = next(e["spdxId"] for e in graph if e["type"] == "SpdxDocument")
    named = re.findall(rf'"({re.escape(namespace)}[^"\\]*)"', text)
    assert len(named) > 5
    return set(named) - ids


@pytest.mark.parametrize("surface", sorted(SURFACES))
def test_every_surface_states_the_value_masked(
    surface: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    written = SURFACES[surface](tmp_path, monkeypatch, _URL, [], False)
    seen = capsys.readouterr()
    assert _MASKED in (written or seen.out)
    assert "SECRET" not in written + seen.out + seen.err


_TITLE = "?Model Key=SECRET"


def _model(folder: Path) -> None:
    """A GGUF file with a value in each kind of field, as ``gguf-py``
    writes one, beside a card."""
    pairs = [
        text_kv("general.name", f"acme/model{_TITLE}"),
        text_kv("general.architecture", "llama"),
        text_kv("general.version", f"1.0{_TITLE}"),
        text_kv("general.organization", f"acme/org{_TITLE}"),
        text_kv("general.url", f"https://h.example/m{_TITLE}"),
        text_kv("general.base_model.0.name", f"Base{_TITLE}"),
        text_kv("general.base_model.0.version", f"v2{_TITLE}"),
        text_kv("general.base_model.0.organization", f"Acme{_TITLE}"),
        text_kv("general.base_model.0.repo_url", f"https://h.example/b{_TITLE}"),
        text_kv("general.description", "A CLI; code = parser. The rest."),
    ]
    (folder / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    datasets = ["https://e.example/d?code=SECRET", "org/d?modelkey=SECRET"]
    front = {"datasets": datasets, "base_model": ["org/b?code=SECRET"]}
    (folder / "README.md").write_text(f"---\n{json.dumps(front)}\n---\n", "utf-8")


@pytest.mark.parametrize("enrich", [[], ["--enrich"]], ids=["model", "enrich"])
def test_a_model_s_values_and_the_ids_made_of_them_agree(
    enrich: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    _model(tmp_path)
    _run(monkeypatch, "model", "m.gguf", *enrich, "-o", "o.json")
    text = (tmp_path / "o.json").read_text("utf-8")
    seen = capsys.readouterr()
    assert "SECRET" not in text + seen.out + seen.err
    graph = _graph(tmp_path / "o.json")
    assert not _dangling(graph)
    model = next(e for e in graph if e.get("name") == "acme/model?Model Key=***")
    assert "#AIPackage-acme%2Fmodel%3FModel%20Key=***-1" in model["spdxId"]
    assert model["software_packageVersion"] == "1.0?Model Key=***"
    assert '\\"general.name\\":\\"acme/model?Model Key=***\\"' in text
    assert "https://h.example/b?Model Key=***" in text
    assert text.count("A CLI; code = parser. The rest.") == 2
    assert ("org/d?modelkey=***" in text) is bool(enrich)
    assert "URL=acme/model?Model Key=***: " in seen.err and _INFO in seen.err
    assert _WARNING not in seen.err


def test_a_run_over_a_masked_sbom_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exported, read back by ``merge`` and exported again: the same
    elements, ids and values."""
    isolate(tmp_path, monkeypatch)
    _model(tmp_path)
    fragments = tmp_path / "f"
    fragments.mkdir()
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    out = str(fragments / "a.json")
    _run(monkeypatch, "model", "m.gguf", "--enrich", "-o", out)
    _run(monkeypatch, "merge", str(fragments), "-o", "o.json")
    before = {e["spdxId"]: e for e in _graph(fragments / "a.json") if "spdxId" in e}
    after = {e["spdxId"]: e for e in _graph(tmp_path / "o.json") if "spdxId" in e}
    kept = [i for i in before if "Package" in i or "#Agent-" in i]
    assert len(kept) == 5
    for spdx_id in kept:
        assert before[spdx_id].get("name") == after[spdx_id].get("name")
        assert before[spdx_id].get("externalRef") == after[spdx_id].get("externalRef")


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_a_distribution_s_urls_are_stated_masked_and_its_text_as_written(
    kind: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    summary = "A CLI; code = parser, see https://e.example/s?code=SECRETS now"
    metadata = (
        "Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
        f"Summary: {summary}\nHome-page: {_URL}\n"
        "Project-URL: Source, https://e.example/s?code=SECRETS\n"
    )
    if kind == "wheel":
        target = write_wheel(tmp_path, metadata)
    else:
        root = tmp_path / "demo-1.0"
        root.mkdir()
        (root / "PKG-INFO").write_text(metadata, "utf-8")
        (root / "pyproject.toml").write_text(
            '[project]\nname = "demo"\nversion = "1.0"\n'
            f'description = "{summary}"\n[project.urls]\nHomepage = "{_URL}"\n'
            'Source = "https://e.example/s?code=SECRETS"\n',
            "utf-8",
        )
        target = tmp_path / "demo-1.0.tar.gz"
        with tarfile.open(target, "w:gz") as archive:
            archive.add(root, "demo-1.0")
    out = tmp_path / "o.json"
    _run(monkeypatch, "generate", str(target), "-o", str(out), "--offline")
    text, err = out.read_text("utf-8"), capsys.readouterr().err
    assert summary in text
    assert _MASKED in text or kind == "sdist"  # which states one URL only
    assert "https://e.example/s?code=***" in text
    assert "SECRET" not in text.replace(summary, "") + err
    said = [line for line in err.splitlines() if "e.example/s?code=***" in line]
    assert len(said) == 1 and said[0].startswith("WARNING: ")
    assert said[0].endswith(_WARNING)


def test_a_merged_id_is_stated_as_given_and_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An id Pitloom did not mint keeps its value, so no reference to it
    dangles and two that differ by it stay two; its name is masked."""
    isolate(tmp_path, monkeypatch)
    ids = [f"https://f.example/p?code=GIVEN{n}" for n in "AB"]
    info = {"type": "CreationInfo", "@id": "_:c", "specVersion": "3.0.1"}
    info |= {"created": "2026-01-01T00:00:00Z"}
    agent = "https://f.example/agent"
    graph: list[dict[str, Any]] = [
        {**info, "createdBy": [agent]},
        {"type": "Person", "spdxId": agent, "name": "P", "creationInfo": "_:c"},
        *(
            {
                "type": "software_Package",
                "spdxId": spdx_id,
                "name": f"n{spdx_id[-1]}?code=SECRET",
                "creationInfo": "_:c",
            }
            for spdx_id in ids
        ),
        {
            "type": "Relationship",
            "spdxId": "https://f.example/r",
            "from": ids[0],
            "to": [ids[1]],
            "relationshipType": "contains",
            "creationInfo": "_:c",
        },
    ]
    context = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
    (tmp_path / "f").mkdir()
    (tmp_path / "f" / "a.json").write_text(
        json.dumps({"@context": context, "@graph": graph}), "utf-8"
    )
    _run(monkeypatch, "merge", "f", "-o", "o.json")
    err = capsys.readouterr().err
    found = {e.get("spdxId"): e for e in _graph(tmp_path / "o.json")}
    assert [found[i]["name"] for i in ids] == ["nA?code=***", "nB?code=***"]
    relation = found["https://f.example/r"]
    assert (relation["from"], relation["to"]) == (ids[0], [ids[1]])
    assert err.count("f.example/p?code=***") == 1 == err.count(_WARNING)
    assert "GIVEN" not in err and "SECRET" not in err


def test_a_file_s_path_is_stated_as_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    (tmp_path / "pyproject.toml").write_text(_PROJECT, "utf-8")
    package = tmp_path / "testpkg"
    package.mkdir()
    for name in ("__init__.py", "q;code=1.py", "r;model_key=2.txt"):
        (package / name).write_bytes(b"")
    text = generate_project_sbom(tmp_path, offline=True)
    names = {
        e["name"]
        for e in json.loads(text)["@graph"]
        if e.get("type") == "software_File"
    }
    assert {"testpkg/q;code=1.py", "testpkg/r;model_key=2.txt"} <= names


def test_the_comment_form_states_a_value_masked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A provenance comment line (``format = "comment"``) masks alike."""
    isolate(tmp_path, monkeypatch)
    (tmp_path / "pyproject.toml").write_text(
        f"{_PROJECT}[tool.pitloom.provenance]\nformat = 'comment'\n",
        "utf-8",
    )
    (tmp_path / "testpkg").mkdir()
    (tmp_path / "testpkg" / "__init__.py").write_bytes(b"")
    _model(tmp_path / "testpkg")
    text = generate_project_sbom(tmp_path, offline=True)
    assert "Metadata provenance" in text and "acme/model?Model Key=***" in text
    assert "SECRET" not in text and mask_unkept("a?code=S") not in text


@pytest.mark.parametrize("raw", [False, True], ids=["masked", "raw"])
def test_a_fragment_read_back_meets_the_elements_it_was_made_of(
    raw: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A project merging the SBOM of its own model: masked in the fragment,
    or as an earlier Pitloom stated it (*raw*), raw in memory, one element
    each and no conflict of a value said."""
    isolate(tmp_path, monkeypatch)
    package = tmp_path / "testpkg"
    package.mkdir()
    (package / "__init__.py").write_bytes(b"")
    _model(package)
    (tmp_path / "pyproject.toml").write_text(
        f"{_PROJECT}[tool.pitloom.fragment]\nfiles = ['a.json']\n", "utf-8"
    )
    model = str(package / "m.gguf")
    _run(monkeypatch, "model", model, "--enrich", "-o", "a.json")
    if raw:
        graph = _graph(tmp_path / "a.json")
        for element in graph:
            for key in ("name", "software_packageVersion"):
                if "***" in element.get(key, ""):
                    element[key] = element[key].replace("***", "SECRET")
        text = json.loads((tmp_path / "a.json").read_text("utf-8"))
        text["@graph"] = graph
        (tmp_path / "a.json").write_text(json.dumps(text), "utf-8")
    capsys.readouterr()
    _run(monkeypatch, "generate", ".", "-o", "o.json", "--offline")
    err = capsys.readouterr().err
    # The runs differ in settings (--enrich): the one conflict to say.
    assert err.count("[fragment-conflict/run-record]") == err.count("conflict") == 1
    assert "SECRET" not in err
    graph = _graph(tmp_path / "o.json")
    names = [e.get("name") for e in graph if e["type"] in ("Agent", "ai_AIPackage")]
    assert names.count("acme/org?Model Key=***") == 1
    assert names.count("acme/model?Model Key=***") == 1
    assert names.count("org/b?code=***") == 1
    assert not _dangling(graph)
