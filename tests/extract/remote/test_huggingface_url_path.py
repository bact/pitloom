# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hub model URL naming a file or directory of the repository
(``/resolve/main/<file>``, ``/tree/main/<dir>``) is read as the repository,
said once by a ``WARNING:`` on every route, before anything is fetched.

See also: tests/extract/remote/test_huggingface_parse.py (the revision such
a URL names).
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable

import pytest

from pitloom import __main__
from pitloom.assemble import generate, generate_model_sbom
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.extract.remote._hub_url import url_path
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.huggingface import read_huggingface
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

_HF = "https://huggingface.co"


@pytest.mark.parametrize(
    ("url", "path"),
    [
        pytest.param(f"{_HF}/o/m/resolve/main/m-Q4.gguf", "m-Q4.gguf", id="resolve"),
        pytest.param(f"{_HF}/o/m/blob/main/sub/m.gguf", "sub/m.gguf", id="blob"),
        pytest.param(f"{_HF}/o/m/tree/main/sub/", "sub", id="tree-folder"),
        pytest.param(f"{_HF}/o/m/raw/v1/a.json?x=1#y", "a.json", id="query"),
        pytest.param(f"{_HF}/o/m/tree/refs/pr/1/sub", "sub", id="hub-ref"),
        pytest.param(f"{_HF}/o/m/blob/refs/heads/main/a", "a", id="main-ref"),
        pytest.param(f"{_HF}/gpt2/blob/main/a", "a", id="one-part-id"),
        pytest.param(f"{_HF}/o/m/tree/main", None, id="tree"),
        pytest.param(f"{_HF}/o/m/tree/main/", None, id="tree-slash"),
        pytest.param(f"{_HF}/o/m/commit/deadbeef", None, id="commit"),
        pytest.param(f"{_HF}/o/m/commit/deadbeef/x", None, id="commit-deeper"),
        pytest.param(f"{_HF}/o/m/discussions/3", None, id="discussions"),
        pytest.param(f"{_HF}/o/m", None, id="repository"),
        pytest.param("o/m", None, id="bare-id"),
    ],
)
def test_the_path_a_url_names(url: str, path: str | None) -> None:
    assert url_path(url) == path


def _read_online(url: str) -> None:
    assert read_huggingface(url).name == "o/m"


def _read_offline(url: str) -> None:
    with pytest.raises(RemoteSourceError):
        read_huggingface(url, policy=RemoteFetchPolicy(offline=True))


def _model_sbom(url: str) -> None:
    assert "o/m" in generate_model_sbom(url)


def _generate(url: str) -> None:
    assert "o/m" in generate(url)


def _cli(command: str, url: str) -> None:
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(sys, "argv", ["loom", command, url, "-o", "-"])
        assert __main__.main() == 0


_ROUTES: dict[str, Callable[[str], None]] = {
    "read": _read_online,
    "read-offline": _read_offline,
    "generate_model_sbom": _model_sbom,
    "generate": _generate,
    "cli-model": lambda url: _cli("model", url),
    "cli-generate": lambda url: _cli("generate", url),
}
_LINE = "; the SBOM describes the repository, not that file or directory"


@pytest.mark.parametrize("route", list(_ROUTES))
@pytest.mark.parametrize(
    ("url", "said"),
    [
        pytest.param(
            f"{_HF}/o/m/resolve/main/m-Q4.gguf?download=true",
            f"URL={_HF}/o/m/resolve/main/m-Q4.gguf?download=true: "
            f"names 'm-Q4.gguf' in the repository{_LINE}",
            id="file",
        ),
        pytest.param(
            f"{_HF}/o/m/tree/main/sub?token=S3CRET",
            f"URL={_HF}/o/m/tree/main/sub?token=***: "
            f"names 'sub' in the repository{_LINE}",
            id="folder-credential",
        ),
        pytest.param(f"{_HF}/o/m/tree/main", None, id="repository"),
    ],
)
def test_a_file_the_url_names_is_said_once(
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    route: str,
    url: str,
    said: str | None,
) -> None:
    """One WARNING names the URL and the file or directory, on every route,
    offline too; none for the repository's own page."""
    with _patch_hf_calls(), caplog.at_level(logging.INFO, logger="pitloom"):
        _ROUTES[route](url)
    capsys.readouterr()
    warnings = [
        (r.levelno, r.getMessage())
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == "target-ambiguous/hf-url-path"
    ]
    assert warnings == ([(logging.WARNING, said)] if said else [])
    assert "S3CRET" not in caplog.text
