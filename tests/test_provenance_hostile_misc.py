# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A hostile external name in a provenance string (a loom caller script path,
a ZIP member name of a PyTorch or PT2 file, a dependency's repository URL,
a declared dependency's requirement text)
parses to the segment keys of a benign run, never to a forged one.

See also: tests/core/test_provenance_builders.py (the builders).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import collections
import io
import json
import os
import sys
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import loom
from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import deps_originator
from pitloom.assemble.spdx3._deps_authors_file import AuthorsFile, attribution
from pitloom.assemble.spdx3._provenance_comment import CLAIM_COMMENT_PREFIX
from pitloom.core.claim import (
    REASON_DOWNLOAD_NETWORK_FAILED,
    ClaimText,
    outcome_string,
    parse_claim_string,
)
from pitloom.core.provenance import ProvenanceConfig, parse_provenance_value
from pitloom.extract.ai_model.pytorch import read_pytorch
from pitloom.extract.ai_model.pytorch_pt2 import read_pytorch_pt2
from tests.provenance_helpers import statement_entries

#: A name with a pipe or a line break is not a file name on Windows.
_POSIX = sys.platform != "win32"
_POSIX_ONLY = pytest.mark.skipif(not _POSIX, reason="pipe/newline in a file name")

_FORGED = "a | Evidence: not_measured | Reason: over-cap"
_HOSTILE = [
    pytest.param(_FORGED, marks=_POSIX_ONLY, id="forged-segments"),
    pytest.param("a; Field: b", id="semicolon-field"),
    pytest.param("a\nb", marks=_POSIX_ONLY, id="newline"),
    pytest.param("a\u202eb", id="bidi"),
]
_BIDI = "\u202e"


def _keys(value: str) -> frozenset[str]:
    """The segment keys of *value*: a claim string's as its parser reads
    it whole, an entry of today's form's as its own parser reads it."""
    if isinstance(value, ClaimText):
        assert not parse_claim_string(value, field="").problems, value
        return frozenset(part.partition(": ")[0] for part in value.split(" | "))
    return frozenset(parse_provenance_value(value))


def _key_sets(provenance: dict[str, str]) -> dict[str, frozenset[str]]:
    return {field: _keys(value) for field, value in provenance.items()}


# ---------------------------------------------------------------------------
# loom: the caller script path
# ---------------------------------------------------------------------------

_Frame = collections.namedtuple("_Frame", ["filename", "function", "lineno"])


def _loom_provenance(
    base: Path, script: str
) -> tuple[dict[str, frozenset[str]], list[str]]:
    """The segment keys of every loom provenance string in a fragment (by
    field: Annotation statements and the ``comment`` lines), and all the
    strings the fragment holds."""
    frame = _Frame(filename=script, function="<module>", lineno=1)
    out = base / "frag.json"
    cwd = os.getcwd()
    os.chdir(base)
    try:
        with patch("pitloom._loom_caller.inspect.stack", return_value=[frame]):
            with loom.run(str(out)):
                loom.set_model("m")
                loom.set_model_hyperparameters({"lr": "0.1"})
    finally:
        os.chdir(cwd)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    keys: dict[str, frozenset[str]] = {}
    texts: list[str] = []
    for element in graph:
        for line in str(element.get("comment", "")).splitlines():
            if line.startswith(CLAIM_COMMENT_PREFIX):
                for entry in line.removeprefix(CLAIM_COMMENT_PREFIX).split("; "):
                    field, _, value = entry.partition(": ")
                    keys[f"comment:{field}"] = _keys(ClaimText(value))
                    texts.append(value)
        if element.get("type") == "Annotation":
            fields = statement_entries(json.loads(element["statement"]))
            for field, parts in fields.items():
                keys[f"annotation:{field}"] = frozenset(parts)
            texts.append(element["statement"])
    return keys, texts


@pytest.mark.parametrize("script", _HOSTILE)
def test_loom_caller_path_forges_no_segment(tmp_path: Path, script: str) -> None:
    (tmp_path / "b").mkdir()
    (tmp_path / "h").mkdir()
    benign, _ = _loom_provenance(tmp_path / "b", "train.py")
    hostile, texts = _loom_provenance(tmp_path / "h", f"{script}.py")

    assert benign
    assert hostile == benign
    assert all(_BIDI not in text for text in texts)


# ---------------------------------------------------------------------------
# PyTorch: the data.pkl member name
# ---------------------------------------------------------------------------

_FIXED_DATE = (1980, 1, 1, 0, 0, 0)


def _zip_bytes(names: list[str], contents: dict[str, bytes] | None = None) -> bytes:
    """A ZIP with members *names* (a fixed 1980 date), each holding
    *contents*'s bytes or ``b"1"``."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=_FIXED_DATE)
            archive.writestr(info, (contents or {}).get(name, b"1"))
    return buf.getvalue()


def _pytorch_provenance(tmp_path: Path, root: str) -> dict[str, str]:
    model = tmp_path / "model.pt"
    model.write_bytes(_zip_bytes([f"{root}/data.pkl", f"{root}/version"]))
    target = "pitloom.extract.ai_model.pytorch._fickling_get_top_class"
    with patch(target, return_value="Net"):
        return read_pytorch(model).provenance


@pytest.mark.parametrize("root", _HOSTILE)
def test_pytorch_pkl_member_forges_no_segment(tmp_path: Path, root: str) -> None:
    (tmp_path / "b").mkdir()
    (tmp_path / "h").mkdir()
    benign = _key_sets(_pytorch_provenance(tmp_path / "b", "archive"))
    provenance = _pytorch_provenance(tmp_path / "h", root)

    assert "type_of_model" in benign
    assert _key_sets(provenance) == benign
    assert all(_BIDI not in value for value in provenance.values())


# ---------------------------------------------------------------------------
# PT2: the root directory prefix
# ---------------------------------------------------------------------------


def _pt2_provenance(tmp_path: Path, root: str) -> dict[str, str]:
    model = tmp_path / "model.pt2"
    names = [f"{root}/archive_version", f"{root}/extra/name"]
    model.write_bytes(_zip_bytes(names, {names[0]: b"2\n", names[1]: b"m"}))
    return read_pytorch_pt2(model).provenance


@pytest.mark.parametrize("root", _HOSTILE)
def test_pt2_root_prefix_forges_no_segment(tmp_path: Path, root: str) -> None:
    (tmp_path / "b").mkdir()
    (tmp_path / "h").mkdir()
    benign = _key_sets(_pt2_provenance(tmp_path / "b", "mdl"))
    provenance = _pt2_provenance(tmp_path / "h", root)

    # The root is part of the member's location in the name's claim.
    assert benign["name"] >= {"Location", "Source"}
    assert _key_sets(provenance) == benign
    assert all(_BIDI not in value for value in provenance.values())


# ---------------------------------------------------------------------------
# Dependency originator: the repository URL
# ---------------------------------------------------------------------------

_URL = "https://github.com/o/r"
_FILE = "AUTHORS"
_TAILS = [
    "/a | Evidence: not_measured | Reason: over-cap",
    "/a; Field: b",
    "/a\nb",
    "/a\u202eb",
]
_TAIL_IDS = ["forged-segments", "semicolon-field", "newline", "bidi"]


def _attribution_outputs(repo_url: str) -> tuple[str, str, str]:
    """What a repository URL reaches after a fetch and after a failed one:
    the fetched text's ``attribution_text`` entry, the failed fetch's
    outcome string and the sentence composed in its place."""
    fetched = attribution(repo_url, _FILE, AuthorsFile("loc", None, "Jane Doe\n"))
    failed = attribution(
        repo_url,
        _FILE,
        AuthorsFile("loc", None, None, failure=REASON_DOWNLOAD_NETWORK_FAILED),
    )
    claim = deps_originator.dependency_author_claim("PyPI JSON API", "pkg")
    with patch.object(deps_originator, "emit_provenance", autospec=True) as emit:
        deps_originator._emit_originator_provenance(  # pylint: disable=protected-access
            MagicMock(spec=spdx3.software_Package), 1, claim, [fetched, failed],
            MagicMock(), "doc", "uuid", MagicMock(), None, None,
        )  # fmt: skip
    entry = str(emit.call_args.kwargs["provenance"]["attribution_text"])
    (outcome,) = emit.call_args.kwargs["source_outcome"]
    return entry, outcome_string(outcome), failed.text


def _parts(value: str) -> frozenset[str]:
    return frozenset(part.partition(": ")[0] for part in value.split(" | "))


@pytest.mark.parametrize("tail", _TAILS, ids=_TAIL_IDS)
def test_originator_repo_url_forges_no_segment(tail: str) -> None:
    """A hostile repository URL forges no key in the fetched text's claim
    (its ``Container``) or the failed fetch's outcome, and no line or
    control in either, nor in the composed sentence."""
    benign = _attribution_outputs(_URL)
    entry, outcome, sentence = _attribution_outputs(_URL + tail)

    assert _keys(ClaimText(entry)) == _keys(ClaimText(benign[0]))
    assert _parts(outcome) == _parts(benign[1])
    assert all(_BIDI not in text for text in (entry, outcome, sentence))
    assert "\n" not in entry
    assert "\n" not in outcome


def test_originator_repo_url_credential_is_masked(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A credential in the repository URL reaches neither the claim, the
    outcome, the composed sentence nor stderr."""
    outputs = _attribution_outputs("https://user:tok123secret@github.com/o/r")
    assert all("tok123secret" not in text for text in outputs)
    assert all("://***:***@github.com/o/r" in text for text in outputs)
    assert "tok123secret" not in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Declared dependency: its requirement text
# ---------------------------------------------------------------------------


def _declared(tmp_path: Path, requirement: str) -> tuple[list[dict[str, str]], str]:
    """Each ``declared_constraint`` Annotation entry of a project declaring
    *requirement*, and every element comment, joined."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f"dependencies = [{json.dumps(requirement)}]\n",
        encoding="utf-8",
    )
    sbom = generate_project_sbom(
        tmp_path, offline=True, provenance=ProvenanceConfig(detail="full")
    )
    graph = json.loads(sbom)["@graph"]
    entries = [
        found["declared_constraint"]
        for found in (
            statement_entries(json.loads(element["statement"]))
            for element in graph
            if element.get("type") == "Annotation"
        )
        if "declared_constraint" in found
    ]
    return entries, "\n".join(element.get("comment", "") for element in graph)


def test_dependency_marker_forges_no_segment(tmp_path: Path) -> None:
    """A PEP 508 marker's string literal can hold a ``|``: the declared
    text is no entry (no element holds it), so nothing of it is written."""
    marker = 'foo; os_name == "x | Evidence: not_measured | Reason: over-cap"'
    entries, comments = _declared(tmp_path, marker)

    assert entries == []
    assert "over-cap" not in comments and "not_measured" not in comments


@pytest.mark.parametrize(
    ("requirement", "text"),
    [
        ("foo>=1", "foo>=1"),
        ("pkg @ https://x/p.whl", "https://x/p.whl"),
        ('foo; python_version < "3.11" and sys_platform == "win32"', "win32"),
        ('foo; os_name == "a:b"', "a:b"),
        ('foo; os_name == "a: b | Evidence: not_measured"', "Evidence: not_measured"),
    ],
    ids=["benign", "url", "marker", "marker-colon", "hostile"],
)
def test_requirement_text_is_no_entry(
    tmp_path: Path, requirement: str, text: str
) -> None:
    """Requirement text is no entry, whatever ``:`` it holds (ruled
    2026-12-08: an entry is about a value the SBOM holds)."""
    entries, comments = _declared(tmp_path, requirement)

    assert entries == []
    assert text not in comments
