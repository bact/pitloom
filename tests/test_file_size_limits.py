# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The file-size ratchet: an authored text file stays within the soft limit
(500 lines, 30 KiB), and a file listed in the baseline may not grow.

A new file over the limit fails: split it. A listed file that grew fails:
split it, or raise its line in the baseline in the same change. A listed
file back within the limit fails as stale: delete its line.

See also: ``tests/fixtures/file-size/README.md`` (the baseline and its scope).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE = REPO_ROOT / "tests" / "fixtures" / "file-size" / "baseline.txt"
SOFT_LINES = 500
HARD_BYTES = 30 * 1024
SUFFIXES = frozenset({".cfg", ".ini", ".md", ".py", ".sh", ".toml", ".yaml", ".yml"})
#: A changelog grows by nature; the archive is frozen.
EXEMPT = frozenset({"CHANGELOG.md", "CHANGELOG-archive.md"})


def in_scope(path: str) -> bool:
    """Whether ``path`` (repository-relative, ``/``-separated) is authored
    text: fixture data is exempt, a fixture README is not."""
    if path in EXEMPT or Path(path).suffix not in SUFFIXES:
        return False
    return not path.startswith("tests/fixtures/") or path.endswith("/README.md")


def line_count(data: bytes) -> int:
    """Lines as ``wc -l`` counts them, plus an unterminated last line."""
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def byte_size(data: bytes) -> int:
    """Bytes with LF line ends, as Git stores the file: a Windows checkout
    writes CRLF, one byte more a line."""
    return len(data.replace(b"\r\n", b"\n"))


def over_limit(data: bytes) -> bool:
    """Whether ``data`` exceeds the soft line limit or the byte limit."""
    return line_count(data) > SOFT_LINES or byte_size(data) > HARD_BYTES


def parse_baseline(text: str) -> dict[str, int]:
    """``<lines> <path>`` lines; ``#`` comments and blank lines skipped."""
    rows = (ln.split(maxsplit=1) for ln in text.splitlines())
    return {r[1]: int(r[0]) for r in rows if r and not r[0].startswith("#")}


def problems(sizes: dict[str, bytes], baseline: dict[str, int]) -> list[str]:
    """Every rule broken by ``sizes`` (path -> content) under ``baseline``."""
    out = []
    for path in sorted(sizes):
        data, ceiling = sizes[path], baseline.get(path)
        lines = line_count(data)
        if ceiling is None and over_limit(data):
            out.append(f"{path}: {lines} lines, {byte_size(data)} bytes: split it")
        elif ceiling is not None and lines > ceiling:
            out.append(f"{path}: grew to {lines} lines (baseline {ceiling})")
        elif ceiling is not None and not over_limit(data):
            out.append(f"{path}: within the limit: delete its baseline line")
    out.extend(
        f"{p}: in the baseline, not in the tree" for p in baseline.keys() - sizes.keys()
    )
    return out


def repository_files() -> list[str]:
    """Tracked and untracked, not ignored, files of the repository."""
    git = shutil.which("git")
    if git is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("not a Git checkout")
    out = subprocess.run(  # noqa: S603
        [git, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    ).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def test_repository_files_stay_within_the_ratchet() -> None:
    sizes = {
        p: (REPO_ROOT / p).read_bytes()
        for p in repository_files()
        if in_scope(p) and (REPO_ROOT / p).is_file()
    }
    assert len(sizes) > 1000  # the scan finds the tree
    found = problems(sizes, parse_baseline(BASELINE.read_text(encoding="utf-8")))
    assert not found, "\n".join(found)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("src/pitloom/core/x.py", True),
        ("docs/a.md", True),
        ("action.yml", True),
        ("tests/fixtures/huggingface-hub/README.md", True),
        ("tests/fixtures/real-world-locks/x/pylock.toml", False),
        ("tests/fixtures/x/a.py", False),
        ("CHANGELOG.md", False),
        ("docs/CHANGELOG.md", True),
        ("docs/poster.pdf", False),
        ("LICENSE", False),
    ],
    ids=[
        "src",
        "doc",
        "action",
        "fixture-readme",
        "fixture-toml",
        "fixture-py",
        "changelog",
        "nested-changelog",
        "binary",
        "no-suffix",
    ],
)
def test_in_scope(path: str, expected: bool) -> None:
    assert in_scope(path) is expected


@pytest.mark.parametrize(
    ("data", "expected"),
    [(b"", 0), (b"a", 1), (b"a\n", 1), (b"a\nb", 2), (b"a\r\nb\r\n", 2)],
    ids=["empty", "unterminated", "one", "two", "crlf"],
)
def test_line_count(data: bytes, expected: int) -> None:
    assert line_count(data) == expected


LIMIT = b"x\n" * SOFT_LINES
OVER = LIMIT + b"x\n"
WIDE = b"x" * (HARD_BYTES + 1)


@pytest.mark.parametrize(
    ("sizes", "baseline", "expected"),
    [
        ({"a.py": LIMIT}, {}, []),
        ({"a.py": b"x" * HARD_BYTES}, {}, []),
        ({"a.py": (b"x" * 1023 + b"\r\n") * 30}, {}, []),  # 30720 bytes as LF
        ({"a.py": OVER}, {}, ["a.py: 501 lines, 1002 bytes: split it"]),
        ({"a.py": WIDE}, {}, [f"a.py: 1 lines, {HARD_BYTES + 1} bytes: split it"]),
        ({"a.py": OVER}, {"a.py": 501}, []),
        ({"a.py": OVER}, {"a.py": 500}, ["a.py: grew to 501 lines (baseline 500)"]),
        ({"a.py": WIDE}, {"a.py": 1}, []),
        (
            {"a.py": LIMIT},
            {"a.py": 600},
            ["a.py: within the limit: delete its baseline line"],
        ),
        ({}, {"a.py": 600}, ["a.py: in the baseline, not in the tree"]),
    ],
    ids=[
        "at-limit",
        "at-bytes",
        "crlf-at-bytes",
        "over-lines",
        "over-bytes",
        "listed",
        "grew",
        "listed-bytes",
        "stale",
        "gone",
    ],
)
def test_problems(
    sizes: dict[str, bytes], baseline: dict[str, int], expected: list[str]
) -> None:
    assert problems(sizes, baseline) == expected


def test_parse_baseline_skips_comments_and_blank_lines() -> None:
    text = "# lines path\n\n12 a b.md\n3 c.py\n"
    assert parse_baseline(text) == {"a b.md": 12, "c.py": 3}


def test_baseline_is_sorted_by_path() -> None:
    paths = list(parse_baseline(BASELINE.read_text(encoding="utf-8")))
    assert paths == sorted(paths)
