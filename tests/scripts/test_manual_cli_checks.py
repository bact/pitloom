# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Keeps ``scripts/manual_cli_checks`` runnable, and its CLI matrix
complete: a new subcommand or option the matrix plan does not classify
fails here, in every CI run, not only when someone runs the checks.
"""

import importlib
import importlib.util
import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

from tests.build_and_read_shared import pitloom_subprocess_env


def _run(scripts_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = pitloom_subprocess_env()
    env.pop("PITLOOM_DEBUG", None)
    return subprocess.run(  # nosec B603
        [sys.executable, str(scripts_dir / "manual_cli_checks"), *args],
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )


def test_lists_unique_check_ids(scripts_dir: Path) -> None:
    result = _run(scripts_dir, "--list")
    assert result.returncode == 0, result.stderr
    ids = [line.split()[0] for line in result.stdout.splitlines()]
    assert len(ids) == len(set(ids)), "duplicate check ids"
    # Non-vacuous: every kind of check is registered.
    for expected in (
        "1",
        "B1",
        "S1",
        "M/completeness",
        "M/project/debug/--debug+PITLOOM_DEBUG=0",
    ):
        assert expected in ids


def test_matrix_plan_covers_the_cli_and_fast_checks_pass(scripts_dir: Path) -> None:
    result = _run(
        scripts_dir,
        "--only",
        "M/completeness,1,B7,M/project/debug/*,M/*/target/*",
        "-j",
        "4",
        "-v",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS  M/completeness" in result.stdout
    # The remote targets' refusals run offline; their fetches need --network.
    assert "PASS  M/project/target/file-link" in result.stdout
    assert "SKIP  M/project/target/git-url " in result.stdout
    assert " 0 fail" in result.stdout.splitlines()[-1]


# `manual_cli_checks` is not an importable package -- like `__main__.py`
# itself, `_matrix.py` and its siblings do plain `import _fixtures` /
# `from _harness import ...`, resolved by having their own directory
# first on `sys.path` (as running `python scripts/manual_cli_checks`
# does). Load them that way here too, restoring `sys.path`/`sys.modules`
# afterwards so this doesn't leak into other tests.
_MATRIX_SIBLINGS = (
    "_matrix",
    "_matrix_run",
    "_matrix_commands",
    "_matrix_plan",
    "_matrix_targets",
    "_harness",
    "_fixtures",
)


@dataclass(frozen=True)
class _MatrixEnv:
    """The ``_matrix``/``_harness`` sibling modules, loaded in-process."""

    matrix: ModuleType
    harness: ModuleType
    targets: ModuleType
    run: ModuleType


@pytest.fixture(name="matrix_env")
def matrix_env_fixture(scripts_dir: Path) -> Iterator[_MatrixEnv]:
    checks_dir = str(scripts_dir / "manual_cli_checks")
    path_added = checks_dir not in sys.path
    if path_added:
        sys.path.insert(0, checks_dir)
    previous = {name: sys.modules.pop(name, None) for name in _MATRIX_SIBLINGS}
    try:
        yield _MatrixEnv(
            importlib.import_module("_matrix"),
            importlib.import_module("_harness"),
            importlib.import_module("_matrix_targets"),
            importlib.import_module("_matrix_run"),
        )
    finally:
        for name in _MATRIX_SIBLINGS:
            sys.modules.pop(name, None)
            restore = previous[name]
            if restore is not None:
                sys.modules[name] = restore
        if path_added:
            sys.path.remove(checks_dir)


# Only ("loom", "--debug") is the case under test; ("sub", "--offline")
# just needs *some* plan entry so it does not itself show up as missing.
_PARENT_OPTION_PLAN = {
    ("loom", "--debug"): "group:offline",
    ("sub", "--offline"): "group:offline",
}


@pytest.mark.parametrize(
    ("subcommand_declares_offline", "expect_covered"),
    [
        pytest.param(False, False, id="no-subcommand-runs-the-group"),
        pytest.param(True, True, id="one-subcommand-runs-the-group"),
    ],
)
def test_completeness_needs_a_subcommand_to_actually_run_the_group(
    matrix_env: _MatrixEnv,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    subcommand_declares_offline: bool,
    expect_covered: bool,
) -> None:
    """``M/completeness`` (``_cell_completeness`` in ``_matrix.py``) must
    treat a parent-parser-only option (e.g. ``loom``'s ``--debug``, which
    runs no cells of its own) as covered only while some subcommand's own
    cells actually run the group it maps to -- not merely because the
    parent itself has no ``Command`` entry (b167dfe).

    ``--offline`` stands in as the group here: ``_group_cells``'s debug
    cells run unconditionally for every ``Command``, so the real
    ``debug`` group can never exercise the "nobody runs it" branch this
    guards against.
    """
    surface = {
        "loom": [["--debug"]],
        "sub": [["--offline"]] if subcommand_declares_offline else [],
    }
    mx = matrix_env.matrix.Matrix(surface)
    monkeypatch.setattr(
        matrix_env.matrix,
        "COMMANDS",
        [matrix_env.matrix.Command("sub", lambda _fx, _cell: [], "stdout")],
    )
    monkeypatch.setattr(
        matrix_env.matrix,
        "plan_for",
        lambda cmd, opt: _PARENT_OPTION_PLAN.get((cmd, opt)),
    )
    # White-box: the completeness rule has no public entry point of its
    # own, and running it for real means a full `loom` invocation per
    # cell -- exactly what this synthetic matrix avoids.
    run = matrix_env.matrix._cell_completeness(mx)  # pylint: disable=protected-access
    ctx = matrix_env.harness.Context(work=tmp_path, network=False, verbose=False)

    if expect_covered:
        run(ctx)  # does not raise: "loom: --debug" is reported as covered
    else:
        with pytest.raises(matrix_env.harness.CheckFailed, match=r"loom: --debug"):
            run(ctx)


_REFUSAL = (
    "ERROR: URL=https://x/: network access is forbidden (offline mode); "
    "nothing fetched [offline-unusable]\n"
)
_OTHER_REFUSAL = (
    "ERROR: URL=https://x/: PyPI is read over https only; "
    "give the https:// URL [pypi-url-invalid]\n"
)
_BLOCKED = "NETGUARD: blocked connect\n"


@pytest.mark.parametrize(
    ("expectation", "network", "returncode", "stderr", "writes", "passes"),
    [
        ("refuses:[offline-unusable]", False, 1, _REFUSAL, False, True),
        ("refuses:[offline-unusable]", False, 0, _REFUSAL, False, False),
        ("refuses:[offline-unusable]", False, 1, _OTHER_REFUSAL, False, False),
        ("refuses:[offline-unusable]", False, 1, _REFUSAL, True, False),
        ("refuses:[offline-unusable]", False, 1, _BLOCKED + _REFUSAL, False, False),
        ("refuses:[offline-unusable]", True, 1, _BLOCKED + _REFUSAL, False, True),
        ("writes", True, 0, "", True, True),
        ("writes", True, 1, "", True, False),
        ("writes", True, 0, "", False, False),
        ("written", True, 0, "", True, False),
    ],
    ids=[
        "refused",
        "exit-0",
        "other-text",
        "wrote",
        "network-attempt",
        "network-cell",
        "writes",
        "writes-exit-1",
        "nothing-written",
        "unknown-expectation",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_target_cell_checks_exit_text_output_and_network(
    matrix_env: _MatrixEnv,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    expectation: str,
    network: bool,
    returncode: int,
    stderr: str,
    writes: bool,
    passes: bool,
) -> None:
    """A target cell (``_matrix_targets.py``) passes only when the run did
    what the cell expects, behind the network guard unless it is a network
    cell; ``loom`` itself is stood in for."""
    targets, harness = matrix_env.targets, matrix_env.harness
    guards: list[str] = []

    def run_loom(*args: str, cwd: Path, bootstrap: str) -> object:
        guards.append(bootstrap)
        if writes:
            (cwd / "out.json").write_text('{"@graph": [{}]}', encoding="utf-8")
        return harness.Result(list(args), returncode, "", stderr, 0.0)

    monkeypatch.setattr(targets, "run_loom", run_loom)
    cell = targets.TargetCell("wheel", "t", ("https://x/",), expectation, network)
    run = targets.cell_target(cell)
    ctx = harness.Context(work=tmp_path, network=network, verbose=False)
    if passes:
        run(ctx)
    else:
        with pytest.raises(harness.CheckFailed):
            run(ctx)
    assert guards in ([], ["" if network else harness.NETGUARD])


def test_every_target_cell_is_registered_with_a_known_expectation(
    matrix_env: _MatrixEnv,
) -> None:
    """Every cell's expectation is one the runner knows, its id unique, and
    a cell without the network is a refusal (nothing to fetch)."""
    targets = matrix_env.targets
    cells = targets.TARGET_CELLS
    assert {c.expect.partition(":")[0] for c in cells} <= set(targets.EXPECTATIONS)
    assert all(c.network or c.expect.startswith("refuses:") for c in cells)
    checks = list(targets.target_checks())
    assert len({c.check_id for c in checks}) == len(cells)
    assert [c.network for c in checks] == [c.network for c in cells]


_OVERLONG = "ERROR: " + "x" * 70000
_RELAY = "ERROR: loom generate: spdx3-validate: a finding"


@pytest.mark.parametrize(
    ("stderr", "allow", "passes"),
    [
        pytest.param("WARNING: own words\n", (), False, id="uncoded"),
        pytest.param("WARNING: own words\n", (r"own w",), True, id="allowed"),
        pytest.param("WARNING: own words\n", (r"other",), False, id="not-allowed"),
        pytest.param("WARNING: own words\r\n", (), False, id="uncoded-crlf"),
        pytest.param("INFO: KEY=VALUE\n", (), True, id="detail"),
        pytest.param("INFO: KEY=VALUE\r\n", (), True, id="detail-crlf"),
        pytest.param(f"{_RELAY}\n", (), True, id="framed-relay"),
        pytest.param(f"{_OVERLONG}\n", (), False, id="overlong"),
        pytest.param(f"{_OVERLONG}\n", (r"^ERROR: x",), True, id="overlong-allowed"),
        pytest.param("usage: loom [-h]\n", (), False, id="untagged"),
        pytest.param("usage: loom [-h]\n", (r"usage",), False, id="untagged-allowed"),
        pytest.param("DEBUG: step\n", (), False, id="debug-not-asked"),
        pytest.param("NETGUARD: blocked connect\n", (), True, id="guard-line-skipped"),
    ],
)
def test_expect_tagged_reads_each_line_with_line_kind(
    matrix_env: _MatrixEnv, stderr: str, allow: tuple[str, ...], passes: bool
) -> None:
    """An ``uncoded`` or ``overlong`` line fails ``expect_tagged`` unless an
    *allow* regex matches it; an untagged line fails whatever *allow* says;
    a ``-v`` detail and a framed relay pass, a CRLF line end too."""
    harness = matrix_env.harness
    result = harness.Result(["x"], 0, "", stderr, 0.0)
    if passes:
        harness.expect_tagged(result, allow=allow)
    else:
        with pytest.raises(harness.CheckFailed, match="stderr lines"):
            harness.expect_tagged(result, allow=allow)


@pytest.mark.parametrize(
    ("stderr", "debug", "passes"),
    [
        pytest.param("WARNING: own words\n", False, False, id="uncoded"),
        pytest.param("WARNING: own words\n", True, False, id="uncoded-debug-run"),
        pytest.param("INFO: KEY=VALUE\r\n", False, True, id="detail-crlf"),
        pytest.param(f"{_RELAY}\n", False, True, id="framed-relay"),
        pytest.param(f"{_OVERLONG}\n", False, False, id="overlong"),
        pytest.param("usage: loom [-h]\n", False, False, id="untagged"),
        pytest.param("DEBUG: step\n", False, False, id="debug-line-in-plain-run"),
        pytest.param("DEBUG: step\n", True, True, id="debug-line-in-debug-run"),
    ],
)
def test_universal_fails_on_uncoded_and_overlong_lines(
    matrix_env: _MatrixEnv, stderr: str, debug: bool, passes: bool
) -> None:
    """The matrix's universal invariant reads lines the same way; a
    ``DEBUG:`` line is fine only in a debug run."""
    harness = matrix_env.harness
    result = harness.Result(["x"], 0, "", stderr, 0.0)
    if passes:
        matrix_env.run.universal(result, debug=debug)
    else:
        with pytest.raises(harness.CheckFailed, match="stderr lines"):
            matrix_env.run.universal(result, debug=debug)


def test_child_env_makes_pythonpath_absolute(
    matrix_env: _MatrixEnv, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Checks run ``loom`` in scratch dirs: a relative ``PYTHONPATH=src``
    must still select the runner's ``pitloom``, not fall back to one the
    interpreter has installed from another checkout."""
    base = tmp_path.resolve()
    (base / "pkgs").mkdir()
    (base / "pkgs" / "mcc_probe_mod.py").write_text("", encoding="utf-8")
    other = base / "other"
    other.mkdir()
    monkeypatch.chdir(base)
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(["pkgs", "", str(other)]))

    env = matrix_env.harness.child_env()

    # An empty entry is the current directory, for Python as for abspath().
    assert env["PYTHONPATH"].split(os.pathsep) == [
        str(base / "pkgs"),
        str(base),
        str(other),
    ]
    proc = subprocess.run(  # nosec B603
        [sys.executable, "-c", "import mcc_probe_mod; print(mcc_probe_mod.__file__)"],
        env=env,
        cwd=other,
        capture_output=True,
        text=True,
        check=True,
    )
    assert Path(proc.stdout.strip()).resolve() == base / "pkgs" / "mcc_probe_mod.py"
    # An empty PYTHONPATH adds nothing; it must not become the cwd.
    monkeypatch.setenv("PYTHONPATH", "")
    assert matrix_env.harness.child_env()["PYTHONPATH"] == ""


@pytest.fixture(name="runner")
def runner_fixture(scripts_dir: Path) -> Iterator[ModuleType]:
    """The runner's ``__main__.py`` loaded in-process (its ``main()`` not
    run), restoring ``sys.path``/``sys.modules`` as ``matrix_env`` does."""
    checks_dir = scripts_dir / "manual_cli_checks"
    # "__main__" is pytest's own entry module: never pop it.
    names = {
        path.stem for path in checks_dir.glob("_*.py") if path.stem != "__main__"
    } | {"mcc_runner"}
    previous = {name: sys.modules.pop(name, None) for name in names}
    sys.path.insert(0, str(checks_dir))
    try:
        spec = importlib.util.spec_from_file_location(
            "mcc_runner", checks_dir / "__main__.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(checks_dir))
        for name in names:
            sys.modules.pop(name, None)
            restore = previous[name]
            if restore is not None:
                sys.modules[name] = restore


@pytest.mark.parametrize(
    ("where", "init", "error"),
    [
        pytest.param(None, None, None, id="same-pitloom"),
        # Relative: made absolute by child_env(), so it cannot miss.
        pytest.param("pythonpath", "__version__ = '0'\n", "not this", id="other"),
        # Our cwd is not the checks' cwd: a copy there is not what they import.
        pytest.param("cwd", "__version__ = '0'\n", None, id="copy-in-cwd"),
        pytest.param("pythonpath", "raise ImportError\n", "not importable", id="bad"),
    ],
)
def test_runner_refuses_a_pitloom_other_than_its_own(
    runner: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    where: str | None,
    init: str | None,
    error: str | None,
) -> None:
    """The matrix plan reads ``INERT`` from the runner's own ``pitloom``;
    checks run against another copy must not start."""
    # The runner's own src first: pytest's `pythonpath` reaches only this
    # process, and an installed copy must not stand in for it. Resolved
    # before chdir, as the runner resolves it before any check.
    src_dir = str(Path(runner.pitloom.__file__).resolve().parents[1])
    inherited = os.pathsep.join(
        p for p in (src_dir, runner.child_env().get("PYTHONPATH", "")) if p
    )
    monkeypatch.setenv("PYTHONPATH", inherited)
    monkeypatch.chdir(tmp_path)
    if where is not None:
        package = tmp_path / ("fake" if where == "pythonpath" else ".") / "pitloom"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(str(init), encoding="utf-8")
    if where == "pythonpath":
        monkeypatch.setenv(
            "PYTHONPATH", os.pathsep.join(p for p in ("fake", inherited) if p)
        )

    if error is None:
        # pylint: disable-next=protected-access
        location = runner._pitloom_location()
        _, _, found = location.partition(" ")
        assert Path(found).resolve() == Path(runner.pitloom.__file__).resolve()
    else:
        with pytest.raises(SystemExit, match=error):
            # pylint: disable-next=protected-access
            runner._pitloom_location()
