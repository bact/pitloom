# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``scripts/action/pitloom-install.sh`` against a stub ``python``.

No network and no real pip: the stub records the ``pip install`` spec and
answers the version query, so only the script's own decisions are tested.
"""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest

if TYPE_CHECKING:
    from tests.scripts.action.conftest import StubBin

# Stub env: STUB_LOG (file recording pip calls), STUB_PIP_EXIT,
# STUB_VERSION, STUB_VERSION_EXIT, STUB_CRLF (end version line with CRLF).
PYTHON_STUB = """\
case "$1" in
  -c)
    [ "${3:-}" = pip ] || exit 0
    shift 2
    echo "$*" >> "${STUB_LOG}"
    printf '%s' "${STUB_PIP_OUTPUT:-}" >&2; exit "${STUB_PIP_EXIT:-0}" ;;
  *check_version_consistency.py)
    [ "${STUB_VERSION_EXIT:-0}" = 0 ] || exit 1
    if [ -n "${STUB_CRLF:-}" ]; then
      printf '%s\\r\\n' "${STUB_VERSION-1.2.3}"
    else
      echo "${STUB_VERSION-1.2.3}"
    fi ;;
esac
"""


class _Run(NamedTuple):
    returncode: int
    stdout: str
    pip_calls: list[str]


@pytest.fixture(name="run_install")
def run_install_fixture(
    stub_bin: "StubBin", tmp_path: Path, scripts_dir: Path
) -> Callable[..., _Run]:
    """Return ``run(extras, version, *, with_loom, with_python, **stub_env)``."""
    log = tmp_path / "pip.log"
    stub_bin.link("tr")
    script = scripts_dir / "action" / "pitloom-install.sh"

    def run(
        extras: str,
        version: str,
        *,
        with_loom: bool = True,
        with_python: bool = True,
        **stub_env: str,
    ) -> _Run:
        if with_python:
            stub_bin.add("python", PYTHON_STUB)
        if with_loom:
            stub_bin.add("loom", "")
        result = stub_bin.run(
            [str(script)],
            PL_EXTRAS=extras,
            PL_VERSION=version,
            STUB_LOG=str(log),
            **stub_env,
        )
        calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return _Run(result.returncode, result.stdout + result.stderr, calls)

    return run


def test_empty_version_installs_the_checkout_version(
    run_install: Callable[..., _Run],
) -> None:
    result = run_install("", "", STUB_VERSION="4.5.6")
    assert result.returncode == 0
    assert result.pip_calls == ["pip install pitloom==4.5.6"]
    assert "::notice::" in result.stdout
    assert "4.5.6" in result.stdout


def test_blank_version_is_treated_as_empty(run_install: Callable[..., _Run]) -> None:
    result = run_install("", "  ", STUB_VERSION="4.5.6")
    assert result.returncode == 0
    assert result.pip_calls == ["pip install pitloom==4.5.6"]


def test_windows_crlf_in_derived_version_is_stripped(
    run_install: Callable[..., _Run],
) -> None:
    result = run_install("", "", STUB_VERSION="4.5.6", STUB_CRLF="1")
    assert result.returncode == 0
    assert result.pip_calls == ["pip install pitloom==4.5.6"]
    assert "\r" not in result.stdout


def test_empty_version_with_extras(run_install: Callable[..., _Run]) -> None:
    result = run_install("ai,content-type", "")
    assert result.pip_calls == ["pip install pitloom[ai,content-type]==1.2.3"]


@pytest.mark.parametrize(
    ("version", "spec"),
    [
        ("0.18.1", "pitloom==0.18.1"),
        (">=0.18,<1.0", "pitloom>=0.18,<1.0"),
        ("~=0.18", "pitloom~=0.18"),
        ("!=0.18.0", "pitloom!=0.18.0"),
        ("  >=0.18", "pitloom>=0.18"),
        (" 0.18.1\r\n", "pitloom==0.18.1"),
        (">= 0.18, < 1.0", "pitloom>=0.18,<1.0"),
    ],
)
def test_explicit_version_wins_over_the_checkout_version(
    run_install: Callable[..., _Run], version: str, spec: str
) -> None:
    result = run_install("", version, STUB_VERSION="4.5.6")
    assert result.returncode == 0
    assert result.pip_calls == [f"pip install {spec}"]
    assert "4.5.6" not in result.stdout
    assert "::notice::" not in result.stdout


def test_unreleased_checkout_version_fails_with_a_hint(
    run_install: Callable[..., _Run],
) -> None:
    result = run_install("", "", STUB_VERSION="9.9.9", STUB_PIP_EXIT="1")
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert "9.9.9" in result.stdout
    assert "pitloom-version" in result.stdout


def test_explicit_version_pip_failure_adds_no_pin_hint(
    run_install: Callable[..., _Run],
) -> None:
    result = run_install("", "0.18.1", STUB_PIP_EXIT="1")
    assert result.returncode == 1
    assert result.pip_calls == ["pip install pitloom==0.18.1"]
    assert "::error::" not in result.stdout


@pytest.mark.parametrize(
    "stub_env",
    [{"STUB_VERSION_EXIT": "1"}, {"STUB_VERSION": ""}],
    ids=["read-fails", "empty"],
)
def test_unreadable_checkout_version_fails_before_pip(
    run_install: Callable[..., _Run], stub_env: dict[str, str]
) -> None:
    result = run_install("", "", **stub_env)
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert "pitloom-version" in result.stdout
    assert result.pip_calls == []


def test_missing_loom_after_install_fails(run_install: Callable[..., _Run]) -> None:
    result = run_install("", "", with_loom=False)
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert result.pip_calls == ["pip install pitloom==1.2.3"]


def test_no_python_fails(run_install: Callable[..., _Run]) -> None:
    result = run_install("", "", with_python=False)
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert result.pip_calls == []


@pytest.mark.parametrize("pip_exit", ["0", "1"])
def test_pip_output_is_fenced_from_workflow_commands(
    run_install: Callable[..., _Run], pip_exit: str
) -> None:
    result = run_install(
        "",
        "",
        STUB_PIP_EXIT=pip_exit,
        STUB_PIP_OUTPUT="::error::from-pip\nno line end",
    )
    lines = result.stdout.splitlines()
    opening = next(line for line in lines if line.startswith("::stop-commands::"))
    start = lines.index(opening)
    end = lines.index(f"::{opening.removeprefix('::stop-commands::')}::")
    assert start < lines.index("::error::from-pip") < end
    assert lines.index("no line end") < end
    hint = [n for n, line in enumerate(lines) if "Cannot install" in line]
    assert bool(hint) == (pip_exit == "1")
    assert all(n > end for n in hint)
