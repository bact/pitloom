# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A target spelt as a Hugging Face model id that reads as the path of a
file which is not there: refused (``input-not-found/hub``) when the Hub gave
no answer about it, so that a mistyped path is no model nobody confirmed.

See also: tests/extract/remote/test_hub_repository_not_found.py (the Hub
answers that it knows no such model).
"""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import huggingface_hub
import pytest
from huggingface_hub.errors import GatedRepoError, HfHubHTTPError, OfflineModeIsEnabled
from huggingface_hub.hf_api import ModelInfo

from pitloom import __main__
from pitloom.assemble import generate_model_sbom
from pitloom.core.http_status import is_denied
from pitloom.extract.remote._hub_api import TARGET_UNCONFIRMED, refuse_unconfirmed
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages.targets import INPUT_NOT_FOUND_HUB
from tests._message_drift import raised_as
from tests.extract.remote.hf_patches._hf_patches_base import patch_hub_fetch

pytestmark = pytest.mark.platform  # a folder here, the CLI's exit code

_LINE = (
    "target not found: '{0}' is no local path, and the Hugging Face Hub gave no "
    "usable answer about a model of that id; check the path, or give the model as its "
    "URL, https://huggingface.co/{0}"
)


@pytest.fixture(name="here", autouse=True)
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The working directory, holding the folder ``mine`` and the file
    ``notes``."""
    (tmp_path / "mine").mkdir()
    (tmp_path / "notes").write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    ("target", "refused"),
    [
        ("acme/none.gguf", True),
        ("acme/NONE.SafeTensors", True),
        ("mine/none", True),
        ("acme/none", False),
        ("notes/none", False),
        ("acme/llama-3.1", False),
    ],
)
def test_an_id_that_reads_as_a_path_needs_an_answer(target: str, refused: bool) -> None:
    """Its suffix is a model file's, or its first part is a folder here."""
    if not refused:
        refuse_unconfirmed(target)
        return
    with pytest.raises(RemoteSourceError) as raised:
        refuse_unconfirmed(target)
    assert raised.value.code == TARGET_UNCONFIRMED
    assert raised_as(raised.value, INPUT_NOT_FOUND_HUB)
    assert str(raised.value) == _LINE.format(target)


def _raising(error: Exception) -> Callable[..., Any]:
    def model_info(*_args: object, **_kwargs: object) -> Any:
        raise error

    return model_info


def _no_file(*_args: object, **_kwargs: object) -> None:
    """The repository holds none of the files asked."""


@pytest.mark.parametrize("command", ["generate", "model"])
@pytest.mark.parametrize(
    "error",
    [OfflineModeIsEnabled("off"), TimeoutError("t")],
    ids=["offline", "timeout"],
)
def test_the_cli_writes_no_sbom_for_a_mistyped_path(
    here: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    error: Exception,
) -> None:
    monkeypatch.setattr(huggingface_hub, "model_info", _raising(error))
    monkeypatch.setattr(
        sys, "argv", ["loom", command, "mine/none.gguf", "-o", "out.json"]
    )
    assert __main__.main() == 1
    captured = capsys.readouterr()
    last = captured.err.splitlines()[-1]
    assert last.startswith("ERROR: ") and last.endswith("[input-not-found/hub]")
    assert _LINE.format("mine/none.gguf") in last
    assert "named by the id" not in captured.err  # nothing is named
    assert not captured.out and not (here / "out.json").exists()


@pytest.mark.parametrize(
    ("target", "refused"),
    [
        ("acme/none.gguf", True),
        ("acme/none", False),
        ("https://huggingface.co/acme/none.gguf", False),
    ],
    ids=["path", "id", "url"],
)
@pytest.mark.parametrize("asked", [True, False], ids=["offline", "endpoint-refused"])
def test_the_library_refuses_only_the_path(
    monkeypatch: pytest.MonkeyPatch, target: str, refused: bool, asked: bool
) -> None:
    """A URL says that it is the Hub's, and an id that reads as no path is
    taken at its word, as documented; also with an ``HF_ENDPOINT`` refused,
    when nothing is asked."""
    if not asked:
        monkeypatch.setenv("HF_ENDPOINT", "ftp://hub.example")
    # The URL to give instead is the Hub's own, whichever Hub is asked.
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    error = OfflineModeIsEnabled("off")
    monkeypatch.setattr(huggingface_hub, "model_info", _raising(error))
    if refused:
        with pytest.raises(RemoteSourceError) as raised:
            generate_model_sbom(target)
        assert raised.value.code == TARGET_UNCONFIRMED
        assert str(raised.value) == _LINE.format(target)
        return
    with patch_hub_fetch(_no_file):
        assert "acme/none" in generate_model_sbom(target)


def test_a_model_the_hub_knows_is_read_whatever_its_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    build: Any = ModelInfo
    answer = build(id="mine/none.gguf")
    monkeypatch.setattr(huggingface_hub, "model_info", lambda *_a, **_k: answer)
    with patch_hub_fetch(_no_file):
        assert "mine/none.gguf" in generate_model_sbom("mine/none.gguf")


def test_a_failure_without_an_http_answer_is_not_denied() -> None:
    error = OSError("x")
    assert not is_denied(error)
    error.response = SimpleNamespace(status_code="401")  # type: ignore[attr-defined]
    assert not is_denied(error)


def _answer(error: type[HfHubHTTPError], status: int) -> HfHubHTTPError:
    """A real *error*, its response one of the HTTP client ``huggingface_hub``
    uses (``httpx`` from 1.0, ``httpx2`` in 2.x)."""
    client = importlib.import_module(
        HfHubHTTPError.__mro__[1].__module__.split(".", 1)[0]
    )
    request = client.Request("GET", "https://huggingface.co/api/models/acme/none.gguf")
    build: Any = error
    made: HfHubHTTPError = build(
        "refused", response=client.Response(status, request=request)
    )
    return made


@pytest.mark.parametrize(
    ("error", "refused"),
    [
        (_answer(HfHubHTTPError, 403), True),  # a proxy says so too
        (_answer(HfHubHTTPError, 500), True),
        (ValueError("no JSON"), True),
        (_answer(GatedRepoError, 403), False),  # the Hub holds it
    ],
    ids=["denied", "server", "malformed", "gated"],
)
def test_only_an_answer_of_the_hub_confirms_it(
    monkeypatch: pytest.MonkeyPatch, error: Exception, refused: bool
) -> None:
    monkeypatch.setattr(huggingface_hub, "model_info", _raising(error))
    if refused:
        with pytest.raises(RemoteSourceError) as raised:
            generate_model_sbom("acme/none.gguf")
        assert raised.value.code == TARGET_UNCONFIRMED
        return
    with patch_hub_fetch(_no_file):
        assert "access-denied" in generate_model_sbom("acme/none.gguf")


def test_the_url_to_give_is_the_hubs_own_with_a_mirror(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A mirror's page is no model target."""
    monkeypatch.setenv("HF_ENDPOINT", "https://mirror.example")
    monkeypatch.setattr(huggingface_hub.constants, "ENDPOINT", "https://mirror.example")
    monkeypatch.setattr(huggingface_hub, "model_info", _raising(TimeoutError("t")))
    with pytest.raises(RemoteSourceError) as raised:
        generate_model_sbom("acme/none.gguf")
    assert str(raised.value) == _LINE.format("acme/none.gguf")
