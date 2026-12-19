# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a Hugging Face target goes on every surface (``loom model``,
``loom project``, ``loom generate`` and the library): a target that names no
model is refused before ``huggingface_hub`` is imported and before any
option is settled; a URL with a ``.`` or ``..`` path part is refused before
its parts are read; a Hub model URL is never cloned; a one-part model URL
(``/gpt2``) names no owner and is refused, while a ``base_model`` link of
that shape keeps its reading.

See also: tests/extract/remote/test_hub_reserved_paths.py (reserved names),
tests/messages/test_hub_target_refusal.py (a Hub URL given as a project)
and tests/core/test_hub_areas.py (the predicates).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import (
    BuildOptions,
    enrich_model,
    generate,
    generate_git_project_sbom,
    generate_git_sbom,
    generate_model_sbom,
)
from pitloom.extract.remote import (
    fetch_git_project,
    git,
    huggingface,
    read_huggingface,
)
from pitloom.extract.remote._hub_url import parse_hf_model_id, require_hf_model_id
from pitloom.extract.remote.base_model_key import base_model_key
from pitloom.logging_config import CODE_ATTR

#: A bare id is a path asked of the file system; URLs are parsed per OS.
pytestmark = pytest.mark.platform

_HF, _GIT = "hf-url-invalid", "git-url-invalid"
_DOTS = ": a path part decodes to . or ..; give the URL without it"
_GIT_DOTS = (
    ": a path part decodes to ., .., an empty part, a backslash, a NUL or "
    ".git; nothing fetched"
)


def _fetch(url: str) -> None:
    """:func:`~pitloom.extract.remote.git.fetch_git_project` of *url*."""
    with fetch_git_project(url):
        pass  # pragma: no cover -- every URL here is refused


class _Requested(Exception):
    """A request the refusal should have prevented."""


@pytest.fixture(name="asked")
def _asked(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """The routes that reached the network, each recorded then stopped."""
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
) -> tuple[int, list[str]]:
    """``loom <argv>``: its exit status and its tagged stderr lines."""
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    status = __main__.main()
    lines = capsys.readouterr().err.splitlines()
    return status, [ln for ln in lines if ln.startswith(("ERROR: ", "WARNING: "))]


def _raised(call: Callable[..., Any], target: str, **kwargs: Any) -> str:
    """What *call* of *target* raises: ``<code> <text>``."""
    try:
        call(target, **kwargs)
    except _Requested:
        return "requested"
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:  # the refusal, whatever its class
        return f"{getattr(exc, CODE_ATTR, None)} {exc}"
    return "no error"  # pragma: no cover -- every target here fails


_NO_MODEL = [
    (
        "models/typo.gguf",
        ": no such local path, and not a Hugging Face model ID (the Hub "
        "reserves its first part); check the path",
    ),
    (
        "https://huggingface.co/docs/hub",
        ": a Hugging Face site page, not a model repository",
    ),
    ("https://huggingface.co/a/b--c", ": not a valid Hugging Face URL or model ID"),
    ("https://huggingface.co/o/m/%2E.", _DOTS),
]


@pytest.mark.parametrize("case", _NO_MODEL, ids=["bare", "site-page", "bad-id", "dots"])
def test_a_target_naming_no_model_is_refused_first_without_the_library(
    case: tuple[str, str],
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``huggingface_hub`` absent (an optional extra): every surface says
    ``hf-url-invalid``, not ``library-missing``, and ``loom generate``
    warns of no option it was given before the refusal."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setitem(sys.modules, "huggingface_hub", None)
    target, said = case
    line = f"URL={target}{said}"
    options = ["--id-registry", "reg.json", "-v", "--allow-build", "--offline"]
    for argv in (["model", target], ["generate", target, "-o", "o.json", *options]):
        status, lines = _cli(argv, monkeypatch, capsys)
        assert (status, lines) == (1, [f"ERROR: loom {argv[0]}: {line} [{_HF}]"])
    assert _raised(read_huggingface, target) == f"{_HF} {line}"
    # Options each target kind settles with a no-effect WARNING: none may
    # precede the refusal.
    inert = {"id_registry": "reg.json", "enrich": True, "max_download_bytes": 9}
    for call, extra in (
        (generate, {"build_options": BuildOptions(allow=True), "use_lockfile": False}),
        (generate_model_sbom, {}),
    ):
        caplog.clear()
        assert _raised(call, target, **inert, **extra) == f"{_HF} {line}"
        assert "WARNING" not in capsys.readouterr().err
        assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []
    assert not asked


_DOTTED_AREAS = [
    "https://huggingface.co/kernels/acme/gemm/../..",
    "https://huggingface.co/spaces/./o",
    "https://huggingface.co/spaces/../o/m",
    "https://huggingface.co/spaces/%2e%2e/o/m",
    "https://huggingface.co/spaces/../docs/hub",
]


@pytest.mark.parametrize(
    "url", _DOTTED_AREAS, ids=["kernel-up", "space-dot", "up", "encoded", "site"]
)
def test_a_dotted_hub_area_url_is_refused_before_the_clone(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A client collapses ``.`` and ``..``, so the parts read (the area, the
    owner) are not those reached: refused, never cloned, on every surface."""
    monkeypatch.chdir(tmp_path)
    line = f"URL={url}{_GIT_DOTS}"
    for name in ("model", "project", "generate"):
        status, lines = _cli([name, url, "-o", "o.json"], monkeypatch, capsys)
        assert (status, lines) == (1, [f"ERROR: loom {name}: {line} [{_GIT}]"])
    for call in (generate_git_project_sbom, generate_git_sbom, generate):
        assert _raised(call, url) == f"{_GIT} {line}"
    assert not asked


@pytest.mark.parametrize(
    "url",
    ["https://huggingface.co/o/m/..", "https://hf.co/o/./m", "https://hf.co/.."],
    ids=["up", "dot", "one-part"],
)
def test_a_dotted_model_url_is_refused_on_every_surface(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    line = f"URL={url}{_DOTS}"
    for name in ("model", "project", "generate"):
        status, lines = _cli([name, url, "-o", "o.json"], monkeypatch, capsys)
        assert (status, lines) == (1, [f"ERROR: loom {name}: {line} [{_HF}]"])
    for call in (generate_model_sbom, generate_git_sbom, read_huggingface):
        assert _raised(call, url) == f"{_HF} {line}"
    assert not asked


@pytest.mark.parametrize(
    "url",
    [
        "https://huggingface.co/datasets/raw/mydata",
        "https://huggingface.co/datasets/edit/mydata/tree/main",
        "https://huggingface.co/datasets/tree/mydata.git",
    ],
    ids=["raw", "edit-page", "tree-git"],
)
def test_a_dataset_owner_named_like_a_page_reaches_the_fetch(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``datasets/<owner>/<name>`` is never short, whatever the owner."""
    monkeypatch.chdir(tmp_path)
    assert _raised(generate_git_project_sbom, url) == "requested"
    assert asked == ["git"]


@pytest.mark.parametrize("kind", ["auto", "model", "project"])
def test_no_git_entry_point_clones_a_hub_model(
    kind: str, asked: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """One refusal in the fetch every Git entry point shares, made by the
    library entry points before a build flag warns of no effect."""
    url = "https://huggingface.co/o/m"
    said = (
        f"target-wrong-format URL={url}: a Hugging Face model, read from the "
        "Hub, not cloned; use generate_model_sbom()"
    )
    allow = BuildOptions(allow=True)
    assert _raised(generate_git_sbom, url, sbom_kind=kind, build_options=allow) == said
    assert _raised(generate_git_project_sbom, url, build_options=allow) == said
    assert "WARNING" not in capsys.readouterr().err
    assert _raised(_fetch, url) == said
    assert not asked


_ONE_PART = [
    "https://huggingface.co/gpt2",
    "https://hf.co/gpt2/",
    "https://huggingface.co/gpt2/tree/main",
    "https://huggingface.co/gpt2/blob/main/x",
    "https://huggingface.co/gpt2/resolve/main/x",
    "https://HF.co/gpt2?x=1",
    "https://huggingface.co/gpt2#readme",
]
_ONE_PART_SAID = (
    ": names no owner; give huggingface.co/<owner>/<name> (the Hub moved "
    "one-part models under an owner, e.g. openai-community/gpt2)"
)


def _one_part_surfaces(url: str) -> dict[str, str]:
    """What each library entry point raises for *url*."""
    said = {
        name: _raised(call, url)
        for name, call in (
            ("generate", generate),
            ("generate_model_sbom", generate_model_sbom),
            ("generate_git_project_sbom", generate_git_project_sbom),
            ("fetch_git_project", _fetch),
            ("enrich_model", enrich_model),
            ("read_huggingface", read_huggingface),
        )
    }
    for kind in ("auto", "model", "project"):
        said[kind] = _raised(generate_git_sbom, url, sbom_kind=kind)
    return said


@pytest.mark.parametrize(
    "url",
    _ONE_PART,
    ids=["plain", "slash", "tree", "blob", "resolve", "query", "fragment"],
)
def test_a_one_part_model_url_is_refused_on_every_surface(
    url: str,
    tmp_path: Path,
    asked: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """It names no owner (the Hub moved such models under one): refused
    before any request or clone, alike on every surface."""
    monkeypatch.chdir(tmp_path)
    line = f"URL={url}{_ONE_PART_SAID}"
    for name in ("model", "project", "generate", "enrich"):
        status, lines = _cli([name, url, "-o", "o.json"], monkeypatch, capsys)
        assert (status, lines) == (1, [f"ERROR: loom {name}: {line} [{_HF}]"])
    said = _one_part_surfaces(url)
    assert said == dict.fromkeys(said, f"{_HF} {line}")
    assert not asked


def test_a_one_part_base_model_link_keeps_its_model() -> None:
    """The refusal is a target's: a model card's link of that shape is
    read as before."""
    url = "https://huggingface.co/gpt2"
    assert base_model_key(url) == ("gpt2", url)
    assert _raised(require_hf_model_id, url) == f"{_HF} URL={url}{_ONE_PART_SAID}"


@pytest.mark.parametrize("source", ["", "\t", "  "], ids=["empty", "tab", "spaces"])
def test_a_blank_hub_target_is_hf_url_invalid(source: str) -> None:
    """Named quoted, as given: no URL to mask, and no internal error."""
    shown = source.replace("\t", "\\t")
    for call in (read_huggingface, require_hf_model_id):
        assert _raised(call, source) == (
            f"{_HF} URL='{shown}': not a valid Hugging Face URL or model ID"
        )


@pytest.mark.parametrize("target", ["docs/hub", "kernels/gemm", "./docs//hub"])
def test_enrich_model_reads_a_reserved_bare_id_as_a_missing_path(
    target: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not called a Hugging Face model: the Hub reserves its first part. The
    path is named as typed, not as ``Path`` spells it (``docs\\hub`` on
    Windows, ``docs/hub`` for ``./docs//hub``)."""
    monkeypatch.chdir(tmp_path)
    assert _raised(enrich_model, target) == (
        f"input-not-found model file not found: '{target}'"
    )
    assert _raised(enrich_model, "o/m").startswith("target-wrong-format ")


@pytest.mark.parametrize(
    ("source", "shown"),
    [("o/m", "o/m"), ("https://hf.co/o/m?token=s3cret", "https://hf.co/o/m?token=***")],
    ids=["id", "url"],
)
def test_enrich_names_what_reads_a_hub_model_on_each_surface(
    source: str,
    shown: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom enrich`` names ``loom model``, ``enrich_model()`` names
    ``generate_model_sbom()``; neither names the parameter ``source``."""
    monkeypatch.chdir(tmp_path)
    said = f"URL={shown}: a Hugging Face model, not a local model file; use "
    assert _cli(["enrich", source], monkeypatch, capsys) == (
        1,
        [f"ERROR: loom enrich: {said}'loom model' [target-wrong-format]"],
    )
    assert _raised(enrich_model, source) == (
        f"target-wrong-format {said}generate_model_sbom()"
    )


def test_a_dotted_base_model_link_names_no_hub_model() -> None:
    """A target with a ``.``/``..`` part is refused; a model card's link
    of that shape names no Hub model either: it names itself, with no
    locator (a client would reach another page than its parts name)."""
    url = "https://huggingface.co/o/m/.."
    assert parse_hf_model_id(url) == "o/m"
    assert base_model_key(url) == (url, None)
    assert _raised(require_hf_model_id, url) == f"{_HF} URL={url}{_DOTS}"


@pytest.mark.parametrize(
    "url", ["https://huggingface.co/docs/hub", "https://hf.co/a/b--c"]
)
def test_no_git_entry_point_clones_a_hub_url_naming_no_model(
    url: str, asked: list[str]
) -> None:
    for call in (generate_git_sbom, generate_git_project_sbom, _fetch):
        assert _raised(call, url).startswith(f"{_HF} URL={url}: ")
    assert not asked
