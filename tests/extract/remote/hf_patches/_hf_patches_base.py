# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared Hugging Face patch/mock helpers used by all topic-specific
``_hf_patches_*`` submodules: the generic ``_patch_hf_calls`` context manager,
the ``_make_card_data`` builder, and Mistral's default config/card fixtures.

See also: _hf_patches_text_generation_pretrained.py,
_hf_patches_text_generation_instruct.py,
_hf_patches_text_generation_regional.py, _hf_patches_gated_metadata.py,
_hf_patches_gated_access.py, _hf_patches_speech_audio.py,
_hf_patches_multimodal.py, _hf_patches_omni_modal.py,
_hf_patches_embeddings.py, _hf_patches_vision.py,
_hf_patches_structured_text.py, _hf_patches_generative_3d.py. Sibling test
modules import these names directly from the matching topic module.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, create_autospec, patch

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.extract.remote._http_errors import remote_error, shown_url
from pitloom.extract.remote._hub_files import HubFiles, file_url
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.messages.files import Cap
from pitloom.messages.network import (
    DOWNLOAD_FAILED,
    DOWNLOAD_FAILED_LINE,
)


# pylint: disable-next=too-many-arguments
def _make_card_data(
    *,
    # `license` mirrors the Hugging Face card key.
    # pylint: disable-next=redefined-builtin
    license: str | None = "apache-2.0",
    pipeline_tag: str | None = "text-generation",
    tags: list[str] | None = None,
    language: Any = None,  # str scalar or list[str]
    datasets: list[str] | None = None,
    library_name: str | None = None,
    license_name: str | None = None,
    model_index: list[Any] | None = None,
    base_model: Any = None,  # str or list[str]
    base_model_relation: Any = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {}
    if license is not None:
        data["license"] = license
    if pipeline_tag is not None:
        data["pipeline_tag"] = pipeline_tag
    if tags is not None:
        data["tags"] = tags
    if language is not None:
        data["language"] = language
    if datasets is not None:
        data["datasets"] = datasets
    if library_name is not None:
        data["library_name"] = library_name
    if license_name is not None:
        data["license_name"] = license_name
    if model_index is not None:
        data["model-index"] = model_index
    if base_model is not None:
        data["base_model"] = base_model
    if base_model_relation is not None:
        data["base_model_relation"] = base_model_relation
    return data


def first_base_id(meta: AiModelMetadata) -> str | None:
    """The id of the first base model *meta* states, or ``None``."""
    return meta.base_models[0].model_id if meta.base_models else None


def first_base_relation(meta: AiModelMetadata) -> str | None:
    """The derivation kind of the first base model *meta* states, or ``None``."""
    return meta.base_models[0].relation if meta.base_models else None


_MISTRAL_CONFIG: dict[str, Any] = {
    "model_type": "mistral",
    "architectures": ["MistralForCausalLM"],
    "vocab_size": 32000,
    "hidden_size": 4096,
    "num_hidden_layers": 32,
    "num_attention_heads": 32,
    "torch_dtype": "bfloat16",
}


_MISTRAL_TOKENIZER_CONFIG: dict[str, Any] = {
    "tokenizer_class": "LlamaTokenizer",
    "model_max_length": 32768,
}


_MISTRAL_CARD_DATA = _make_card_data(
    license="apache-2.0",
    pipeline_tag="text-generation",
    tags=["pretrained"],
    language=["en"],
    library_name="transformers",
)


#: What the Hub serves for a dataset repository in :func:`_patch_hf_calls`:
#: ``info`` (``author``, ``sha``), ``card_text`` and ``card_data``.
HubDataset = Mapping[str, Any]


def _patch_hub_datasets(datasets: Mapping[str, HubDataset] | None) -> Any:
    """Patch the two Hub dataset requests to serve *datasets*, by id; any
    other dataset is a repository that states nothing."""
    served = datasets or {}

    def info(dataset_id: str) -> dict[str, Any]:
        return dict(served.get(dataset_id, {}).get("info", {}))

    def card(hub: Any, dataset_id: str, revision: str | None) -> tuple[str | None, Any]:
        _ = hub, revision
        entry = served.get(dataset_id, {})
        return entry.get("card_text"), dict(entry.get("card_data", {}))

    return patch.multiple(
        "pitloom.extract.remote.huggingface_dataset",
        _load_dataset_info=MagicMock(side_effect=info),
        _load_dataset_card=MagicMock(side_effect=card),
    )


# pylint: disable=dangerous-default-value,too-many-arguments
@contextmanager
def _patch_hf_calls(
    config: dict[str, Any] | None = _MISTRAL_CONFIG,
    tokenizer_config: dict[str, Any] | None = _MISTRAL_TOKENIZER_CONFIG,
    generation_config: dict[str, Any] | None = None,
    card_text: str | None = "---\nlicense: apache-2.0\n---\n\nA great model.",
    card_data: dict[str, Any] | None = None,
    hub_info: dict[str, Any] | None = None,
    *,
    datasets: Mapping[str, HubDataset] | None = None,
) -> Generator[None, None, None]:
    """Patch all HF I/O helpers; *datasets* is what the Hub serves for each
    dataset repository (see :func:`_patch_hub_datasets`)."""

    def _json_side_effect(
        hub: Any, model_id: str, filename: str, revision: str | None = None
    ) -> dict[str, Any] | None:
        _ = hub, model_id, revision
        if filename == "config.json":
            return config
        if filename == "tokenizer_config.json":
            return tokenizer_config
        if filename == "generation_config.json":
            return generation_config
        return None

    with (
        _patch_hub_datasets(datasets),
        patch.multiple(
            "pitloom.extract.remote.huggingface_fetch",
            _safe_load_json=MagicMock(side_effect=_json_side_effect),
            _load_model_card=MagicMock(
                return_value=(
                    card_text,
                    _MISTRAL_CARD_DATA if card_data is None else card_data,
                )
            ),
            _load_model_info=MagicMock(
                return_value=hub_info
                or {
                    "author": "mistralai",
                    "sha": "deadbeef",
                    "created_at": "2023-09-20T13:03:50+00:00",
                }
            ),
            # Prevent real network calls for licence file detection in tests.
            # Override per-test via an extra patch when file detection is under test.
            _detect_license_from_hf_files=MagicMock(return_value=(None, None)),
        ),
    ):
        yield


def fake_hub(path: Path | None = None) -> Any:
    """A :class:`~pitloom.extract.remote._hub_files.HubFiles` whose every
    read gives *path* (``None``: the repository does not hold the file)."""
    hub = create_autospec(HubFiles, instance=True)
    hub.asks_hub = True
    hub.read.return_value = path
    hub.read_checked.return_value = (path, False)
    return hub


def hub_api_error(repo_id: str, status: int, headers: dict[str, str]) -> Exception:
    """What ``huggingface_hub`` raises for a *status* answer with *headers*
    to ``model_info(repo_id)``, its response of the HTTP client the library
    uses (``httpx`` from 1.0, ``httpx2`` in 2.x), raised by its own
    ``hf_raise_for_status``."""
    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub import hf_raise_for_status

    # pylint: disable-next=import-outside-toplevel
    from huggingface_hub.errors import HfHubHTTPError

    client = importlib.import_module(
        HfHubHTTPError.__mro__[1].__module__.split(".", 1)[0]
    )
    url = f"https://huggingface.co/api/models/{repo_id}"
    request = client.Request("GET", url)
    response = client.Response(status, headers=headers, request=request)
    try:
        hf_raise_for_status(response)
    except HfHubHTTPError as exc:
        return exc
    raise AssertionError(f"no error raised for HTTP {status}")


def patch_hub_fetch(serve: Callable[..., Path | None]) -> Any:
    """Patch :meth:`HubFiles.fetch` (the download; :meth:`HubFiles.read`
    and its warning still run): ``serve(repo_id, filename, revision=...,
    repo_type=...)`` gives the local copy, ``None`` for a file the
    repository does not hold, or raises (:func:`hub_failure`); the cap is
    the real download's concern (tests/extract/remote/test_hub_files_caps.py)."""

    def fetch(
        _self: HubFiles,
        repo_id: str,
        filename: str,
        *,
        revision: str | None,
        cap: Cap,
        repo_type: str = "model",
    ) -> Path | None:
        _ = cap
        return serve(repo_id, filename, revision=revision, repo_type=repo_type)

    return patch.object(HubFiles, "fetch", autospec=True, side_effect=fetch)


def hub_failure(
    repo_id: str,
    filename: str,
    failure: BaseException,
    *,
    revision: str | None = None,
    repo_type: str = "model",
) -> RemoteSourceError:
    """The error a failed download of *filename* raises."""
    url = file_url(repo_id, filename, revision=revision, repo_type=repo_type)
    return remote_error(
        "huggingface.download-failed",
        DOWNLOAD_FAILED,
        DOWNLOAD_FAILED_LINE,
        url=shown_url(url),
        failure=failure,
    )


__all__ = [
    "HubDataset",
    "_MISTRAL_CARD_DATA",
    "_MISTRAL_CONFIG",
    "_MISTRAL_TOKENIZER_CONFIG",
    "_make_card_data",
    "_patch_hf_calls",
    "_patch_hub_datasets",
    "fake_hub",
    "hub_failure",
    "patch_hub_fetch",
]
