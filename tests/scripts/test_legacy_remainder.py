# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``scripts/legacy_remainder``, the report of what still uses the
old provenance machinery.

See also: ``working-docs/implementation/legacy-remainder-report.md``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib
import importlib.util
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.platform  # it reads files and paths

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = REPO_ROOT / "scripts" / "legacy_remainder"
NAME = "legacy_remainder"
Run = Callable[..., tuple[int, list[str], str]]
LINE_RE = re.compile(
    r"^FILE=\S+ ITEM=[A-Z]\d NAME=\S.* USE=(import|call|ref|def|string) LINE=\d+$"
)

SEEDED = {
    "pkg/imports.py": (
        "from pitloom.core.provenance import provenance_source\n"
        "from pitloom.core import legacy_entry\n"
        "from pitloom.core.claim import _legacy_methods\n"
        "import pitloom.core.legacy_licence_entry\n"
    ),
    "pkg/uses.py": (
        "import x\n"
        "x.LegacyForm\n"
        "x.parse_provenance_value('s')\n"
        "d = {'legacy': 1, 'Role': 2}\n"
        "FIELDS = 'fields/1'\n"
    ),
    "pkg/alias.py": (
        "from x import record_legacy_claim as rlc\n"
        "rlc(1)\n"
        "async def read_provenance_comment_line(): ...\n"
    ),
    "pkg/defs.py": ("class LegacyForm:\n    pass\n\n\nPLAIN_FORM = LegacyForm()\n"),
    "pkg/silent.py": (
        "# provenance_source LegacyForm legacy\n"
        "s = 'provenance_source(LegacyForm) legacy fields/1x'\n"
        "n = 3\n"
        "def other(): ...\n"
    ),
    "pkg/strings.py": (
        "'Source: a docstring'\n"
        "def f(x):\n"
        "    'Method: a docstring'\n"
        "    'Source: a | Method: a bare string'\n"
        "    return f'Source: {x} | Field: k'\n"
        "ONE = 'Method: m'\n"
        "NOT = 'see Source: x', 'Source:x', 'Kind: card | Basis: declared'\n"
    ),
    "pkg/conflict.py": "c = UntypedConflict(legacy_role(None), 'conflict/1')\n",
    "pkg/newer_rows.py": (
        "from x import CONFLICT_SCHEMA_URL, ConflictCandidate, LegacyEntry\n"
        "build_conflict_annotation(joined_notes(1), provenance_notes(2))\n"
        "provenance_record(3)\n"
        "S = 'a | Normalized-From: b'\n"
        "D = 'Deprecated-License-Id: d | Evidence: e | Role: f', 'Note: g', 'File: h'\n"
    ),
    "pkg/broken.py": "def (:\n",
    "pkg/nul.py": "x = 1\x00\n",
}


@pytest.fixture(name="lr", scope="module")
def lr_fixture() -> ModuleType:
    """The package, loaded by path as ``legacy_remainder`` (relative imports,
    no ``scripts`` package on ``sys.path``)."""
    spec = importlib.util.spec_from_file_location(
        NAME,
        PACKAGE_DIR / "__init__.py",
        submodule_search_locations=[str(PACKAGE_DIR)],
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[NAME] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(name="run")
def run_fixture(lr: ModuleType, capsys: pytest.CaptureFixture[str]) -> Run:
    main = importlib.import_module(f"{lr.__name__}.__main__").main

    def run(*argv: str) -> tuple[int, list[str], str]:
        code = main(list(argv))
        out, err = capsys.readouterr()
        return code, out.splitlines(), err

    return run


@pytest.fixture(name="tree")
def tree_fixture(tmp_path: Path) -> Path:
    for name, text in SEEDED.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
    return tmp_path


def _records(lines: list[str]) -> list[tuple[str, str, str, str, str]]:
    found = []
    for line in lines:
        match = re.fullmatch(
            r"FILE=(\S+) ITEM=(\S+) NAME=(\S+) USE=(\S+) LINE=(\d+)", line
        )
        assert match is not None, line
        path, item, name, use, number = match.groups()
        found.append((Path(path).name, item, name, use, number))
    return found


def test_seeded_tree(run: Run, tree: Path) -> None:
    code, lines, err = run("--root", str(tree))
    assert code == 0
    got = _records(lines)
    assert got == [
        ("alias.py", "L3", "record_legacy_claim", "import", "1"),
        ("alias.py", "L3", "record_legacy_claim", "call", "2"),
        ("alias.py", "C2", "read_provenance_comment_line", "def", "3"),
        ("conflict.py", "K4", "UntypedConflict", "call", "1"),
        ("conflict.py", "M3", "conflict/1", "string", "1"),
        ("conflict.py", "K4", "legacy_role", "call", "1"),
        ("defs.py", "L3", "LegacyForm", "def", "1"),
        ("defs.py", "L3", "LegacyForm", "call", "5"),
        ("defs.py", "L3", "PLAIN_FORM", "def", "5"),
        ("imports.py", "L1", "provenance_source", "import", "1"),
        ("imports.py", "L3", "legacy_entry", "import", "2"),
        ("imports.py", "L4", "_legacy_methods", "import", "3"),
        ("imports.py", "L3", "legacy_licence_entry", "import", "4"),
        ("newer_rows.py", "M3", "CONFLICT_SCHEMA_URL", "import", "1"),
        ("newer_rows.py", "K4", "ConflictCandidate", "import", "1"),
        ("newer_rows.py", "L3", "LegacyEntry", "import", "1"),
        ("newer_rows.py", "M3", "build_conflict_annotation", "call", "2"),
        ("newer_rows.py", "L2", "joined_notes", "call", "2"),
        ("newer_rows.py", "L2", "provenance_notes", "call", "2"),
        ("newer_rows.py", "L2", "provenance_record", "call", "3"),
        ("newer_rows.py", "L1", "Normalized-From:", "string", "4"),
        ("newer_rows.py", "L1", "Deprecated-License-Id:", "string", "5"),
        ("newer_rows.py", "L1", "Evidence:", "string", "5"),
        ("newer_rows.py", "L1", "File:", "string", "5"),
        ("newer_rows.py", "L1", "Note:", "string", "5"),
        ("newer_rows.py", "L1", "Role:", "string", "5"),
        ("strings.py", "L1", "Field:", "string", "5"),
        ("strings.py", "L1", "Source:", "string", "5"),
        ("strings.py", "L1", "Method:", "string", "6"),
        ("uses.py", "L3", "LegacyForm", "ref", "2"),
        ("uses.py", "L2", "parse_provenance_value", "call", "3"),
        ("uses.py", "L8", "Role", "string", "4"),
        ("uses.py", "L5", "legacy", "string", "4"),
        ("uses.py", "M1", "fields/1", "string", "5"),
    ]
    assert err.count("WARNING: FILE=") == 2
    assert "broken.py: not scanned (SyntaxError)" in err
    assert re.search(r"nul\.py: not scanned \((ValueError|SyntaxError)\)", err)
    assert "INFO: 34 references in 10 files scanned" in err
    assert "INFO: ITEM=L3 REFERENCES=9" in err
    assert all(LINE_RE.match(line) for line in lines)


def test_order_is_stable(run: Run, tree: Path) -> None:
    first = run("--root", str(tree), "--root", str(tree / "pkg"))[1]
    second = run("--root", str(tree / "pkg"), "--root", str(tree))[1]
    assert first == second
    keys = [(r[0], int(r[4])) for r in _records(first)]
    assert keys == sorted(keys)  # per file name here (one folder): line order


def test_single_file_and_undecodable(run: Run, tmp_path: Path) -> None:
    good = tmp_path / "one.py"
    good.write_bytes(b"\xef\xbb\xbfLegacyForm\n")  # a BOM is not an error
    assert run("--root", str(good))[1] != []
    (tmp_path / "bad.py").write_bytes(b"\xff\xfe = 1\n")
    code, lines, err = run("--root", str(tmp_path))
    assert code == 0 and len(lines) == 1
    assert "bad.py: not scanned (UnicodeDecodeError)" in err


def test_unreadable_file(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")

    def refuse(self: Path) -> bytes:
        raise PermissionError(13, "denied")

    monkeypatch.setattr(Path, "read_bytes", refuse)
    code, lines, err = run("--root", str(tmp_path))
    assert (code, lines) == (0, [])
    assert "a.py: not scanned (PermissionError)" in err


@pytest.mark.parametrize("where", ["root", "inside"])
def test_fixtures_never_read(run: Run, tmp_path: Path, where: str) -> None:
    hostile = tmp_path / "tests" / "fixtures" / "aimodels"
    hostile.mkdir(parents=True)
    (hostile / "a.py").write_text("LegacyForm\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("LegacyForm\n", encoding="utf-8")
    if where == "root":
        code, lines, err = run("--root", str(hostile))
        assert (code, lines) == (2, [])
        assert "ERROR: a root under tests/fixtures is refused" in err
    else:
        code, lines, _ = run("--root", str(tmp_path))
        assert code == 0 and len(lines) == 1 and "b.py" in lines[0]


@pytest.mark.parametrize(
    "argv",
    [["--root", "no/such/dir"], ["--bogus"]],
    ids=["missing-root", "bad-option"],
)
def test_bad_argument(run: Run, argv: list[str]) -> None:
    code, lines, _ = run(*argv)
    assert (code, lines) == (2, [])


def test_help_exits_zero(run: Run) -> None:
    assert run("--help")[0] == 0


def test_the_exemption_does_not_depend_on_the_current_directory(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    here = tmp_path / "pitloom" / "core"
    here.mkdir(parents=True)
    (here / "lock_origin.py").write_text("x = 'Source: a'\n", encoding="utf-8")
    monkeypatch.chdir(here)
    assert run("--root", "lock_origin.py")[1] == []


_WORDS_USED = "DECLARED\nevidence.DECLARED\ncm.NOT_MEASURED\n"


@pytest.mark.parametrize(
    ("file", "head", "want"),
    [
        (
            "a.py",
            "from pitloom.core.evidence import DECLARED",
            [("import", "1"), ("ref", "2")],
        ),
        ("a.py", "from pitloom.core import evidence", [("ref", "3")]),
        ("a.py", "from pitloom.core import evidence as cm", [("ref", "4")]),
        ("a.py", "from pitloom.core.claim import DECLARED", []),
        ("a.py", "from pitloom.core import claim as cm", []),
        ("pitloom/core/evidence.py", "DECLARED = 1", [("def", "1"), ("ref", "2")]),
        ("pitloom/core/claim/_vocab.py", "DECLARED = 1", []),
    ],
    ids=["name", "module", "alias", "claim", "claim-module", "its-own", "vocab"],
)
def test_an_evidence_word_counts_by_where_it_is_from(
    run: Run, tmp_path: Path, file: str, head: str, want: list[tuple[str, str]]
) -> None:
    """The claim model has three of the words too."""
    target = tmp_path / file
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{head}\n{_WORDS_USED}", encoding="utf-8")
    found = _records(run("--root", str(target))[1])
    assert [record[3:] for record in found] == want
    assert {record[1] for record in found} <= {"L7"}


def test_a_file_whose_strings_are_no_old_segment(
    run: Run, lr: ModuleType, tmp_path: Path
) -> None:
    """Its strings are left out, its other rows count, and it is a file of
    the tree; the same text in any other file counts."""
    names = importlib.import_module(f"{lr.__name__}._names")
    assert names.NO_OLD_SEGMENT
    for file in (*names.NO_OLD_SEGMENT, "pitloom/other.py"):
        target = tmp_path / file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x = 'Source: a', 'Role', LegacyForm\n", encoding="utf-8")
        found = [record[2] for record in _records(run("--root", str(target))[1])]
        extra = ["Source:"] if file == "pitloom/other.py" else []
        assert found == ["LegacyForm", "Role", *extra]
        assert not extra or not (REPO_ROOT / "src" / file).exists()
        assert extra or (REPO_ROOT / "src" / file).is_file()


def test_table_rows_cite_an_inventory_item(lr: ModuleType) -> None:
    assert lr.ROWS
    for row in lr.ROWS:
        assert re.fullmatch(r"[LVCKM]\d", row.item), row
    assert len({(row.kind, row.text) for row in lr.ROWS}) == len(lr.ROWS)


def test_only_the_credential_check_reads_an_old_form(run: Run) -> None:
    """The check reads the files of 0.25.2; nothing else of ``src`` does."""
    code, lines, err = run()
    assert code == 0 and lines
    assert all(LINE_RE.match(line) for line in lines)
    check = "FILE=src/pitloom/export/_spdx3_credentials/"
    assert [line for line in lines if not line.startswith(check)] == []
    assert "files scanned" in err


def test_default_root_is_src(run: Run) -> None:
    _, lines, _ = run()
    assert lines and all(line.startswith("FILE=src/") for line in lines)


def test_module_entry_point(tree: Path) -> None:
    done = subprocess.run(
        [sys.executable, "-m", "scripts.legacy_remainder", "--root", str(tree)],
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
        timeout=120,
    )
    out = done.stdout.decode("utf-8")
    assert done.returncode == 0 and out.count("\n") == 34
    assert all(LINE_RE.match(line) for line in out.splitlines())


def test_fixtures_never_listed(
    run: Run, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hostile = tmp_path / "tests" / "fixtures" / "hostile"
    hostile.mkdir(parents=True)
    (hostile / "x.py").write_text("LegacyForm\n", encoding="utf-8")
    (tmp_path / "tests" / "b.py").write_text("LegacyForm\n", encoding="utf-8")
    (tmp_path / "tests" / "a.py").write_text("LegacyForm\n", encoding="utf-8")
    (tmp_path / "tests" / "c.txt").write_text("LegacyForm\n", encoding="utf-8")
    real = os.scandir

    def scandir(path: str | Path = "."):  # type: ignore[no-untyped-def]
        if "fixtures" in Path(path).parts:
            raise AssertionError(f"listed {path}")
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)
    code, lines, err = run("--root", str(tmp_path / "tests"))
    assert code == 0 and "WARNING" not in err
    assert [Path(r[0]).name for r in _records(lines)] == ["a.py", "b.py"]


@pytest.mark.parametrize(
    "source",
    ["x = " + "(" * 5000, "x = " + "+".join(["1"] * 30000)],
    ids=["parens", "binop"],
)
def test_too_deep_source_warns(run: Run, tmp_path: Path, source: str) -> None:
    (tmp_path / "deep.py").write_text(source + "\n", encoding="utf-8")
    code, lines, err = run("--root", str(tmp_path))
    assert (code, lines) == (0, [])
    assert err.count("WARNING: FILE=") == 1
    assert "deep.py: not scanned (" in err


def test_link_into_fixtures_skipped(run: Run, tmp_path: Path) -> None:
    target = tmp_path / "tests" / "fixtures" / "x.py"
    target.parent.mkdir(parents=True)
    target.write_text("LegacyForm\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    try:
        (tmp_path / "src" / "link.py").symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not available")
    code, lines, _ = run("--root", str(tmp_path / "src"))
    assert (code, lines) == (0, [])
