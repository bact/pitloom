# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message ratchet: the number of emission sites in ``src/pitloom`` that
say no catalogued message (no `` [code]``) may only fall, per module and in
total.

A new uncoded site raises its module's count and fails the first test: give
the message a code in :mod:`pitloom.messages`. A coded or removed site lowers
the count below the baseline and fails it too, so the gain is written down:
regenerate the baseline (the failure says how) and commit it.

See also: ``scripts/message_inventory/`` (the tool and what counts),
``tests/fixtures/message-inventory/`` (the baseline),
``tests/scripts/message_inventory/`` (the tool's own tests).
"""

from __future__ import annotations

import ast
import importlib
import os
import subprocess
import sys
from typing import Any

import pytest

from tests._message_inventory import REPO_ROOT, load

#: Sites already coded: (file, emitter) of the Git LFS pointer families, of
#: ``over-cap`` (the catalogue's helper, a wrapper of it, and the raises), of
#: the model-stub causes (the scan's lines, the single-file refusal, the
#: missing libraries, the parameter count), of an unreadable file or an
#: unlistable directory, and of what the SBOM of a path or a Git URL reads.
CODED_SITES = [
    ("src/pitloom/core/lfs_pointer.py", "emit"),
    ("src/pitloom/core/lfs_pointer.py", "raise"),
    ("src/pitloom/extract/scanner.py", "emit"),
    ("src/pitloom/extract/scanner.py", "warn_over_cap"),
    ("src/pitloom/extract/authors.py", "warn_field_cap"),
    ("src/pitloom/extract/_wheel_license_files.py", "warn_archive_member_over_cap"),
    ("src/pitloom/extract/project/_sdist_scan.py", "warn_archive_member_over_cap"),
    ("src/pitloom/extract/project/sdist.py", "raise"),
    ("src/pitloom/extract/remote/_git_run.py", "raise"),
    ("src/pitloom/extract/ai_model/reader.py", "raise"),
    ("src/pitloom/extract/model_target.py", "raise"),
    ("src/pitloom/extract/remote/huggingface.py", "raise"),
    ("src/pitloom/cli/commands/utils.py", "print_error"),
    ("src/pitloom/core/_models_wheel_build_subprocess.py", "raise"),
    ("src/pitloom/extract/_file_headers.py", "raise"),
    ("src/pitloom/extract/ai_model/parameter_count.py", "emit"),
    ("src/pitloom/assemble/spdx3/_ai_package.py", "emit"),
    ("src/pitloom/core/_models_wheel.py", "warn_file_unreadable"),
    ("src/pitloom/core/_models_wheel_unlistable.py", "warn_dir_unlistable"),
    ("src/pitloom/core/dataset_hash.py", "warn_dir_unlistable"),
    ("src/pitloom/extract/lock/_lock_io.py", "warn_file_unreadable"),
    ("src/pitloom/extract/model_target.py", "emit"),
    ("src/pitloom/extract/remote/git_target.py", "raise"),
    ("src/pitloom/extract/project/reader.py", "raise"),
    ("src/pitloom/cli/commands/_remote.py", "emit"),
    ("src/pitloom/extract/_model_named.py", "raise"),
    ("src/pitloom/core/_models_wheel_clone.py", "emit"),
]


@pytest.fixture(name="records", scope="module")
def records_fixture() -> list[dict[str, Any]]:
    """Every emission site of the repository's own ``src/pitloom``."""
    return load().inventory(REPO_ROOT)  # type: ignore[no-any-return]


def test_no_module_gains_or_silently_loses_an_uncoded_site(
    records: list[dict[str, Any]],
) -> None:
    mi = load()
    text = (REPO_ROOT / mi.BASELINE_PATH).read_text(encoding="utf-8")
    problems = mi.compare(mi.parse_baseline(text), mi.uncoded_counts(records))
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    ("file", "emitter"),
    CODED_SITES,
    ids=[
        "emit",
        "raise",
        "scanner-emit",
        "over-cap",
        "over-cap-wrapper",
        "over-cap-archive-wheel",
        "over-cap-archive-scan",
        "over-cap-sdist",
        "over-cap-git",
        "model-refusal",
        "model-file-refusal",
        "hub-library",
        "validate-library",
        "build-library",
        "magika-library",
        "parameter-count",
        "hyperparameter",
        "file-scan",
        "file-discovery",
        "dataset-dir",
        "lock-file",
        "target-choice",
        "git-target",
        "project-not-found",
        "config-unsafe",
        "named-file",
        "outside-repository",
    ],
)
def test_the_tool_sees_the_catalogued_sites_as_coded(
    records: list[dict[str, Any]], file: str, emitter: str
) -> None:
    sites = [r for r in records if r["file"] == file and r["emitter"] == emitter]
    assert any(r["coded"] for r in sites)
    assert any(load().in_scope(r) for r in sites if r["coded"])


def test_every_over_cap_call_is_a_coded_site_in_scope(
    records: list[dict[str, Any]],
) -> None:
    """The catalogue's helper says ``over-cap`` at every call, a wrapper's
    call too: each is a site the ratchet counts, and coded, so no count
    rose when the helper moved into the catalogue."""
    helpers = ("warn_over_cap", "warn_field_cap", "warn_archive_member_over_cap")
    sites = [r for r in records if r["helper"] in helpers]
    assert len(sites) > 30  # the scan finds them
    assert all(r["coded"] and load().in_scope(r) for r in sites)


def test_every_call_of_a_read_failure_helper_is_a_coded_site_in_scope(
    records: list[dict[str, Any]],
) -> None:
    """A catalogue helper that says its message through ``emit`` codes each
    caller's line: ``warn_file_unreadable`` and ``warn_dir_unlistable``,
    called from every module that reads a project's, a dataset's or a
    registry's files, each a site the ratchet counts."""
    helpers = ("warn_file_unreadable", "warn_dir_unlistable")
    sites = [r for r in records if r["helper"] in helpers]
    assert len({r["file"] for r in sites}) > 12  # the scan finds them
    assert all(r["coded"] and load().in_scope(r) for r in sites)


@pytest.mark.parametrize(
    "file", ["src/pitloom/core/evidence.py", "src/pitloom/core/claim_entry.py"]
)
def test_a_programming_error_is_out_of_scope(
    records: list[dict[str, Any]], file: str
) -> None:
    """An ``InternalError`` raise is no message to a user: the ratchet does
    not count it, and the baseline does not rise for it."""
    internal = [
        r
        for r in records
        if r["file"] == file and r.get("exc_class") == "InternalError"
    ]
    assert internal and not any(load().in_scope(r) for r in internal)


def test_an_os_error_rebuilt_from_the_systems_words_is_detail(
    records: list[dict[str, Any]],
) -> None:
    """The two ``PermissionError`` raises of the atomic SBOM writer rebuild
    the system's own errno and description (rule R-a): the detail of the
    ``file-unwritable`` line its caller says, out of scope; the only such
    raises of the tree, of any ``OSError`` class, so a new one (perhaps
    with a text of its own the rule misses) is looked at."""
    rebuilt = [
        (r["file"], r["exc_class"]) for r in records if load().is_os_error_rebuilt(r)
    ]
    assert sorted(rebuilt) == [("src/pitloom/_sbom_io.py", "PermissionError")] * 2
    assert all(
        load().reach(r) == "detail" for r in records if load().is_os_error_rebuilt(r)
    )


def _calls_of(name: str) -> set[str]:
    """The modules of ``src/pitloom`` (POSIX, under it) that call *name*."""
    root = REPO_ROOT / "src" / "pitloom"
    found = set()
    for path in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Call) and name in (
                getattr(node.func, "id", None),
                getattr(node.func, "attr", None),
            ):
                found.add(path.relative_to(root).as_posix())
    return found


def test_a_model_readers_raise_reaches_a_user_only_through_the_scan(
    records: list[dict[str, Any]],
) -> None:
    """Why a raise in ``extract/ai_model/`` (its dispatch aside) is detail,
    out of scope: only the scan's guard calls the dispatch, ``read_ai_model``,
    and
    only the dispatch's registry (``_reader_registry.py``, which only the
    dispatch imports) names a reader, so what a reader raises is the
    ``<error>`` of the scanner's ``model-unreadable`` line (or turned into
    ``library-missing``)."""
    assert _calls_of("read_ai_model") == {"extract/_model_file_read.py"}
    readers = {
        f"read_{name}"
        for name in (
            "crfsuite",
            "fasttext",
            "gguf",
            "hdf5",
            "keras",
            "numpy",
            "onnx",
            "pytorch",
            "pytorch_pt2",
            "safetensors",
        )
    }
    root = REPO_ROOT / "src" / "pitloom"
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_bytes())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        rel = path.relative_to(root).as_posix()
        if names & readers:
            assert rel == "extract/ai_model/_reader_registry.py", rel
        if "pitloom.extract.ai_model._reader_registry" in imported:
            assert rel == "extract/ai_model/reader.py", rel
    mi = load()
    sites = [r for r in records if r["file"].startswith(mi.READER_PACKAGE)]
    raised = [r for r in sites if r["emitter"] == "raise"]
    assert len(raised) > 30  # the scan finds them
    for record in raised:
        dispatch = record["file"] == mi.READER_DISPATCH
        assert (mi.reach(record) == "detail") is not dispatch, record["line"]


def test_the_documented_command_runs_the_ratchet() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.message_inventory", "--check"],
        cwd=REPO_ROOT,
        env={**os.environ, "PYTHONUTF8": "1"},
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    assert done.stdout == b""


@pytest.mark.parametrize(
    ("file", "function", "kind", "emitter", "template"),
    [
        (
            "src/pitloom/cli/commands/utils.py",
            "cli_error_handler.wrapper",
            "exception",
            "print_error",
            None,
        ),
        (
            "src/pitloom/cli/parser.py",
            "_LoomParser.error",
            "argparse",
            "print_error",
            None,
        ),
        (
            "src/pitloom/extract/_licenseid_relay.py",
            "say",
            "prefixed",
            "log_once",
            "licenseid: %s",
        ),
        (
            "src/pitloom/core/_models_wheel_setuptools_relay.py",
            "_say_stderr",
            "prefixed",
            "logging.log",
            "setuptools stderr: %s",
        ),
        (
            "src/pitloom/core/_models_wheel_poetry_relay.py",
            "_say_stderr",
            "prefixed",
            "logging.warning",
            "poetry-core: %s",
        ),
        (
            "src/pitloom/extract/ai_model/pytorch.py",
            "_relay_fickling_stderr",
            "prefixed",
            "logging.warning",
            "fickling: %s",
        ),
        (
            "src/pitloom/enrich/provenance_kit/_kit_stderr.py",
            "_relay_stderr_line",
            "prefixed",
            "logging.log",
            "provenancekit: %s",
        ),
        (
            "src/pitloom/cli/commands/utils.py",
            "report_error_line",
            "exception-param",
            "print_error",
            None,
        ),
        (
            "src/pitloom/plugins/hatch.py",
            "_report_failure",
            "exception-param",
            "print_error",
            None,
        ),
    ],
    ids=[
        "handler",
        "parser",
        "licenseid",
        "setuptools",
        "poetry-core",
        "fickling",
        "provenancekit",
        "reporter",
        "hook",
    ],
)
def test_the_nine_relays_say_no_text_of_their_own(
    records: list[dict[str, Any]],
    file: str,
    function: str,
    kind: str,
    emitter: str,
    template: str | None,
) -> None:
    """The command handler, the per-wheel reporter and the build hook's
    failure line say an exception's own text and code, the parser
    argparse's, the ``licenseid: ``, ``setuptools stderr: ``,
    ``poetry-core: ``, ``fickling: `` and ``provenancekit: `` relays those
    tools' own words: none counts, known by the code's shape, not by a bare
    ``%s`` template. They are the only relays, so no other line leaves the
    count this way."""
    relays = [(r["file"], r["function"], r["relays"]) for r in records if r["relays"]]
    assert (file, function, kind) in relays and len(relays) == 9
    (site,) = [r for r in records if (r["file"], r["function"]) == (file, function)]
    assert site["emitter"] == emitter and not load().in_scope(site)
    if kind == "prefixed":  # not left out as a bare "%s" passthrough
        scope = importlib.import_module(f"{load().__name__}._scope")
        assert site["template"] == template
        assert not scope.PASSTHROUGH_PAT.match(site["template"])


def test_every_library_site_names_a_raise_of_the_tree(
    records: list[dict[str, Any]],
) -> None:
    """Each ``LIBRARY_SITES`` entry is a raise of the tree, a library
    caller's misuse, so no entry outlives its code (a renamed function or a
    reworded text would leave its raise counted, and its entry stale); a
    user-reachable raise beside one (``--build-timeout 0``, a registry file
    past ``MAX_ID_NUMBER``) is not library."""
    scope = importlib.import_module(f"{load().__name__}._scope")
    raising = {
        scope.library_site_key(r)
        for r in records
        if r["emitter"] == "raise" and load().reach(r) == "library"
    }
    assert scope.LIBRARY_SITES <= raising
    beside = {
        (r["function"], r["exc_class"]): load().reach(r)
        for r in records
        if r["emitter"] == "raise"
        and r["function"] in ("validate_build_timeout", "IdRegistry._mint_id")
    }
    assert beside[("validate_build_timeout", "_out_of_range")] == "ERROR(raise)"
    assert beside[("IdRegistry._mint_id", "CodedValueError")] == "ERROR(raise)"
