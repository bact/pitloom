# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract.env.read_environment()."""

import json
import subprocess
from collections.abc import Sequence
from importlib.metadata import version as dist_version
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core import claim as cm
from pitloom.extract import env as env_module
from pitloom.extract.env import read_environment
from pitloom.messages import code_of
from tests._assembling import build_deployed
from tests.id_registry.package_ids_base import make_doc


def _fake_pipdeptree_result(
    tree: Sequence[object],
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=["pipdeptree", "--json"],
        returncode=0,
        stdout=json.dumps(tree),
        stderr="",
    )


def test_read_environment_provenance_distinguishes_synthetic_from_tool() -> None:
    """name/version are Pitloom's own synthetic root, not something
    pipdeptree reported -- only dependencies is genuinely sourced from it."""
    tree = [{"package": {"key": "requests", "package_name": "requests"}}]
    with patch(
        "pitloom.extract.env.run_timed", return_value=_fake_pipdeptree_result(tree)
    ):
        metadata, returned_tree, *_ = read_environment()

    assert metadata.name == "deployed-environment"
    assert returned_tree == tree
    for field in ("name", "version", "description"):
        assert metadata.provenance[field] == "stand-in-root"
    assert metadata.provenance["dependencies"] == cm.claim_string(
        env_module.tree_claim()
    )


def test_read_environment_pipdeptree_missing_raises() -> None:
    """A missing pipdeptree executable surfaces as a clear RuntimeError."""
    with patch(
        "pitloom.extract.env.run_timed", side_effect=FileNotFoundError("pipdeptree")
    ):
        try:
            read_environment()
        except RuntimeError as exc:
            assert "pipdeptree" in str(exc)
        else:
            raise AssertionError("expected RuntimeError")


FIXTURES = Path(__file__).parent.parent / "fixtures" / "pipdeptree"
_JSON_FIXTURE = FIXTURES / "requests-2.34.2.json"
_JSON_TREE_FIXTURE = FIXTURES / "requests-2.34.2.json-tree.json"


def _result_of(stdout: bytes | str) -> subprocess.CompletedProcess[Any]:
    return subprocess.CompletedProcess(
        args=["pipdeptree", "--json"], returncode=0, stdout=stdout, stderr=b""
    )


def test_read_environment_runs_flat_json_not_json_tree() -> None:
    """The assembler consumes ``--json``; ``--json-tree`` is another shape."""
    with patch(
        "pitloom.extract.env.run_timed",
        return_value=_result_of(_JSON_FIXTURE.read_bytes()),
    ) as run:
        read_environment()

    argv = run.call_args.args[0]
    assert argv[1:] == ["-m", "pipdeptree", "--json"]


def test_read_environment_real_json_output() -> None:
    """Captured real ``pipdeptree --json`` output is accepted as is."""
    with patch(
        "pitloom.extract.env.run_timed",
        return_value=_result_of(_JSON_FIXTURE.read_bytes()),
    ):
        tree = read_environment().tree

    assert [n["package"]["key"] for n in tree] == [
        "certifi",
        "charset-normalizer",
        "idna",
        "requests",
        "urllib3",
    ]
    requests = next(n for n in tree if n["package"]["key"] == "requests")
    assert [d["key"] for d in requests["dependencies"]] == [
        "certifi",
        "charset-normalizer",
        "idna",
        "urllib3",
    ]


def test_read_environment_rejects_real_json_tree_output() -> None:
    """The old ``--json-tree`` shape is a read failure, not "unknown"."""
    with patch(
        "pitloom.extract.env.run_timed",
        return_value=_result_of(_JSON_TREE_FIXTURE.read_bytes()),
    ):
        with pytest.raises(RuntimeError, match="pipdeptree output is not its"):
            read_environment()


_MALFORMED = {
    "not-a-list": b'{"package": {"key": "a"}}',
    "node-not-a-dict": b'["a"]',
    "no-package": b'[{"key": "a", "dependencies": []}]',
    "package-not-a-dict": b'[{"package": "a"}]',
    "key-not-a-string": b'[{"package": {"key": 1}}]',
    "dependencies-not-a-list": b'[{"package": {"key": "a"}, "dependencies": {}}]',
    "dependency-without-key": (
        b'[{"package": {"key": "a"}, "dependencies": [{"package_name": "b"}]}]'
    ),
    "invalid-json": b"Traceback (most recent call last)",
    "empty": b"",
    "invalid-utf8": b"[\xff]",
}


@pytest.mark.parametrize("stdout", _MALFORMED.values(), ids=_MALFORMED.keys())
def test_read_environment_malformed_output_raises(stdout: bytes) -> None:
    """``environment-unreadable``, a ``RuntimeError`` as before: not JSON, or
    JSON that is not the flat list."""
    with patch("pitloom.extract.env.run_timed", return_value=_result_of(stdout)):
        with pytest.raises(RuntimeError, match="^pipdeptree output is not") as caught:
            read_environment()
    assert code_of(caught.value) == "environment-unreadable"


@pytest.mark.parametrize(
    ("stdout", "why"),
    [
        (b"[" * 1_000_000, "arrays and objects nested too deeply"),
        (b"[" + b"9" * 5000 + b"]", "an integer of too many digits"),
    ],
    ids=["deep", "digits"],
)
def test_read_environment_output_over_a_parser_limit_is_coded(
    stdout: bytes, why: str
) -> None:
    with patch("pitloom.extract.env.run_timed", return_value=_result_of(stdout)):
        with pytest.raises(RuntimeError) as caught:
            read_environment()
    assert str(caught.value) == f"pipdeptree output not parsed; {why}"
    assert code_of(caught.value) == "environment-unreadable"


def test_read_environment_empty_list_is_an_empty_environment() -> None:
    """Zero packages is a valid answer, not a read failure."""
    with patch("pitloom.extract.env.run_timed", return_value=_result_of(b"[]")):
        tree = read_environment().tree

    assert tree == []


def test_read_environment_accepts_utf8_bom() -> None:
    with patch(
        "pitloom.extract.env.run_timed", return_value=_result_of(b"\xef\xbb\xbf[]")
    ):
        tree = read_environment().tree

    assert tree == []


@pytest.mark.parametrize(
    "error",
    [
        subprocess.CalledProcessError(1, ["pipdeptree"]),
        PermissionError("denied"),
    ],
    ids=["nonzero-exit", "oserror"],
)
def test_read_environment_run_failure_raises(error: Exception) -> None:
    with patch("pitloom.extract.env.run_timed", side_effect=error):
        with pytest.raises(RuntimeError, match="run pipdeptree|pipdeptree exited"):
            read_environment()


def test_read_environment_run_failure_names_the_stderr_cause() -> None:
    error = subprocess.CalledProcessError(
        1, ["pipdeptree"], stderr=b"Traceback ...\nNo module named pipdeptree\n"
    )
    with patch("pitloom.extract.env.run_timed", side_effect=error):
        with pytest.raises(RuntimeError, match="No module named pipdeptree"):
            read_environment()


@pytest.mark.parametrize("brk", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_read_environment_masks_the_stderr_before_it_picks_the_last_line(
    brk: str,
) -> None:
    """Split first, the last line would hold the end of the password."""
    stderr = f"x\nsee https://u:S3cr{brk}3tPw99x@h/x\n".encode()
    error = subprocess.CalledProcessError(1, ["pipdeptree"], stderr=stderr)
    with patch("pitloom.extract.env.run_timed", side_effect=error):
        with pytest.raises(RuntimeError) as raised:
            read_environment()
    text = str(raised.value)
    assert "S3cr" not in text and "3tPw99x" not in text
    assert "see https://***:***@h/x" in text


def test_read_environment_orders_packages_and_dependencies_by_key() -> None:
    """Output order is pipdeptree's, so it is fixed here, not assumed."""

    def pkg(key: str, deps: tuple[str, ...] = ()) -> dict[str, Any]:
        return {
            "package": {"key": key, "installed_version": "1"},
            "dependencies": [{"key": d} for d in deps],
        }

    shuffled = [pkg("zeta", ("y", "b")), pkg("alpha"), pkg("mid")]
    with patch(
        "pitloom.extract.env.run_timed",
        return_value=_result_of(json.dumps(shuffled).encode()),
    ):
        tree = read_environment().tree

    keys = [n["package"]["key"] for n in tree]
    assert keys == ["alpha", "mid", "zeta"]
    assert keys != [n["package"]["key"] for n in shuffled]
    assert [d["key"] for d in tree[2]["dependencies"]] == ["b", "y"]


def test_read_environment_live_names_installed_packages() -> None:
    """Real pipdeptree on this interpreter: no ``unknown`` package."""
    tree = read_environment().tree

    names = [n["package"].get("package_name") for n in tree]
    assert names
    assert "unknown" not in names
    pytest_node = next(n for n in tree if n["package"]["key"] == "pytest")
    assert pytest_node["package"]["installed_version"] == dist_version("pytest")


def test_read_environment_breaks_key_ties_by_version_then_name() -> None:
    nodes = [
        {"package": {"key": "a", "installed_version": "2", "package_name": "A"}},
        {"package": {"key": "a", "installed_version": "1", "package_name": "b"}},
        {"package": {"key": "a", "installed_version": "1", "package_name": "A"}},
    ]
    with patch(
        "pitloom.extract.env.run_timed",
        return_value=_result_of(json.dumps(nodes).encode()),
    ):
        tree = read_environment().tree

    assert [
        (n["package"]["installed_version"], n["package"]["package_name"]) for n in tree
    ] == [
        ("1", "A"),
        ("1", "b"),
        ("2", "A"),
    ]


def test_the_tree_and_each_package_are_claims() -> None:
    """The root's ``dependencies`` is Pitloom's own finding in pipdeptree's
    report (``sbom-tool``, ``measured``, ``derived``, no technique); each
    package's ``dependency`` is a matched requirement when another package
    requires it, else Pitloom's finding (the root's edge), through the
    real routes."""
    tree: list[dict[str, Any]] = [
        {
            "package": {"key": "a", "package_name": "A_b", "installed_version": "1"},
            "dependencies": [{"key": "b"}],
        },
        {"package": {"key": "b", "package_name": "b", "installed_version": "1"}},
        {"package": {"key": "c", "installed_version": "1"}},
    ]
    with patch(
        "pitloom.extract.env.run_timed", return_value=_fake_pipdeptree_result(tree)
    ):
        metadata = read_environment().metadata
    exporter = build_deployed(make_doc(name="env"), tree, offline=True)

    root = env_module.tree_claim()
    assert metadata.provenance["dependencies"] == cm.claim_string(root)
    assert root.source == cm.SourceRef(label="pipdeptree", kind=cm.KIND_ENVIRONMENT)
    assert (root.asserter, root.method, root.technique, root.basis) == (
        cm.SBOM_TOOL,
        cm.DERIVED,
        None,
        cm.MEASURED,
    )
    statements = [
        json.loads(str(o.statement))
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Annotation)
    ]
    fields = {
        s["field"]["name"]["package"]: s["field"]
        for s in statements
        if "name" in s.get("field", {})
    }
    # A mixed-case name written PEP 503: Change form; the other as read.
    assert fields["a-b"]["name"]["change"] == ["form"]
    assert "change" not in fields["b"]["name"]
    assert "change" not in fields["c"]["name"]  # no package_name: the key
    assert fields["b"]["dependency"]["technique"] == "installed-requirement-match"
    assert (
        fields["b"]["dependency"]["method"],
        fields["b"]["dependency"]["basis"],
    ) == (
        "matched",
        "detected",
    )
    assert "technique" not in fields["a-b"]["dependency"]
    assert fields["a-b"]["dependency"]["method"] == "derived"
