# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What ``embed-wheel --sbom`` says and does of an SBOM of other content or
another format: a listed file hash that is not the wheel's, and the extension
the SBOM is stored under; and an SPDX 3 document with no ``@graph`` list, which
is SPDX 3 to every check.

See also: tests/assemble/test_embed_external_sbom.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom import _sbom_document
from pitloom._sbom_document import embedded_extension, parsed_sbom, sbom_graph
from pitloom._sbom_file_hashes import files_with_other_hashes
from pitloom._sbom_format import detect_sbom_format
from pitloom.assemble import embed_sbom_in_wheel
from pitloom.core.lfs_pointer import LfsPointer
from pitloom.core.project import ProjectFile
from tests._wheel_fixtures import make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_CONTEXT = "https://spdx.org/rdf/3.0.1/spdx-context.jsonld"
_A = "a" * 64
_B = "b" * 64


def _file(name: str, *hashes: tuple[str, str], **more: Any) -> dict[str, Any]:
    used = [
        {"type": "Hash", "algorithm": algorithm, "hashValue": value}
        for algorithm, value in hashes
    ]
    return {"type": "software_File", "name": name, "verifiedUsing": used, **more}


def _sbom(*elements: Any) -> bytes:
    document = json.loads(spdx3_sbom())
    document["@graph"].extend(elements)
    return json.dumps(document).encode()


def _wheel_file(name: str, sha256: str | None = _A, **more: Any) -> ProjectFile:
    return ProjectFile(name, name, digest_sha256=sha256, **more)


_POINTER = LfsPointer(oid=_B, size=1)


@pytest.mark.parametrize(
    ("elements", "file", "differs"),
    [
        ([_file("d/a.py", ("sha256", _A))], _wheel_file("d/a.py"), False),
        ([_file("d/a.py", ("sha256", _A.upper()))], _wheel_file("d/a.py"), False),
        ([_file("d/a.py", ("sha256", _B))], _wheel_file("d/a.py"), True),
        # One of the two hashes is enough to differ.
        (
            [_file("d/a.py", ("sha256", _A), ("sha512", _B))],
            _wheel_file("d/a.py", digest_sha512=_A),
            True,
        ),
        # Of two elements of one name, one that agrees is enough.
        (
            [_file("d/a.py", ("sha256", _B)), _file("d/a.py", ("sha256", _A))],
            _wheel_file("d/a.py"),
            False,
        ),
        ([_file("other.py", ("sha256", _B))], _wheel_file("d/a.py"), False),
        ([_file("d/a.py", ("md5", _B))], _wheel_file("d/a.py"), False),
        ([_file("d/a.py", ("sha256", _B))], _wheel_file("d/a.py", None), False),
        # The oid of a Git LFS pointer, as an SBOM of the project states it.
        (
            [_file("d/a.py", ("sha256", _B))],
            _wheel_file("d/a.py", lfs_pointer=_POINTER),
            False,
        ),
        # One name in two Unicode forms.
        ([_file("e\u0301.py", ("sha256", _B))], _wheel_file("\u00e9.py"), True),
        ([_file("\u00e9.py", ("sha256", _B))], _wheel_file("e\u0301.py"), True),
        # A package of the name is no file; a broken element is not compared.
        (
            [_file("d/a.py", ("sha256", _B)) | {"type": "software_Package"}],
            _wheel_file("d/a.py"),
            False,
        ),
        (
            [
                "text",
                {"type": "software_File", "name": "d/a.py", "verifiedUsing": "x"},
                {"type": "software_File", "name": "d/a.py", "verifiedUsing": ["x"]},
                _file("d/a.py") | {"verifiedUsing": [{"algorithm": ["sha256"]}]},
                _file("d/a.py", ("sha256", _B)) | {"name": 1},
            ],
            _wheel_file("d/a.py"),
            False,
        ),
    ],
    ids=[
        *["same", "upper-case", "other", "other-sha512", "one-agrees", "not-in-wheel"],
        *[
            "md5",
            "not-hashed",
            "lfs-oid",
            "unicode-form",
            "unicode-form-2",
            "package",
            "broken",
        ],
    ],
)
def test_files_with_other_hashes(
    elements: list[Any], file: ProjectFile, differs: bool
) -> None:
    expected = [file.distribution_path] if differs else []
    assert files_with_other_hashes(_sbom(*elements), [file]) == expected


def test_no_file_differs_from_a_document_of_another_format() -> None:
    assert not files_with_other_hashes(b'{"bomFormat": "x"}', [_wheel_file("a")])


@pytest.mark.parametrize("option", [(), ("--verify",)], ids=["plain", "verify"])
def test_embedding_an_sbom_of_other_source_warns_once_and_embeds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    option: tuple[str, ...],
) -> None:
    """The SBOM ``loom wheel`` makes of one build, embedded in it and in
    another of the same name and version: one ``WARNING:`` of the files that
    differ, before the one of the wheel's own hash, which each embed changes."""
    first = make_wheel(tmp_path / "1", extra={"demo/b.py": b"1", "demo/c.py": b"1"})
    second = make_wheel(tmp_path / "2", extra={"demo/b.py": b"2", "demo/c.py": b"2"})
    sbom = tmp_path / "s.spdx3.json"
    run_cli(monkeypatch, capsys, "wheel", first, "--offline", "-o", sbom)

    same = run_cli(monkeypatch, capsys, "embed-wheel", first, "--sbom", sbom, *option)
    assert same.status == 0
    (stale,) = same.err
    assert "a SHA-256 of the wheel" in stale
    other = run_cli(monkeypatch, capsys, "embed-wheel", second, "--sbom", sbom, *option)
    assert other.status == 0
    assert other.err == [
        f"WARNING: ARCHIVE='{second.name}': 2 file(s) have another hash than the SBOM "
        "states, such as 'demo/b.py' [wheel-sbom-conflict]",
        stale,
    ]
    assert other.out[-1].endswith("/sboms/demo-1.0.spdx3.json")


_FORMATS = {
    "cyclonedx": ({"bomFormat": "CycloneDX", "specVersion": "1.6"}, ".cdx.json"),
    "spdx2": ({"spdxVersion": "SPDX-2.3", "SPDXID": "x"}, ".spdx.json"),
    "unknown": ({"x": 1}, ".spdx3.json"),
}


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("basename", [None, "bom", "bom{ext}", "bom{EXT}"])
@pytest.mark.parametrize("kind", sorted(_FORMATS))
def test_another_format_is_stored_under_its_own_extension(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
    basename: str | None,
) -> None:
    document, extension = _FORMATS[kind]
    given = tmp_path / "given.json"
    given.write_text(json.dumps(document), encoding="utf-8")
    wheel = make_wheel(tmp_path)
    named = (
        []
        if basename is None
        else [basename.format(ext=extension, EXT=extension.upper())]
    )
    options = ["--sbom-basename", *named] if named else []
    done = run_cli(
        *(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", given),
        *("--verify", "--validate", *options),
    )
    assert done.status == 0, done.err
    stem = "demo-1.0" if basename is None else "bom"
    assert done.out[-1].lower().endswith(f"/sboms/{stem}{extension}")


@pytest.mark.parametrize(
    "body",
    [
        json.dumps({"@context": _CONTEXT, "bomFormat": "CycloneDX"}).encode(),
        b"[" * 1_000_000,
        b"{",
        b"[]",
    ],
    ids=["spdx3", "too-deep", "cut-short", "array"],
)
def test_the_extension_of_any_other_content_is_that_of_spdx3(body: bytes) -> None:
    assert embedded_extension(body) == ".spdx3.json"


def test_an_sbom_of_the_same_name_in_another_format_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``Demo-1.0.cdx.json`` is one file with neither the new SBOM nor
    another tool's, which has its own name and gets no line."""
    held = {"Demo-1.0.cdx.json": b"{}", "auditwheel.cdx.json": b"{}", "x.txt": b""}
    wheel = make_wheel(tmp_path, sboms=held)
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--offline")
    said = [line for line in done.err if "/held]" in line]
    assert (done.status, len(said)) == (0, 1), done.err
    assert "Demo-1.0.cdx.json': an SBOM of the same name in another" in said[0]
    again = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--offline")
    assert [line for line in again.err if "/held]" in line] == said


@pytest.mark.parametrize("types", [["build"], ["source"]], ids=["removed", "kept"])
def test_an_earlier_sbom_of_the_same_name_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    types: list[str],
) -> None:
    """As Pitloom's own, removed or kept, not as one of another format too."""
    old = {"demo-1.0.spdx3.json": spdx3_sbom(pitloom_types=types)}
    wheel = make_wheel(tmp_path, sboms=old)
    given = tmp_path / "bom.json"
    given.write_bytes(b'{"bomFormat": "CycloneDX"}')
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--sbom", given)
    (said,) = [line for line in done.err if "/held]" in line]
    assert ("removed" in said) == (types == ["build"])
    assert "of the same name" not in said


def test_a_file_name_of_no_sbom_format_names_no_other_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheel = make_wheel(tmp_path, sboms={"custom.txt": b""})
    embed_sbom_in_wheel(wheel, spdx3_sbom().decode(), sbom_filename="custom.json")
    assert not [r for r in caplog.records if "same name" in r.getMessage()]


_PACKAGE = {"type": "software_Package", "name": "demo", "software_packageVersion": "2"}
_SBOM_NODE = {"type": "software_Sbom"}


@pytest.mark.parametrize(
    ("root", "codes"),
    [
        ([_PACKAGE], ["wheel-sbom-conflict"]),
        ([_SBOM_NODE | {"rootElement": [_PACKAGE]}], ["wheel-sbom-conflict"]),
        ([_SBOM_NODE | {"rootElement": [[1]]}], ["wheel-sbom-unusable"]),
        ([{}], ["wheel-sbom-unusable"]),
        ([[1]], ["wheel-sbom-unusable"]),
        ([{"type": ["software_Package"]}], ["wheel-sbom-unusable"]),
        ("urn:x", ["wheel-sbom-unusable"]),
    ],
    ids=[
        *["package", "sbom", "sbom-of-a-list", "empty", "list", "type-list"],
        "not-a-list",
    ],
)
@pytest.mark.parametrize("graph", [False, True], ids=["no-graph", "graph"])
def test_an_element_nested_as_the_root_is_the_subject(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    root: object,
    codes: list[str],
    graph: bool,
) -> None:
    """In place of its id, as a document with no ``@graph`` holds it; the
    next wheel is checked whatever the first one holds."""
    document = {"type": "SpdxDocument", "spdxId": "urn:x", "rootElement": root}
    whole = {"@graph": [document]} if graph else document
    body = json.dumps({"@context": _CONTEXT, **whole}).encode()
    wheel = make_wheel(tmp_path / "1", sboms={"s.spdx3.json": body})
    other = make_wheel(tmp_path / "2", sboms={"s.spdx3.json": spdx3_sbom()})
    done = run_cli(monkeypatch, capsys, "verify-wheel", wheel, other)
    assert (done.status, done.codes, len(done.out)) == (0, codes, 2), done.err


@pytest.mark.parametrize("stated", [5, "build", None])
def test_an_embedded_sbom_with_a_broken_type_is_kept(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stated: object,
) -> None:
    document = json.loads(spdx3_sbom(pitloom_types=["build"]))
    (node,) = [n for n in document["@graph"] if n["type"] == "software_Sbom"]
    node["software_sbomType"] = stated
    wheel = make_wheel(tmp_path, sboms={"s.spdx3.json": json.dumps(document).encode()})
    done = run_cli(monkeypatch, capsys, "embed-wheel", wheel, "--offline")
    assert (done.status, done.codes[-1]) == (0, "wheel-sbom-conflict/held"), done.err


_DOCUMENTS = {
    "no-graph": {"@context": _CONTEXT, "type": "SpdxDocument", "spdxId": "urn:x"},
    "graph-object": {"@context": ["x", _CONTEXT], "@graph": {}},
}


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("kind", sorted(_DOCUMENTS))
def test_an_spdx3_document_with_no_graph_list_is_validated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    kind: str,
) -> None:
    body = json.dumps(_DOCUMENTS[kind]).encode()
    assert detect_sbom_format(body) == "spdx3-jsonld"
    assert sbom_graph(body) == ([_DOCUMENTS[kind]] if kind == "no-graph" else [])
    wheel = make_wheel(tmp_path, sboms={"s.spdx3.json": body})
    done = run_cli(monkeypatch, capsys, "validate-wheel", wheel)
    assert done.out == [f"WHEEL={wheel.name} STATUS=failed"]  # not valid, not skipped
    assert done.codes[-1] == "sbom-invalid"
    checked = run_cli(monkeypatch, capsys, "verify-wheel", wheel)
    assert (checked.status, checked.codes) == (0, ["wheel-sbom-unusable"])


def test_json_that_is_no_object_has_no_graph() -> None:
    assert sbom_graph(b"[]") is None


@pytest.mark.parametrize("context", [None, "https://example.org/c", 3, {"a": "b"}, []])
def test_another_context_with_no_graph_is_not_spdx3(context: object) -> None:
    assert detect_sbom_format(json.dumps({"@context": context}).encode()) is None


@pytest.mark.usefixtures("offline_spdx3_validate")
@pytest.mark.parametrize("command", ["verify-wheel", "embed-wheel"])
def test_every_check_of_an_embedded_sbom_reads_one_parse(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
) -> None:
    """A second parse, from a deeper call, can fail where the first passed
    (nesting near the recursion limit): the SBOM would pass, or end the run."""
    body = spdx3_sbom(pitloom_types=["build"])
    wheel = make_wheel(tmp_path, sboms={"s.spdx3.json": body})
    parsed_sbom.cache_clear()
    read: list[object] = []
    loads = json.loads

    def once(data: Any, **options: Any) -> Any:
        if data == body:
            read.append(data)
            if len(read) > 1:
                raise RecursionError
        return loads(data, **options)

    monkeypatch.setattr(_sbom_document, "json", SimpleNamespace(loads=once))
    done = run_cli(monkeypatch, capsys, command, wheel)
    assert (done.status, len(read)) == (0, 1), done.err
    # The stale SBOM is known as this wheel's own, so replaced.
    assert "wheel-sbom-unusable" not in done.codes
    assert not [line for line in done.err if line.endswith("kept")]


def test_a_nan_does_not_change_the_format() -> None:
    """Under another name, an SPDX 3 document with a ``NaN`` is validated (and
    fails there), not skipped."""
    body = _sbom({"x": float("nan"), "y": float("-inf")})
    assert detect_sbom_format(body) == "spdx3-jsonld"
    assert parsed_sbom(body).constant == "NaN"
