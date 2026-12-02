# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base model cards a local model's enrichment downloads are fetched
under the run's own fetch policy on every surface that has one (the cap,
``check_url``, offline), and the fetch options are then not said to have no
effect: ``loom model``, ``loom project``, ``loom enrich``, their library
calls, ``embed-wheel --project-dir`` and the Hatchling hook (the project's
config only: no ``check_url``). Without enrichment they still have none.
The Hub is a fake.

See also: tests/test_base_datasets_surfaces.py (the SBOM on every surface).
"""

# pylint: disable=missing-function-docstring,redefined-outer-name

from __future__ import annotations

import logging
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom import __main__
from pitloom.assemble import (
    _generators_git,
    enrich_model,
    generate_git_sbom,
    generate_model_sbom,
    generate_project_sbom,
)
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.embed import embed_wheel_sbom
from pitloom.extract import remote
from pitloom.extract.remote import _hub_files
from pitloom.extract.remote import huggingface_base as base
from pitloom.extract.remote.git import GitCheckout
from pitloom.logging_config import CODE_ATTR
from tests._author_routes import CREATED, hook_sbom, isolate, write_wheel
from tests._base_datasets_fixtures import base_card_project
from tests._model_fixtures import make_hf_folder
from tests.conformance.g7ai_shared import without_licence_database

pytestmark = pytest.mark.platform  # processes, paths, argv

_CARD = "---\nbase_model: org/base\n---\n# ft\n"
_CAP = 4321
_NO_EFFECT = "option-no-effect"


def _allow(_url: str) -> None:
    """A library caller's address policy that allows every URL."""


@pytest.fixture
def policies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[list[RemoteFetchPolicy]]:
    """The policy of each Hub session the base model lookup opens; the Hub
    states no dataset for ``org/base``."""
    pytest.importorskip("safetensors")
    isolate(tmp_path, monkeypatch)
    seen: list[RemoteFetchPolicy] = []
    real = _hub_files.hub_files

    def spy(policy: RemoteFetchPolicy) -> AbstractContextManager[Any]:
        seen.append(policy)
        return real(policy)

    with (
        without_licence_database(),
        patch.object(remote, "hub_files", spy),
        patch.object(base, "_base_info", return_value={"sha": "abc", "tags": []}),
        patch.object(base, "read_base_card", return_value={}),
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        yield seen


def _model_file(tmp_path: Path) -> Path:
    folder = make_hf_folder(tmp_path / "ft")
    (folder / "README.md").write_text(_CARD, encoding="utf-8")
    return folder / "model.safetensors"


def _project(tmp_path: Path, extra: str = "") -> Path:
    return base_card_project(tmp_path, _CARD, extra)


def _cli(mp: pytest.MonkeyPatch, tmp_path: Path, *args: str | Path) -> None:
    out = tmp_path / "out.json"
    mp.setattr(sys, "argv", ["loom", *map(str, args), "-o", str(out)])
    assert __main__.main() == 0


def _no_effect(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == _NO_EFFECT
    ]


#: A surface: run it on a fresh folder with the cap (and check_url where it
#: takes one).
Surface = Callable[[Path, pytest.MonkeyPatch], None]


def _library_model(tmp_path: Path, _mp: pytest.MonkeyPatch) -> None:
    generate_model_sbom(
        _model_file(tmp_path),
        enrich=True,
        max_download_bytes=_CAP,
        check_url=_allow,
        creation_metadata=CREATED,
    )


def _loom_model(tmp_path: Path, mp: pytest.MonkeyPatch) -> None:
    _cli(mp, tmp_path, "model", _model_file(tmp_path), "--enrich",
         "--max-download-bytes", str(_CAP))  # fmt: skip


def _library_project(tmp_path: Path, _mp: pytest.MonkeyPatch) -> None:
    generate_project_sbom(
        _project(tmp_path),
        max_download_bytes=_CAP,
        check_url=_allow,
        creation_metadata=CREATED,
    )


def _loom_project(tmp_path: Path, mp: pytest.MonkeyPatch) -> None:
    _cli(mp, tmp_path, "project", _project(tmp_path), "--max-download-bytes", str(_CAP))


def _library_enrich(tmp_path: Path, _mp: pytest.MonkeyPatch) -> None:
    enrich_model(
        _model_file(tmp_path),
        output_path=tmp_path / "f.json",
        max_download_bytes=_CAP,
        check_url=_allow,
        creation_metadata=CREATED,
    )


def _loom_enrich(tmp_path: Path, mp: pytest.MonkeyPatch) -> None:
    _cli(
        mp, tmp_path, "enrich", _model_file(tmp_path), "--max-download-bytes", str(_CAP)
    )


def _embed(tmp_path: Path, _mp: pytest.MonkeyPatch) -> None:
    project = _project(tmp_path)
    wheel = write_wheel(
        tmp_path, "Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n", "1.0.0"
    )
    embed_wheel_sbom(
        wheel,
        project_dir=project,
        output_path=tmp_path / "out.whl",
        creation_metadata=CREATED,
        overrides=ConfigOverrides(max_download_bytes=_CAP),
    )


def _hook(tmp_path: Path, _mp: pytest.MonkeyPatch) -> None:
    hook_sbom(_project(tmp_path, f"max-download-bytes = {_CAP}\n"))


#: Each surface, and the check_url it passes (``None``: it takes none).
_SURFACES: dict[str, tuple[Surface, object]] = {
    "library-model": (_library_model, _allow),
    "loom-model": (_loom_model, None),
    "library-project": (_library_project, _allow),
    "loom-project": (_loom_project, None),
    "library-enrich": (_library_enrich, _allow),
    "loom-enrich": (_loom_enrich, None),
    "embed-wheel": (_embed, None),
    "hook": (_hook, None),
}


@pytest.mark.parametrize("surface", list(_SURFACES))
def test_every_surface_fetches_base_cards_under_its_own_policy(
    surface: str,
    policies: list[RemoteFetchPolicy],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        run, check_url = _SURFACES[surface]
        run(tmp_path, monkeypatch)
    (policy,) = policies
    assert policy.max_bytes == _CAP
    assert policy.check_url is check_url
    assert not policy.offline
    assert not [line for line in _no_effect(caplog) if "download" in line]


@pytest.mark.parametrize(
    ("args", "inert"),
    [
        (["--enrich", "--offline"], False),
        (["--offline"], True),
        (["--max-download-bytes", "1000"], True),
        (["--enrich", "--max-download-bytes", "1000"], False),
    ],
    ids=["enrich-offline", "offline-alone", "cap-alone", "enrich-cap"],
)
def test_loom_model_says_the_fetch_options_are_inert_only_without_enrichment(
    args: list[str],
    inert: bool,
    policies: list[RemoteFetchPolicy],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        _cli(monkeypatch, tmp_path, "model", _model_file(tmp_path), *args)
    assert bool(_no_effect(caplog)) is inert
    # offline or without enrichment, the Hub is not asked
    asked = "--enrich" in args and "--offline" not in args
    assert len(policies) == (1 if asked else 0)


@pytest.mark.parametrize("enrich", [True, False], ids=["enrich", "no-enrich"])
def test_a_git_url_model_fetches_base_cards_under_its_own_policy(
    enrich: bool,
    policies: list[RemoteFetchPolicy],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The clone is a prepared folder; the cap and ``check_url`` reach the
    base model lookup only when enrichment makes it."""
    model = _model_file(tmp_path)

    @contextmanager
    def clone(
        url: str, *, policy: RemoteFetchPolicy, trust_model_files: bool = False
    ) -> Iterator[GitCheckout]:
        _ = policy
        yield GitCheckout(
            folder=str(model.parent),
            repo_url=url,
            ref="main",
            commit="c",
            subdir="",
            whole_repository=False,
            file=model.name,
            trust_model_files=trust_model_files,
        )

    monkeypatch.setattr(_generators_git, "fetch_git_project", clone)
    generate_git_sbom(
        "https://git.example.org/o/r/-/blob/main/model.safetensors",
        enrich=enrich,
        max_download_bytes=_CAP,
        check_url=_allow,
        creation_metadata=CREATED,
    )
    if not enrich:
        assert not policies
        return
    (policy,) = policies
    assert policy.max_bytes == _CAP and policy.check_url is _allow
