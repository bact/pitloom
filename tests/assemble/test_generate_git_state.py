# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The commit a Git address resolved to in whole SBOMs, a project's and a
model file's alike: its values, its claims, what the run record keeps of
the address, and no credential in any of them. A real server over smart
HTTP (``loopback``).

See also: tests/assemble/test_provenance_git.py (each value and claim) and
tests/extract/remote/test_git_http_e2e.py (what is read).
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate, generate_git_sbom
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.config import PitloomConfig
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.provenance import ProvenanceConfig
from tests._git_http_server import backend_available, git, make_repo, serve_git
from tests._model_fixtures import fixture_path
from tests._spdx3_validate import assert_spdx3_valid
from tests.assemble._run_record import run_records
from tests.provenance_helpers import statement_entries

_WINDOWS = sys.platform == "win32"

pytestmark = [
    pytest.mark.loopback,
    pytest.mark.skipif(_WINDOWS, reason="git http-backend CGI server is POSIX-only"),
    pytest.mark.skipif(
        not _WINDOWS and not backend_available(), reason="needs git http-backend"
    ),
]

_WHEN = "2026-01-01T00:00:00Z"
_FIXED = CreationMetadata(creation_datetime=_WHEN)
_FULL = ProvenanceConfig(format="annotation", detail="full")
_MODEL = fixture_path(AiModelFormat.KERAS)
_TOKEN = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
_FIELDS = ("download_location", "swhid")
_PROJECT = (
    '[project]\nname = "demo"\nversion = "1.0"\n'
    '[project.urls]\nSource = "https://example.org/src"\n'
)


@dataclass(frozen=True)
class _Served:
    """The server's address and the commit of each branch and tag."""

    base: str
    commits: dict[str, str]


@pytest.fixture(name="served", scope="module")
def _served(tmp_path_factory: pytest.TempPathFactory) -> Iterator[_Served]:
    """``g/p`` (a project, a folder ``svc/a b`` with another, a model file
    in ``m``), its branch ``feat/x``, the annotated tag ``v1``, a name
    ``both`` that is a branch and a tag; a repository whose name has a
    token's shape; the old addresses ``g/old`` (moved to ``g/p``, the
    server adding user information of its own)."""
    root = tmp_path_factory.mktemp("srv")
    files: dict[str, str | bytes] = {
        "pyproject.toml": _PROJECT,
        "svc/a b/pyproject.toml": '[project]\nname = "svc"\nversion = "2"\n',
        f"m/{_MODEL.name}": _MODEL.read_bytes(),
    }
    other = {"pyproject.toml": _PROJECT, "x": "1"}
    bare = make_repo(root, "g/p", {"main": files, "feat/x": other, "both": other})
    git(bare, "tag", "-a", "v1", "-m", "v1", "feat/x")
    git(bare, "tag", "both", "main")
    make_repo(root, f"g/{_TOKEN}", {"main": {"pyproject.toml": _PROJECT}})
    commits = {
        name: git(bare, "rev-parse", f"{name}^{{commit}}")
        for name in ("main", "feat/x", "refs/tags/v1", "refs/heads/both")
    }
    commits["tag-object"] = git(bare, "rev-parse", "v1")
    moved = {"/g/old": "http://srv:sErVeR@{host}/g/p.git"}
    with serve_git(root, gitlab_style=True, moved=moved) as base:
        yield _Served(base, commits)


def _subject(sbom: str) -> dict[str, Any]:
    """The element the SBOM describes: the one with a ``swhid``."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    (found,) = (e for e in graph if _swhids(e))
    return found


def _swhids(element: dict[str, Any]) -> list[str]:
    return [
        i["identifier"]
        for i in element.get("externalIdentifier", [])
        if isinstance(i, dict) and i["externalIdentifierType"] == "swhid"
    ]


def _claims(sbom: str) -> dict[str, dict[str, str]]:
    """The two claims of the commit, by field, whole, from the one
    statement holding each."""
    found: list[tuple[str, dict[str, str]]] = []
    for element in json.loads(sbom)["@graph"]:
        if element.get("type") == "Annotation":
            entries = statement_entries(json.loads(element.get("statement", "null")))
            found += [(f, entries[f]) for f in _FIELDS if f in entries]
    assert sorted(field for field, _ in found) == sorted(_FIELDS)
    return dict(found)


@pytest.mark.parametrize(
    ("page", "ref", "folder", "kind", "asked"),
    [
        ("", "main", "", "software_Package", {"rule": "default-branch"}),
        (
            "/-/tree/main/svc/a%20b", "main", "svc/a%20b", "software_Package",
            {"location": "refs/heads/main"},
        ),
        (
            "/-/tree/feat/x", "feat/x", "", "software_Package",
            {"location": "refs/heads/feat/x"},
        ),
        (
            "/-/tree/v1", "refs/tags/v1", "", "software_Package",
            {"location": "refs/tags/v1"},
        ),
        (
            "/-/tree/both", "refs/heads/both", "", "software_Package",
            {"location": "refs/heads/both"},
        ),
        ("/src/tag/both", "main", "", "software_Package",
         {"location": "refs/tags/both"}),
        ("/-/tree/{COMMIT}", "feat/x", "", "software_Package", {}),
        (
            f"/-/blob/main/m/{_MODEL.name}", "main", "m", "ai_AIPackage",
            {"location": "refs/heads/main"},
        ),
    ],
    ids=[
        "default", "folder", "branch", "annotated-tag", "branch-and-tag",
        "tag-and-branch", "commit", "model-file",
    ],
)  # fmt: skip
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_commit_read_is_on_the_element_described(
    served: _Served,
    page: str,
    ref: str,
    folder: str,
    kind: str,
    asked: dict[str, str],
    tmp_path: Path,
) -> None:
    """Each value holds the commit read, whatever the address named, and
    each has its claim; a redirect that only adds ``.git`` asks nothing."""
    commit = served.commits[ref]
    page = page.replace("{COMMIT}", commit.upper())
    out = tmp_path / "out.json"
    sbom = generate_git_sbom(
        f"{served.base}/g/p{page}",
        creation_metadata=_FIXED,
        provenance=_FULL,
        output_path=out,
    )
    subject = _subject(sbom)
    repository = f"{served.base}/g/p.git"
    tail = f"#subdirectory={folder}" if folder else ""
    assert subject["type"] == kind
    assert subject["software_downloadLocation"] == f"git+{repository}@{commit}{tail}"
    assert _swhids(subject) == [f"swh:1:rev:{commit};origin={repository}"]
    claim = {
        "source": repository,
        "kind": "repository",
        "asserter": "originator",
        "basis": "declared",
        **asked,
    }
    fields = _claims(sbom)
    assert fields == {"download_location": claim, "swhid": claim}
    assert "asked" not in run_records(sbom)[0]
    # The project's own Source URL gave way, and its claim with it.
    assert "https://example.org/src" not in sbom
    assert "project_url.Source" not in sbom
    assert_spdx3_valid(out)


@pytest.mark.parametrize("page", ["", f"/-/blob/main/m/{_MODEL.name}"])
def test_the_default_detail_leaves_the_plain_claims_out(
    served: _Served, page: str
) -> None:
    """A repository's plain statement is transparent (step 6, Q7 A): at the
    default detail the values are written without their claims."""
    sbom = generate_git_sbom(f"{served.base}/g/p{page}", creation_metadata=_FIXED)
    subject = _subject(sbom)
    assert served.commits["main"] in subject["software_downloadLocation"]
    assert "swhid: Source" not in sbom and '\\"swhid\\"' not in sbom


@pytest.mark.parametrize("page", ["", f"/-/blob/main/m/{_MODEL.name}"])
def test_no_other_id_moves(served: _Served, page: str) -> None:
    """The claims are in the last Annotation, after every other one."""
    sbom = generate_git_sbom(
        f"{served.base}/g/p{page}", creation_metadata=_FIXED, provenance=_FULL
    )
    ours = {
        int(e["spdxId"].rsplit("#Annotation-", 1)[1]): '"swhid"' in e["statement"]
        for e in json.loads(sbom)["@graph"]
        if "#Annotation-" in e.get("spdxId", "")
    }
    assert len(ours) > 1
    assert [number for number, held in ours.items() if held] == [max(ours)]


def test_a_tag_objects_id_is_no_commit_id(served: _Served) -> None:
    """Git reads the id of an annotated tag as the commit it marks: the id
    asked for is in the run record."""
    url = f"{served.base}/g/p/-/tree/{served.commits['tag-object']}"
    sbom = generate_git_sbom(url, creation_metadata=_FIXED)
    assert f"@{served.commits['feat/x']}" in str(_subject(sbom))
    asked = {"target": url, "revision": served.commits["tag-object"]}
    assert run_records(sbom)[0]["asked"] == asked


@pytest.mark.parametrize("page", ["", f"/-/blob/main/m/{_MODEL.name}"])
def test_a_moved_repository_is_asked_for_by_its_old_address(
    served: _Served, page: str
) -> None:
    """The SBOM writes what was read, the run record the address typed; no
    user information of either in the SBOM."""
    typed = f"{served.base}/g/old{page}".replace("//", "//me:tYpEd@", 1)
    sbom = generate_git_sbom(
        typed + "?private_token=qUeRy", creation_metadata=_FIXED, provenance=_FULL
    )
    assert run_records(sbom)[0]["asked"] == {"target": f"{served.base}/g/old{page}"}
    assert f"origin={served.base}/g/p.git" in _swhids(_subject(sbom))[0]
    for secret in ("tYpEd", "me:", "sErVeR", "srv:", "qUeRy"):
        assert secret not in sbom


def test_a_tokens_shape_in_the_path_is_masked(served: _Served) -> None:
    """A repository name of that shape: masked in both new values and their
    claims, also when a run refuses credentials."""
    sbom = generate_git_sbom(
        f"{served.base}/g/{_TOKEN}",
        creation_metadata=_FIXED,
        provenance=_FULL,
        credentials=CredentialPolicy(refuse=True),
        pitloom_config=PitloomConfig(),
    )
    assert _TOKEN not in sbom
    assert "/g/ghp_***.git@" in _subject(sbom)["software_downloadLocation"]


@pytest.mark.parametrize(
    ("command", "page"),
    [
        ("project", "/g/old"),
        ("generate", "/g/old"),
        ("model", f"/g/old/-/blob/main/m/{_MODEL.name}"),
        ("generate", f"/g/old/-/blob/main/m/{_MODEL.name}"),
    ],
    ids=["project", "generate-project", "model", "generate-model"],
)
def test_the_command_line_writes_what_the_library_does(
    served: _Served,
    command: str,
    page: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every surface: the same document but for the tool's own comment."""
    url, out = served.base + page, tmp_path / "out.json"
    args = ["loom", command, url, "-o", str(out), "--creation-datetime", _WHEN]
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 0
    graphs = [
        json.loads(text)["@graph"]
        for text in (
            out.read_text(encoding="utf-8"),
            generate(url, creation_metadata=_FIXED),
        )
    ]
    for graph in graphs:
        for element in graph:
            if element.get("type") == "CreationInfo":
                element.pop("comment", None)
    assert graphs[0] == graphs[1]
    assert run_records(out.read_text(encoding="utf-8"))[0]["asked"] == {"target": url}


def test_a_sha256_repository(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Its commit is in the download location alone, and the run says so."""
    work = tmp_path / "w"
    work.mkdir()
    try:
        git(work, "init", "-q", "--object-format=sha256", "-b", "main")
    except subprocess.CalledProcessError:  # pragma: no cover - an old git
        pytest.skip("git without SHA-256 repositories")
    (work / "pyproject.toml").write_text(_PROJECT, encoding="utf-8")
    git(work, "add", ".")
    git(work, "commit", "-q", "-m", "c")
    root = tmp_path / "srv"
    git(tmp_path, "clone", "-q", "--bare", str(work), str(root / "p.git"))
    commit = git(work, "rev-parse", "HEAD")
    assert len(commit) == 64
    with caplog.at_level("INFO", "pitloom"), serve_git(root) as base:
        sbom = generate_git_sbom(f"{base}/p.git", creation_metadata=_FIXED)
    (package,) = (e for e in json.loads(sbom)["@graph"] if e.get("name") == "demo")
    assert package["software_downloadLocation"] == f"git+{base}/p.git@{commit}"
    assert not _swhids(package)
    said = [r for r in caplog.records if "which a SWHID cannot hold" in r.getMessage()]
    assert len(said) == 1
