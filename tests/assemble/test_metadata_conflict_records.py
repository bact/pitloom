# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A conflict between a project's metadata files is written as
``conflict/2``: what was kept, by which rule, the same claim as the main
package's own entry of the field, whatever the format or detail.

See also: test_metadata_conflict_written.py (the record as written, by
part), test_conflict_display_escape.py (``conflict/1`` of the other areas),
tests/extract/project/test_setuptools_text_conflicts.py (what is held).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3.provenance import CONFLICT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import parse_conflict_statement
from tests._license_graph import fragment_graph, write_fragment

pytestmark = pytest.mark.platform

_CFG = """[metadata]
name = p-two
version = 1.0.0
license = MIT
description = cfg text
author = Bob
author_email = bob@x.example
project_urls =
    Homepage = https://cfg.example/home
    Source = https://cfg.example/src
"""
_PY = (
    "from setuptools import setup\n"
    "setup(name='p-one', version='2.0.0', license='Apache-2.0',"
    " description='py text', author='Ann', author_email='ann@x.example',"
    " url='https://py.example/home',"
    " project_urls={'Source': 'https://py.example/src'})\n"
)
#: Each record: its field, slot, the value kept, the value passed over.
_WANT = [
    ("name", "name", "p-one", "p-two"),
    ("version", "version", "2.0.0", "1.0.0"),
    ("license", "license_declared", "Apache-2.0", "MIT"),
    ("description", "description", "py text", "cfg text"),
    ("author", "author", "Ann", "Bob"),
    ("author", "author", "ann@x.example", "bob@x.example"),
    (
        "project_url.Homepage",
        "project_url.Homepage",
        "https://py.example/home",
        "https://cfg.example/home",
    ),
    (
        "project_url.Source",
        "project_url.Source",
        "https://py.example/src",
        "https://cfg.example/src",
    ),
]
_SETTINGS = [
    (form, detail)
    for form in ("annotation", "comment", "both")
    for detail in ("minimal", "full")
]


def _project(
    root: Path, form: str = "annotation", detail: str = "minimal", cfg: str = _CFG
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "setup.cfg").write_bytes(cfg.encode())
    (root / "setup.py").write_bytes(_PY.encode())
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["setuptools"]\n'
        b'build-backend = "setuptools.build_meta"\n'
        b"[tool.pitloom.provenance]\n"
        + f'format = "{form}"\ndetail = "{detail}"\n'.encode()
    )
    return root


def _graph(root: Path) -> list[dict[str, Any]]:
    graph = json.loads(generate_project_sbom(root, offline=True))["@graph"]
    assert isinstance(graph, list)
    return graph


def _said(graph: list[dict[str, Any]], kind: str) -> dict[str, dict[str, Any]]:
    """The statements of *kind* on the main package, by Annotation id."""
    (sbom,) = (e for e in graph if e.get("type") == "software_Sbom")
    found = {
        e["spdxId"]: json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and e["subject"] == sbom["rootElement"][0]
    }
    return {key: said for key, said in found.items() if said.get("kind") == kind}


def _main_comment(graph: list[dict[str, Any]]) -> str:
    (sbom,) = (e for e in graph if e.get("type") == "software_Sbom")
    (main,) = (e for e in graph if e.get("spdxId") == sbom["rootElement"][0])
    return str(main.get("comment", ""))


@pytest.mark.parametrize(("form", "detail"), _SETTINGS)
def test_each_field_has_its_record_at_every_setting(
    form: str, detail: str, tmp_path: Path
) -> None:
    graph = _graph(_project(tmp_path / "p", form, detail))
    records = _said(graph, "conflict")
    assert [ident.rpartition("#")[2] for ident in records] == [
        f"Annotation-conflict-{n}" for n in range(1, len(_WANT) + 1)
    ]
    for said, (field, slot, kept, other) in zip(records.values(), _WANT, strict=True):
        assert said["schema"] == cm.CONFLICT_SCHEMA
        assert (said["field"], said["rule"]) == (field, {slot: "source-order"})
        first, second = said["candidate"]
        assert (first["value"], first["status"], first["slot"], first["source"]) == (
            (kept, "selected", slot, "setup.py")
        )
        assert (second["value"], second["status"], second["source"]) == (
            (other, "passed-over", "setup.cfg")
        )
        assert not {"slot", "rule"} & second.keys()
        read = parse_conflict_statement(said).usable_record
        assert read is not None
        assert not cm.conflict_problems(read)


def _is_the_claim(entry: dict[str, Any], candidate: dict[str, Any]) -> bool:
    """Whether *entry* is the claim *candidate* prints; an author's entry
    is of both of its options."""
    stated = {
        key: value
        for key, value in candidate.items()
        if key not in ("value", "status", "slot")
    }
    if isinstance(entry["location"], list):
        assert stated["location"] in entry["location"]
        stated["location"] = entry["location"]
    return entry == stated


@pytest.mark.parametrize(("form", "detail"), _SETTINGS)
def test_the_kept_candidate_is_the_claim_of_the_elements_entry(
    form: str, detail: str, tmp_path: Path
) -> None:
    """At ``minimal`` too, where a manifest's plain claim is left out."""
    graph = _graph(_project(tmp_path / "p", form, detail))
    fields: dict[str, Any] = {}
    for said in _said(graph, "fields").values():
        fields |= said.get("field", {})
        assert "license" not in said.get("legacy", {})
    comment = _main_comment(graph)
    for said in _said(graph, "conflict").values():
        name, kept = said["field"], said["candidate"][0]
        assert kept["rule"] == said["rule"][kept["slot"]] == "source-order"
        if form in ("annotation", "both"):
            claim = dict(fields[name])
            if name == "license":  # with the licence it is recorded as
                assert claim.pop("value")
            assert _is_the_claim(claim, kept), (claim, kept)
        if form in ("comment", "both"):
            (entry,) = (
                part
                for line in comment.splitlines()
                for part in line.removeprefix("Metadata provenance: ")
                .removeprefix("Metadata provenance/2: ")
                .split("; ")
                if part.startswith(f"{name}: ")
            )
            assert entry.startswith(f"{name}: Source: setup.py | ")
            assert " | Rule: source-order" in entry


def test_a_manifest_read_with_no_method_is_kept_for_its_record(tmp_path: Path) -> None:
    """``setup.cfg`` over an installed ``PKG-INFO``: a transparent claim,
    which ``minimal`` drops when nothing disagrees."""
    root = tmp_path / "p"
    root.mkdir()
    (root / "setup.cfg").write_bytes(
        b"[metadata]\nname = p\nversion = 1.0\nlicense = MIT\n"
    )
    info = root / "p.egg-info"
    info.mkdir()
    text = "Metadata-Version: 2.1\nName: p\nVersion: {}\nLicense: {}\n"
    seen = {}
    for version, licence in (("1.0", "MIT"), ("3.0", "ISC")):
        (info / "PKG-INFO").write_bytes(text.format(version, licence).encode())
        graph = _graph(root)
        entries: dict[str, Any] = {}
        for said in _said(graph, "fields").values():
            entries |= said.get("field", {})
        seen[version] = {
            name: (claim[0] if isinstance(claim, list) else claim).get("rule")
            for name, claim in sorted(entries.items(), reverse=True)
            if name in ("version", "license")
        }
        assert len(_said(graph, "conflict")) == (0 if version == "1.0" else 2)
    assert seen == {
        # the entry is kept for the conclusion in it
        "1.0": {"license": None},
        "3.0": {"version": "source-order", "license": "source-order"},
    }


def test_a_licence_narrowed_from_its_family_keeps_its_claim(tmp_path: Path) -> None:
    """``setup.py`` names the family, ``setup.cfg`` a licence of it, the
    installed metadata another: the last conflict has its typed record."""
    root = tmp_path / "p"
    info = root / "p.egg-info"
    info.mkdir(parents=True)
    (root / "setup.cfg").write_bytes(
        b"[metadata]\nname = p\nversion = 1\nlicense = BSD-3-Clause\n"
    )
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(classifiers="
        b"['License :: OSI Approved :: BSD License'])\n"
    )
    (info / "PKG-INFO").write_bytes(
        b"Metadata-Version: 2.1\nName: p\nVersion: 1\nLicense: MIT\n"
    )
    graph = _graph(root)
    (said,) = _said(graph, "conflict").values()
    assert said["schema"] == cm.CONFLICT_SCHEMA
    assert [(c["value"], c["status"]) for c in said["candidate"]] == [
        ("BSD-3-Clause", "selected"),
        ("MIT", "passed-over"),
    ]
    (entry,) = (s["field"]["license"] for s in _said(graph, "fields").values())
    assert [(c["value"], c.get("rule"), c["source"]) for c in entry] == [
        ("BSD-3-Clause", "source-order", "setup.cfg"),
        ("BSD License", None, "setup.py"),
    ]


def test_the_other_areas_keep_their_form(tmp_path: Path) -> None:
    """A declared against a detected licence is ``conflict/1``, in the
    count of the others; a dependency's version is not."""
    root = _project(tmp_path / "p")
    (root / "LICENSE").write_bytes(b"SPDX-License-Identifier: BSD-3-Clause\n")
    (root / "setup.py").write_bytes(
        _PY.replace(
            "description=", "install_requires=['requests==2.0'], description="
        ).encode()
    )
    (root / "pylock.toml").write_bytes(
        b'lock-version = "1.0"\ncreated-by = "x"\n'
        b'[[packages]]\nname = "requests"\nversion = "2.1"\n'
    )
    sbom = generate_project_sbom(root, offline=True, use_lockfile=True)
    old, versions = {}, []
    for element in json.loads(sbom)["@graph"]:
        said = json.loads(element.get("statement", "{}"))
        if said.get("kind") != "conflict":
            continue
        assert "#Annotation-conflict-" in element["spdxId"]
        if said["schema"] != cm.CONFLICT_SCHEMA:
            assert said["schema"] == CONFLICT_SCHEMA_URL
            assert all(
                {"value", "role", "source"}
                <= set(c)
                <= {"value", "role", "source", "ref"}
                for c in said["candidates"]
            )
            old[said["field"]] = [c["value"] for c in said["candidates"]]
        elif said["field"] == "version" and "package" in said["candidate"][1]:
            versions += [c["value"] for c in said["candidate"]]
    assert versions == ["2.0", "2.1"]
    assert set(old) <= {"license"}


def test_hostile_text_of_a_source_is_escaped_in_the_record(tmp_path: Path) -> None:
    root = _project(tmp_path / "p", cfg="[metadata]\nname = p-two\n")
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\n"
        b"setup(name='p-one', description='a|b\\u202e\\x07 c\\ud800')\n"
    )
    (root / "setup.cfg").write_bytes(b"[metadata]\nname = p-one\ndescription = z\n")
    graph = _graph(root)
    (said,) = _said(graph, "conflict").values()
    assert said["field"] == "description"
    value = said["candidate"][0]["value"]
    assert value.startswith("a|b\\u202e\\u0007 c")
    (text,) = (
        e["statement"]
        for e in graph
        if "#Annotation-conflict-" in e.get("spdxId", "") and "statement" in e
    )
    assert not any(ch in text for ch in "\u202e\x07\ud800")


@pytest.mark.parametrize("refuse", [True, False])
def test_a_credential_in_a_value_passed_over(
    refuse: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Refused when asked, with its place in the record; else written masked,
    said once."""
    root = _project(
        tmp_path / "p",
        cfg="[metadata]\nname = p-one\nurl = https://u:S3CRET@h.example/x\n",
    )
    out = tmp_path / "out.json"
    flags = ["--refuse-url-credentials"] if refuse else []
    argv = ["loom", "project", str(root), "--offline", "-o", str(out), *flags]
    monkeypatch.setattr("sys.argv", argv)
    assert __main__.main() == int(refuse)
    assert out.exists() is not refuse
    said = capsys.readouterr().err
    assert "S3CRET" not in said
    if refuse:
        assert said.count("#Annotation-conflict-1 /statement/candidate/1/value") == 1
    else:
        assert said.count("[credentials-unsafe/conflict-masked]") == 1
        written = out.read_text("utf-8")
        assert "S3CRET" not in written and "***:***@h.example/x" in written


@pytest.mark.parametrize("schema", ["conflict/1", "conflict/2", "conflict/9"])
def test_a_fragments_record_passes_a_merge_unchanged(
    schema: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Beside the records of this build, in any form, with no line."""
    root = _project(tmp_path / "p")
    base = "https://spdx.org/spdxdocs/frag"
    own = f"{base}#Annotation-conflict-1"
    listed = "candidates" if schema == "conflict/1" else "candidate"
    statement = json.dumps(
        {
            listed: [{"role": "declared", "source": "x", "value": "9"}],
            "field": "version",
            "kind": "conflict",
            "schema": cm.SCHEMA_BASE + schema,
        }
    )
    write_fragment(
        root / "f.spdx3.json",
        fragment_graph(
            [
                {"type": "software_Package", "spdxId": f"{base}#P", "name": "other"},
                {
                    "type": "Annotation",
                    "spdxId": own,
                    "annotationType": "other",
                    "contentType": "application/json",
                    "subject": f"{base}#P",
                    "statement": statement,
                },
            ],
            base,
        ),
    )
    plain = _said(_graph(root), "conflict")
    caplog.clear()
    with (root / "pyproject.toml").open("ab") as config:
        config.write(b'[tool.pitloom.fragment]\nfiles = ["f.spdx3.json"]\n')
    graph = _graph(root)
    (merged,) = (e for e in graph if e.get("spdxId") == own)
    assert merged["statement"] == statement
    assert [*_said(graph, "conflict").values()] == [*plain.values()]
    assert not [
        r
        for r in caplog.records
        if "conflict/" in r.getMessage() or own in r.getMessage()
    ]


def test_two_builds_write_the_same_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    root = _project(tmp_path / "p")
    assert _graph(root) == _graph(root)
