# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A credential in a value a conflict record holds is written masked, on each
route that writes one: nowhere in the SBOM or on stderr (owner ruling,
2026-12-24).

See also: tests/export/test_spdx3_credentials_conflicts.py (the exporter's
step) and tests/test_credential_surfaces.py (every other value).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core.config import PitloomConfig
from tests._author_routes import isolate
from tests.assemble.conftest import _make_sdist
from tests.cli.shared import FRAGMENT_FIXTURE
from tests.extract.ai_model.gguf_builders import UINT32, gguf_file, kv, text_kv

pytestmark = pytest.mark.platform  # files written and read

_SECRET = "Zq7SECRET"
_URL = f"https://user:{_SECRET}@h.example/x"
_MASKED = "https://***:***@h.example/x"
_WARNED = "[credentials-unsafe/conflict-masked]"
_CARD = f"https://user:{_SECRET}2@h.example/c/d"


def _setuptools(tmp: Path) -> list[str]:
    """``setup.py`` overrides ``setup.cfg``'s URL and description."""
    (tmp / "pyproject.toml").write_text(
        '[build-system]\nrequires=["setuptools"]\n'
        'build-backend="setuptools.build_meta"\n',
        "utf-8",
    )
    (tmp / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nversion = 1.0\nurl = {_URL}\n"
        f"description = see {_URL} now\n",
        "utf-8",
    )
    (tmp / "setup.py").write_text(
        "from setuptools import setup\n"
        'setup(url="https://kept.example/", description="kept")\n',
        "utf-8",
    )
    return ["project", "."]


def _setuptools_licence(tmp: Path) -> list[str]:
    """Two statements of the licence: ``setup.py``'s stands."""
    _setuptools(tmp)
    (tmp / "setup.cfg").write_text(
        f"[metadata]\nname = demo\nversion = 1.0\nlicense = see {_URL}\n", "utf-8"
    )
    (tmp / "setup.py").write_text(
        f'from setuptools import setup\nsetup(license="see {_CARD}")\n', "utf-8"
    )
    return ["project", "."]


def _sdist(tmp: Path) -> list[str]:
    """An sdist whose ``PKG-INFO`` and ``pyproject.toml`` differ."""
    header = f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\nLicense: see {_URL}\n"
    path = _make_sdist(
        tmp,
        f'license = {{text = "see {_CARD}"}}\n',
        members={"PKG-INFO": header.encode()},
    )
    return ["generate", str(path)]


def _installed(tmp: Path) -> list[str]:
    """A tree and its in-tree ``.egg-info`` differ."""
    (tmp / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f'license = {{text = "see {_URL}"}}\n',
        "utf-8",
    )
    (tmp / "demo.egg-info").mkdir()
    (tmp / "demo.egg-info" / "PKG-INFO").write_text(
        f"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\nLicense: see {_CARD}\n",
        "utf-8",
    )
    return ["project", "."]


def _model(tmp: Path) -> list[str]:
    """A model file and its card name different base models."""
    pairs = [
        text_kv("general.architecture", "llama"),
        text_kv("general.name", "m"),
        text_kv("general.base_model.0.repo_url", _URL),
        kv(b"general.base_model.count", UINT32, (1).to_bytes(4, "little")),
    ]
    (tmp / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    (tmp / "README.md").write_text(
        f"---\n{json.dumps({'base_model': [_CARD]})}\n---\n", "utf-8"
    )
    return ["model", "m.gguf", "--enrich"]


def _model_relation(tmp: Path) -> list[str]:
    """A model file and its card state two relations to one base model."""
    pairs = [
        text_kv("general.architecture", "llama"),
        text_kv("general.name", "m"),
        text_kv("general.source.repo_url", _URL),
    ]
    (tmp / "m.gguf").write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    card = {"base_model": [_URL, "o/z"], "base_model_relation": _CARD}
    (tmp / "README.md").write_text(f"---\n{json.dumps(card)}\n---\n", "utf-8")
    return ["model", "m.gguf", "--enrich"]


def _fragment(tmp: Path, schema: str, candidates: list[dict[str, Any]]) -> None:
    """A fragment with a conflict record an earlier Pitloom wrote unmasked,
    in a JSON form that is not canonical."""
    data = json.loads(FRAGMENT_FIXTURE.read_text(encoding="utf-8"))
    subject = next(e for e in data["@graph"] if "software_downloadLocation" in e)
    statement = {
        "schema": f"https://bact.github.io/pitloom/provenance/{schema}",
        "kind": "conflict",
        "field": "project_url.Homepage",
        "candidates": candidates,
    }
    data["@graph"].append(
        {
            "type": "Annotation",
            "spdxId": subject["spdxId"] + "-conflict",
            "creationInfo": subject["creationInfo"],
            "annotationType": "other",
            "contentType": "application/json",
            "subject": subject["spdxId"],
            "statement": json.dumps(statement, indent=1),
        }
    )
    (tmp / "fragments").mkdir()
    (tmp / "fragments" / "a.json").write_text(json.dumps(data), "utf-8")


def _merge_v1(tmp: Path) -> list[str]:
    _fragment(tmp, "conflict/1", [{"value": _URL, "source": f"Source: a | {_URL}"}])
    return ["merge", "fragments"]


def _merge_v2(tmp: Path) -> list[str]:
    claim = {"value": _URL, "status": "selected", "note": f"was {_URL}"}
    _fragment(tmp, "conflict/2", [claim])
    return ["merge", "fragments"]


_ROUTES: dict[str, Callable[[Path], list[str]]] = {
    "setuptools": _setuptools,
    "setuptools-licence": _setuptools_licence,
    "sdist": _sdist,
    "installed": _installed,
    "model-card": _model,
    "model-relation": _model_relation,
    "merge-conflict-1": _merge_v1,
    "merge-conflict-2": _merge_v2,
}


def _run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> int:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    return main()


@pytest.mark.parametrize("detail", ["minimal", "full"])
@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_each_route_states_no_credential(
    route: str,
    detail: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    argv = _ROUTES[route](tmp_path)
    if detail == "full":
        if argv[0] == "merge":
            pytest.skip("loom merge writes no provenance of its own")
        (tmp_path / "c.toml").write_text(
            '[tool.pitloom.provenance]\ndetail = "full"\n', "utf-8"
        )
        argv += ["--config", "c.toml"]
    assert _run(monkeypatch, *argv, "-o", "o.json") == 0
    text = (tmp_path / "o.json").read_text("utf-8")
    seen = capsys.readouterr()
    assert _SECRET not in text
    assert _SECRET not in seen.out + seen.err
    assert "***:***@h.example" in text
    assert _WARNED in seen.err
    records = [
        json.loads(e["statement"])
        for e in json.loads(text)["@graph"]
        if e["type"] == "Annotation" and '"conflict"' in e.get("statement", "")
    ]
    assert any("***:***@" in json.dumps(record) for record in records)


@pytest.mark.parametrize("route", sorted(_ROUTES))
def test_the_refuse_mode_still_refuses(
    route: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    argv = _ROUTES[route](tmp_path)
    refused = _run(monkeypatch, *argv, "-o", "o.json", "--refuse-url-credentials")
    seen = capsys.readouterr()
    assert _SECRET not in seen.out + seen.err
    # Prose was never refused: only a value that is, whole, a URL is.
    if route.startswith(("merge", "model")) or route == "setuptools":
        assert refused == 1
        assert not (tmp_path / "o.json").exists()
        assert "[credentials-unsafe/refused]" in seen.err
    else:
        assert refused == 0
        assert _SECRET not in (tmp_path / "o.json").read_text("utf-8")


def test_a_value_the_user_accepts_is_still_masked(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    isolate(tmp_path, monkeypatch)
    argv = [*_setuptools(tmp_path), "-o", "o.json", "--refuse-url-credentials"]
    assert _run(monkeypatch, *argv) == 1
    fingerprint = capsys.readouterr().err.split("--accept-url-credential ")[1]
    argv += ["--accept-url-credential", fingerprint.split()[0]]
    assert _run(monkeypatch, *argv) == 0
    seen = capsys.readouterr()
    assert _WARNED in seen.err
    assert "credentials-unsafe/accepted" not in seen.err
    assert "option-no-effect" not in seen.err  # the fingerprint is not stale
    assert _SECRET not in seen.err + (tmp_path / "o.json").read_text("utf-8")


def test_two_values_that_differ_only_in_the_credential_stay_two(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolate(tmp_path, monkeypatch)
    _setuptools(tmp_path)
    (tmp_path / "setup.py").write_text(
        f'from setuptools import setup\nsetup(url="{_URL}2")\n'.replace(
            "@h.example/x2", "@h.example/x"
        ).replace(_SECRET, _SECRET + "2"),
        "utf-8",
    )
    out = tmp_path / "o.json"
    generate_project_sbom(tmp_path, output_path=out, pitloom_config=PitloomConfig())
    text = out.read_text("utf-8")
    assert _SECRET not in text
    records = [
        json.loads(e["statement"])
        for e in json.loads(text)["@graph"]
        if e["type"] == "Annotation" and '"conflict"' in e.get("statement", "")
    ]
    homepage = next(r for r in records if r["field"] == "project_url.Homepage")
    assert [c["value"] for c in homepage["candidate"]] == [_MASKED, _MASKED]
