# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A target on a name the Hugging Face Hub reserves
(:data:`pitloom.core.hub_areas.HUB_NOT_OWNERS`) is refused on every surface
before any request: a site page's URL and a bare id whose first part is
reserved (``hf-url-invalid``), and a Space, dataset or kernel URL that
names no repository (``git-url-invalid``): the area alone, or a Space or
kernel short of ``<area>/<owner>/<name>``; ``datasets/<name>`` is fetched.

See also: tests/core/test_hub_areas.py (the predicates),
tests/messages/test_hub_target_refusal.py (a Hub URL given as a project)
and tests/extract/remote/test_huggingface_parse.py (the model id).
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import (
    generate,
    generate_git_project_sbom,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.extract.remote import git, huggingface, read_huggingface
from pitloom.extract.remote._hub_url import (
    is_huggingface_source,
    parse_hf_model_id,
    require_hf_model_id,
)
from pitloom.extract.remote.git import fetch_git_project
from pitloom.logging_config import CODE_ATTR

#: Whether a bare id is a path is asked of the file system.
pytestmark = pytest.mark.platform

_PAGE = ": a Hugging Face site page, not a model repository"
_NO_PATH = (
    ": no such local path, and not a Hugging Face model ID (the Hub reserves "
    "its first part); check the path"
)
#: A bare id on a repository area also says how to give one.
_RESERVED = (
    f"{_NO_PATH}, or give a Space or kernel as its Hub URL, "
    "huggingface.co/<area>/<owner>/<name>, a dataset as "
    "huggingface.co/datasets/<name> or longer"
)
_SHORT = (
    ": a Hugging Face Space or kernel URL needs <area>/<owner>/<name> as its "
    "path, a dataset URL at least datasets/<name>; nothing fetched"
)
_HF, _GIT = "hf-url-invalid", "git-url-invalid"

_SITE_PAGES = [
    "https://huggingface.co/docs/hub",
    "https://hf.co/Learn/x",
    "https://huggingface.co/models",
    "https://www.huggingface.co/docs/tree/main",
    "https://huggingface.co/papers?q=x",
]
_SITE_IDS = ["docs", "learn-case", "one-part", "legacy-page", "query"]
_BARE = ["kernels/gemm", "docs/hub", "Spaces/o", "models/x.gguf"]
#: The line each of :data:`_BARE` gets: a site page's says only the path.
_BARE_LINE = {"docs/hub": _NO_PATH, "models/x.gguf": _NO_PATH}
_SHORT_AREAS = [
    "https://huggingface.co/kernels/org",
    "https://hf.co/SPACES",
    "https://huggingface.co/datasets/",
    "https://huggingface.co/spaces/o/",
    "https://huggingface.co/kernels/o/tree/main",
    "https://huggingface.co/spaces/o/blob/main/app.py",
]
_SHORT_IDS = [
    "kernel-org",
    "area-only",
    "dataset-area",
    "space-slash",
    "kernel-org-page",
    "space-owner-file",
]


class _Requested(Exception):
    """A request the refusal should have prevented."""


@pytest.fixture(name="asked")
def _asked(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """The routes that reached the network: the Hub's file session and the
    Git redirect probe, each recorded then stopped."""
    asked: list[str] = []

    def hub(*_args: Any, **_kwargs: Any) -> Any:
        asked.append("hub")
        raise _Requested

    def resolve(*_args: Any, **_kwargs: Any) -> Any:
        asked.append("git")
        raise _Requested

    monkeypatch.setattr(huggingface, "hub_files", hub)
    monkeypatch.setattr(git, "_resolve", resolve)
    yield asked


def _cli(
    argv: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, str]:
    """``loom <argv>``: its exit status and its last ``ERROR:`` line."""
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    status = __main__.main()
    errors = [ln for ln in capsys.readouterr().err.splitlines() if "ERROR: " in ln]
    return status, errors[-1] if errors else ""


def _raised(call: Callable[..., Any], target: str) -> str:
    """What *call* of *target* raises: ``<code> <text>``."""
    try:
        call(target)
    except _Requested:
        return "requested"
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:  # the refusal, whatever its class
        return f"{getattr(exc, CODE_ATTR, None)} {exc}"
    return "no error"  # pragma: no cover -- every target here fails


def _cli_runs(tmp_path: Path) -> dict[str, list[str]]:
    out = str(tmp_path / "out.spdx3.json")
    return {
        "model": ["model", "-o", out],
        "project": ["project", "-o", out],
        "generate": ["generate", "-o", out],
    }


@pytest.mark.parametrize("url", _SITE_PAGES, ids=_SITE_IDS)
def test_a_site_page_url_is_refused_on_every_surface(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    line = f"URL={url}{_PAGE}"
    for name, argv in _cli_runs(tmp_path).items():
        status, said = _cli([argv[0], url, *argv[1:]], monkeypatch, capsys)
        assert (name, status, said) == (name, 1, f"ERROR: loom {name}: {line} [{_HF}]")
    calls = (generate_model_sbom, generate_project_sbom, generate_git_project_sbom)
    for call in (*calls, generate):
        assert _raised(call, url) == f"{_HF} {line}"
    assert not asked
    assert parse_hf_model_id(url) is None


@pytest.mark.parametrize("bare", _BARE)
def test_a_bare_reserved_id_is_refused_where_a_model_id_is_read(
    bare: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    line = f"URL={bare}{_BARE_LINE.get(bare, _RESERVED)}"
    runs = _cli_runs(tmp_path)
    for name in ("model", "generate"):
        argv = runs[name]
        status, said = _cli([argv[0], bare, *argv[1:]], monkeypatch, capsys)
        assert (name, status, said) == (name, 1, f"ERROR: loom {name}: {line} [{_HF}]")
    for call in (generate_model_sbom, generate):
        assert _raised(call, bare) == f"{_HF} {line}"
    # A project is a path: a missing one is said as such, not as a Hub id.
    status, said = _cli(["project", bare, *runs["project"][1:]], monkeypatch, capsys)
    assert (status, said) == (
        1,
        f"ERROR: loom project: project path not found: '{bare}' [input-not-found]",
    )
    assert _raised(generate_project_sbom, bare).startswith("input-not-found ")
    assert not asked


@pytest.mark.parametrize("bare", _BARE)
def test_a_bare_reserved_id_with_a_local_path_is_the_path(
    bare: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert is_huggingface_source(bare)
    (tmp_path / bare).mkdir(parents=True)
    assert not is_huggingface_source(bare)
    assert parse_hf_model_id(bare) is None


@pytest.mark.parametrize(
    "target",
    [
        "https://huggingface.co/a/b--c",
        "https://huggingface.co/",
        "https://huggingface.co/\u212aernels/x",
        "https://huggingface.co/\u212aernels",
    ],
    ids=["bad-id", "bare-host", "kelvin", "kelvin-one-part"],
)
def test_other_refusals_keep_their_line(
    target: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Only a reserved first part, ASCII-folded, names a site page or a Git
    area: ``str.lower`` folds the Kelvin sign to ``k``, but it names no
    ``kernels``, so every command takes it as a model URL, never a Space,
    dataset or kernel to clone."""
    monkeypatch.chdir(tmp_path)
    line = f"URL={target}: not a valid Hugging Face URL or model ID"
    with pytest.raises(ValueError) as caught:
        require_hf_model_id(target)
    assert str(caught.value) == line
    for name, argv in _cli_runs(tmp_path).items():
        status, said = _cli([argv[0], target, *argv[1:]], monkeypatch, capsys)
        assert (name, status, said) == (name, 1, f"ERROR: loom {name}: {line} [{_HF}]")
    assert not asked


@pytest.mark.parametrize("url", _SHORT_AREAS, ids=_SHORT_IDS)
def test_a_short_hub_area_url_is_refused_before_the_clone(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    line = f"URL={url}{_SHORT}"
    for name, argv in _cli_runs(tmp_path).items():
        status, said = _cli([argv[0], url, *argv[1:]], monkeypatch, capsys)
        assert (name, status, said) == (name, 1, f"ERROR: loom {name}: {line} [{_GIT}]")
    for call in (generate_git_project_sbom, generate):
        assert _raised(call, url) == f"{_GIT} {line}"
    assert not asked


@pytest.mark.parametrize(
    "url",
    [
        "https://huggingface.co/kernels/o/n",
        "https://huggingface.co/spaces/o/n/tree/main/app",
        "https://hf.co/Datasets/o/n/blob/main/x.csv",
        "https://huggingface.co/datasets/squad",
        "https://huggingface.co/Datasets/o/",
        "https://huggingface.co/spaces/o/n/blob/main/app.py",
    ],
    ids=[
        "kernel",
        "space-folder",
        "dataset-file",
        "dataset-one-part",
        "dataset-slash",
        "space-file",
    ],
)
def test_a_full_hub_area_url_reaches_the_fetch(url: str, asked: list[str]) -> None:
    """A dataset's legacy one-part id (``datasets/squad``, which the Hub
    serves as a Git repository) reaches the redirect probe too."""
    with pytest.raises(_Requested), fetch_git_project(url):
        pass  # pragma: no cover -- the spy stops the fetch
    assert asked == ["git"]


def test_a_repository_area_url_is_no_site_page_to_the_library() -> None:
    """``read_huggingface`` of a Space URL: not a model, and not called one
    of the site's own pages (an area is reserved too)."""
    with pytest.raises(ValueError) as caught:
        read_huggingface("https://huggingface.co/spaces/o/x")
    assert str(caught.value) == (
        "URL=https://huggingface.co/spaces/o/x: not a valid Hugging Face URL "
        "or model ID"
    )
    assert getattr(caught.value, CODE_ATTR) == _HF
