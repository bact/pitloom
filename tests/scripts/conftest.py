# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Fixtures for testing the helper scripts under ``scripts/``.

The scripts are not an importable package (they also run standalone on the
GitHub Actions runner), so each is loaded by file path.
"""

import importlib
import importlib.util
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"


@pytest.fixture(name="scripts_dir")
def scripts_dir_fixture() -> Path:
    """The repository's ``scripts/`` directory."""
    return SCRIPTS_DIR


@pytest.fixture(name="load_script")
def load_script_fixture() -> Callable[[str], ModuleType]:
    """Return a loader: ``load_script("action/python_probe")``."""

    def load(name: str) -> ModuleType:
        path = SCRIPTS_DIR / f"{name}.py"
        module_name = "scripts_" + name.replace("/", "_")
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        # NamedTuple/dataclass resolution needs the module registered.
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    return load


@pytest.fixture(name="mcc")
def mcc_fixture(scripts_dir: Path, tmp_path: Path) -> Iterator[dict[str, ModuleType]]:
    """The order-matrix modules, loaded as the runner loads them (their
    directory first on ``sys.path``), with fixtures under *tmp_path*."""
    checks_dir = scripts_dir / "manual_cli_checks"
    names = {p.stem for p in checks_dir.glob("_*.py")}
    previous = {name: sys.modules.pop(name, None) for name in names}
    sys.path.insert(0, str(checks_dir))
    try:
        mods = {
            name: importlib.import_module(name)
            for name in (
                "_fixtures",
                "_harness",
                "_order_capture",
                "_order_fixtures",
                "_order_gen",
                "_order_invariants",
                "_order_known",
                "_order_ops",
                "_checks_order",
            )
        }
        mods["_fixtures"].install(mods["_fixtures"].Fixtures(tmp_path / "fx"))
        yield mods
    finally:
        sys.path.remove(str(checks_dir))
        for name in names:
            sys.modules.pop(name, None)
            restore = previous[name]
            if restore is not None:
                sys.modules[name] = restore


_SWEEP_MODULES = (
    "_sweep_corpus",
    "_sweep_cases",
    "_sweep_targets",
    "_sweep_sbom",
    "_sweep_diff",
    "_sweep_files",
    "_sweep_run",
    "_sweep_trials",
    "_sweep_counters",
    "_sweep_probes",
    "_sweep_probe_headers",
    "_sweep_probe_texts",
    "_sweep_wheels",
    "_sweep_search",
    "_sweep_lines",
    "_sweep_stated",
    "_sweep_typed",
    "_sweep_typed_report",
)


@pytest.fixture(name="sweep")
def sweep_fixture(scripts_dir: Path) -> Iterator[dict[str, ModuleType]]:
    """The harness modules, loaded as its runner loads them (their
    directory first on ``sys.path``)."""
    folder = str(scripts_dir / "licence_sweep")
    sys.path.insert(0, folder)
    try:
        yield {name: importlib.import_module(name) for name in _SWEEP_MODULES}
    finally:
        sys.path.remove(folder)
        for name in [n for n in sys.modules if n.startswith("_sweep_")]:
            del sys.modules[name]


_CS_MODULES = (
    "_cs_constants",
    "_cs_facts",
    "_cs_diff",
    "_cs_writers",
    "_cs_shapes",
    "_cs_synthetic",
    "_cs_network",
    "_cs_corpus",
    "_cs_run",
    "_cs_report",
)


@pytest.fixture(name="content_sweep")
def content_sweep_fixture(scripts_dir: Path) -> Iterator[dict[str, ModuleType]]:
    """The content-facts sweep modules (``scripts/content_sweep``), loaded
    as its runner loads them, and its ``__main__`` as ``main``."""
    saved = list(sys.path)
    folder = scripts_dir / "content_sweep"
    sys.path[:0] = [str(folder), str(scripts_dir / "licence_sweep")]
    loaded: dict[str, ModuleType] = {}
    try:
        for name in _CS_MODULES:
            loaded[name] = importlib.import_module(name)
        spec = importlib.util.spec_from_file_location(
            "content_sweep_main", folder / "__main__.py"
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {folder}")
        module = importlib.util.module_from_spec(spec)
        sys.modules["content_sweep_main"] = module
        spec.loader.exec_module(module)
        loaded["main"] = module
        yield loaded
    finally:
        sys.path[:] = saved
        for name in [n for n in sys.modules if n.startswith(("_cs_", "_sweep_"))]:
            del sys.modules[name]
        sys.modules.pop("content_sweep_main", None)


@pytest.fixture(name="mods")
def outcome_mods_fixture(content_sweep: dict[str, ModuleType]) -> SimpleNamespace:
    """The outcome modules, loaded as their siblings are."""
    assert "_cs_facts" in content_sweep
    names = ("cases", "classes", "driver", "inputs", "main", "read")
    return SimpleNamespace(
        **{name: importlib.import_module(f"_cs_outcome_{name}") for name in names}
    )


_REMOTE_MODULES = (
    "_cs_project_rules",
    "_cs_project_main",
    "_cs_remote_env",
    "_cs_remote_records",
    "_cs_remote_rules",
    "_cs_remote_classify",
    "_cs_remote_conflict",
    "_cs_remote_hub",
    "_cs_remote_pypi",
    "_cs_remote_git",
    "_cs_remote_corpus",
    "_cs_remote_fake",
    "_cs_remote_main",
    "_cs_remote_driver",
)


@pytest.fixture(name="remote_sweep")
def remote_sweep_fixture(
    content_sweep: dict[str, ModuleType],
) -> dict[str, ModuleType]:
    """The sweep's modules with those of its remote-route mode
    (``--remote``); unloaded with :func:`content_sweep_fixture`."""
    loaded = dict(content_sweep)
    for name in _REMOTE_MODULES:
        loaded[name] = importlib.import_module(name)
    return loaded


_RELEASE_MODULES = (
    *("read", "diff", "rules", "report", "seen", "trace", "corpus", "cli_driver"),
)


@pytest.fixture(name="rs")
def release_sweep_fixture(
    remote_sweep: dict[str, ModuleType], scripts_dir: Path
) -> Iterator[SimpleNamespace]:
    """The release sweep's modules (``scripts/release_sweep``), loaded as its
    runner loads them, and its ``__main__`` as ``main``."""
    assert "_cs_run" in remote_sweep
    folder = scripts_dir / "release_sweep"
    sys.path.insert(0, str(folder))  # content_sweep_fixture puts the path back
    try:
        held = {n: importlib.import_module(f"_rs_{n}") for n in _RELEASE_MODULES}
        spec = importlib.util.spec_from_file_location(
            "release_sweep_main", folder / "__main__.py"
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {folder}")
        module = importlib.util.module_from_spec(spec)
        sys.modules["release_sweep_main"] = module
        spec.loader.exec_module(module)
        yield SimpleNamespace(**held, main=module)
    finally:
        for name in [n for n in sys.modules if n.startswith(("_rs_", "release_"))]:
            del sys.modules[name]


_REVIEW_MODULES = (
    *("load", "stand_in", "files", "build", "read", "run", "check", "rules", "report"),
    *("coverage", "questions", "graph", "spdx", "secret"),
)


@pytest.fixture(name="mr")
def message_review_fixture(
    remote_sweep: dict[str, ModuleType], scripts_dir: Path
) -> Iterator[SimpleNamespace]:
    """The message review's modules (``scripts/message_review``), loaded as
    its runner loads them."""
    assert "_cs_run" in remote_sweep
    folder = scripts_dir / "message_review"
    sys.path.insert(0, str(folder))  # content_sweep_fixture puts the path back
    try:
        held = {n: importlib.import_module(f"_mr_{n}") for n in _REVIEW_MODULES}
        spec = importlib.util.spec_from_file_location(
            "message_review_main", folder / "__main__.py"
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {folder}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield SimpleNamespace(**held, main=module)
    finally:
        for name in [n for n in sys.modules if n.startswith("_mr_")]:
            del sys.modules[name]
