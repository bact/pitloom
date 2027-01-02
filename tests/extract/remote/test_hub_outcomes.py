# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A source of the Hugging Face Hub route that gave nothing: its outcome
and reason on the model or the dataset, and in the SBOM.

See also: test_hub_route_claims.py (the sources that gave a value),
test_hub_loopback.py (the API request's failures, by HTTP status).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.enrich.readme import MODEL_CARD_CAP
from pitloom.extract._license_detect import LICENSE_FILE_CAP
from pitloom.extract.remote._http_errors import remote_error
from pitloom.extract.remote._hub_files import FileKind, HubFiles
from pitloom.extract.remote._hub_outcomes import (
    api_outcome,
    file_outcome,
    limit_outcome,
    over_limit,
)
from pitloom.extract.remote.errors import RemoteSourceError
from pitloom.extract.remote.huggingface import read_huggingface
from pitloom.extract.remote.huggingface_dataset import (
    MAX_HUB_DATASET_LOOKUPS,
    _load_dataset_card,
)
from pitloom.messages.files import Cap
from pitloom.messages.network import DOWNLOAD_FAILED, DOWNLOAD_FAILED_LINE
from tests._lfs import lfs_pointer_bytes
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
    patch_hub_fetch,
)

_API = cm.SourceRef(label="Hugging Face Hub API", kind="registry")
_CARD = cm.SourceRef(label="README.md", kind="card")
_CAP = Cap(5, "byte", "model-card")
_URL = "https://huggingface.co/o/m"
_OVER_TIME = over_limit(Cap(7, "second", "Hub-file"))


def _error(part: str) -> RemoteSourceError:
    """A download's error whose code ends in *part*."""
    return remote_error(
        f"huggingface.{part}",
        DOWNLOAD_FAILED,
        DOWNLOAD_FAILED_LINE,
        url="https://huggingface.co/o/m/resolve/main/x",
        failure=OSError("no"),
    )


@pytest.mark.parametrize(
    ("part", "cap", "wanted"),
    [
        ("access-denied", _CAP, ("failed", "access-denied", None)),
        ("download-failed", _CAP, ("failed", "download-network-failed", None)),
        ("download-failed", None, ("failed", "download-network-failed", None)),
        ("url-refused", None, ("refused", "address-refused", None)),
        (
            "too-large",
            _CAP,
            ("refused", "over-hub-fetch-limit", "model card, byte limit 5"),
        ),
        ("too-large", None, None),
        ("download-timeout", _CAP, ("failed", "over-hub-timeout", None)),
        ("too-many-redirects", _CAP, None),
        ("save-failed", _CAP, None),
        ("offline", _CAP, None),
        ("", _CAP, None),
    ],
)
def test_a_files_outcome_by_its_error(
    part: str, cap: Cap | None, wanted: tuple[Any, str, str | None] | None
) -> None:
    """A reason only where the list holds one: a network failure, one socket
    operation past its time, an address refused, the fixed cap of the file's kind
    (never the cap of ``max-download-bytes``, which is another setting's)."""
    found = file_outcome(_error(part), _CARD, cap, _OVER_TIME)
    if wanted is None:
        assert found is None
        return
    assert found == cm.SourceOutcome(
        source=_CARD, outcome=wanted[0], reason=wanted[1], note=wanted[2]
    )
    assert not cm.outcome_problems(found)


def test_the_api_and_the_limit_outcomes() -> None:
    assert api_outcome("access-denied") == cm.SourceOutcome(
        source=_API, outcome="failed", reason="access-denied"
    )
    limit = limit_outcome(Cap(20, "dataset", "Hub-dataset-lookup"))
    assert limit == cm.SourceOutcome(
        source=_API,
        outcome="refused",
        reason="over-hub-fetch-limit",
        note="Hub dataset lookup, dataset limit 20",
    )
    assert not cm.outcome_problems(limit)


_CARD_KIND = FileKind(MODEL_CARD_CAP, "model card not read", cm.KIND_CARD)
_JSON_KIND = FileKind(MODEL_CARD_CAP, "x not read", cm.KIND_REPOSITORY)
_LICENCE_KIND = FileKind(LICENSE_FILE_CAP, "licence not read")


def _hub(tmp_path: Path, max_bytes: int = 10**9) -> HubFiles:
    return HubFiles(RemoteFetchPolicy(max_bytes=max_bytes), tmp_path, None)


def test_a_hub_keeps_each_failed_file_of_a_kind_that_is_a_source(
    tmp_path: Path,
) -> None:
    """In the order tried, by repository and its type, each naming the
    repository asked about as its container; a file the repository does
    not hold, one read, and a file of a kind that is no source of its own
    (a licence file) leave none."""
    failing = {"README.md": "download-failed", "b.json": "url-refused", "LICENSE": "x"}

    def serve(repo_id: str, filename: str, **_: Any) -> Path | None:
        if repo_id == "o/m" and filename in failing:
            raise _error(failing[filename])
        return None if filename == "absent.json" else tmp_path

    hub = _hub(tmp_path)
    with patch_hub_fetch(serve):
        assert hub.read("o/m", "b.json", revision=None, kind=_JSON_KIND) is None
        assert hub.read("o/m", "absent.json", revision=None, kind=_JSON_KIND) is None
        assert hub.read("o/m", "ok.json", revision=None, kind=_JSON_KIND) == tmp_path
        assert hub.read("o/m", "README.md", revision="1", kind=_CARD_KIND) is None
        assert hub.read("o/m", "LICENSE", revision=None, kind=_LICENCE_KIND) is None
        assert hub.read("o/other", "README.md", revision=None, kind=_CARD_KIND)
    assert hub.outcomes_of("o/m", _URL) == [
        cm.SourceOutcome(
            source=cm.SourceRef(label="b.json", kind="repository", container=_URL),
            outcome="refused",
            reason="address-refused",
        ),
        cm.SourceOutcome(
            source=cm.SourceRef(label="README.md", kind="card", container=_URL),
            outcome="failed",
            reason="download-network-failed",
        ),
    ]
    assert not hub.outcomes_of("o/other", _URL)
    assert not hub.outcomes_of("o/m", _URL, repo_type="dataset")
    # Asked again, the same: the container is set on a copy.
    assert hub.outcomes_of("o/m", "c")[0].source.container == "c"
    assert hub.outcomes_of("o/m", _URL)[0].source.container == _URL


@pytest.mark.parametrize(
    ("max_bytes", "note"),
    [
        (MODEL_CARD_CAP.limit + 1, MODEL_CARD_CAP.note),
        (MODEL_CARD_CAP.limit, None),
        (MODEL_CARD_CAP.limit - 1, None),
    ],
    ids=["fixed-cap-in-force", "equal", "flag-cap-in-force"],
)
def test_a_file_over_the_cap_is_refused_only_by_the_fixed_cap(
    tmp_path: Path, max_bytes: int, note: str | None
) -> None:
    def serve(*_: Any, **__: Any) -> Path | None:
        raise _error("too-large")

    hub = _hub(tmp_path, max_bytes)
    with patch_hub_fetch(serve):
        hub.read(
            "o/d", "README.md", revision=None, kind=_CARD_KIND, repo_type="dataset"
        )
    found = hub.outcomes_of("o/d", "c", repo_type="dataset")
    if note is None:
        assert not found
        return
    assert found == [
        cm.SourceOutcome(
            source=cm.SourceRef(label="README.md", kind="card", container="c"),
            outcome="refused",
            reason="over-hub-fetch-limit",
            note=note,
        )
    ]


def _statement(sbom: str, name: str) -> dict[str, Any]:
    """The provenance statement on the element named *name* (``{}``: it
    has none)."""
    graph = json.loads(sbom)["@graph"]
    (subject,) = (e["spdxId"] for e in graph if e.get("name") == name)
    statements = [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and e.get("subject") == subject
    ]
    found: list[dict[str, Any]] = [s for s in statements if s.get("kind") == "fields"]
    assert len(found) <= 1
    return found[0] if found else {}


_FAILED = api_outcome("download-network-failed")
_FAILED_RECORD = (
    "Source: Hugging Face Hub API | Kind: registry | Outcome: failed"
    " | Reason: download-network-failed | Reason-Class: fault"
)


def test_a_failed_api_request_is_the_models_outcome_in_the_sbom() -> None:
    """The model is still written (its files answered); the request that
    failed is said once, with its reason, and no API claim is made."""
    with _patch_hf_calls(hub_info={"failure": _FAILED}):
        model = read_huggingface("o/m")
        sbom = generate_model_sbom("o/m")
    assert model.source_outcome == [_FAILED]
    assert not [e for e in model.provenance.values() if "Kind: registry" in e]
    statement = _statement(sbom, "o/m")
    assert statement["source_outcome"] == [_FAILED_RECORD]
    assert "Hugging Face Hub API" not in json.dumps(statement["field"])


def test_a_model_whose_sources_all_answered_has_no_outcome() -> None:
    with _patch_hf_calls(hub_info={"id": "o/m", "sha": "1"}):
        model = read_huggingface("o/m")
        sbom = generate_model_sbom("o/m")
    assert not model.source_outcome
    assert "source_outcome" not in _statement(sbom, "o/m")


def _datasets_card(ids: list[str]) -> dict[str, Any]:
    return _make_card_data(datasets=ids)


def test_a_dataset_whose_request_failed_says_so_in_the_sbom() -> None:
    """A dataset the Hub did not answer for keeps its name, with the
    outcome of its own request; the one that answered has none."""
    served: dict[str, dict[str, Any]] = {
        "o/bad": {"info": {"failure": _FAILED}},
        "o/good": {"info": {"author": "o"}},
    }
    with _patch_hf_calls(
        card_data=_datasets_card(["o/bad", "o/good"]), datasets=served
    ):
        model = read_huggingface("o/m")
        sbom = generate_model_sbom("o/m")
    bad, good = (ref.metadata for ref in model.datasets)
    assert bad.source_outcome == [_FAILED]
    assert set(bad.provenance) == {"name"}
    assert good.source_outcome == []
    assert _statement(sbom, "o/bad")["source_outcome"] == [_FAILED_RECORD]
    assert "source_outcome" not in _statement(sbom, "o/good")


def test_a_dataset_past_the_lookup_limit_is_refused_by_it() -> None:
    """The first twenty are looked up; each one after is written by name,
    with the limit that stopped its lookup. A second mention of a dataset
    past the limit says it once more for that element only."""
    ids = [f"o/d{i:02}" for i in range(MAX_HUB_DATASET_LOOKUPS + 2)]
    with _patch_hf_calls(card_data=_datasets_card(ids), datasets={}):
        model = read_huggingface("o/m")
        sbom = generate_model_sbom("o/m")
    limit = limit_outcome(Cap(MAX_HUB_DATASET_LOOKUPS, "dataset", "Hub-dataset-lookup"))
    said = [ref.metadata.source_outcome for ref in model.datasets]
    assert said == [[]] * MAX_HUB_DATASET_LOOKUPS + [[limit]] * 2
    assert "source_outcome" not in _statement(sbom, ids[MAX_HUB_DATASET_LOOKUPS - 1])
    assert _statement(sbom, ids[-1])["source_outcome"] == [
        "Source: Hugging Face Hub API | Kind: registry | Outcome: refused"
        " | Reason: over-hub-fetch-limit"
        " | Reason-Class: limit | Note: Hub dataset lookup, dataset limit 20"
    ]


@pytest.mark.parametrize(
    ("card", "config", "broken"),
    [
        (b"---\nlicense: [mit\n---\n", b"{}", [("README.md", "card")]),
        (b"---\nlicense: mit\n---\n", b"{no", [("config.json", "repository")]),
        (b"no frontmatter\n", b"[1]", [("config.json", "repository")]),
        (b"---\n- a list\n---\n", b"{}", []),
    ],
    ids=["card-not-yaml", "config-not-json", "config-no-object", "both-read"],
)
def test_a_file_that_is_not_in_its_format_is_malformed_in_the_sbom(
    tmp_path: Path, card: bytes, config: bytes, broken: list[tuple[str, str]]
) -> None:
    """Downloaded, and not what it must be: ``source-malformed`` on the model
    and on the dataset it is the card of. A card without frontmatter, or whose
    frontmatter is another YAML value, is a good one that states nothing."""
    served = {"README.md": card, "config.json": config}

    def serve(_repo_id: str, filename: str, **_: Any) -> Path | None:
        if filename not in served:
            return None
        path = tmp_path / filename
        path.write_bytes(served[filename])
        return path

    info = {"id": "o/m", "sha": "1"}
    with (
        patch_hub_fetch(serve),
        patch("pitloom.extract.remote.huggingface_fetch._load_model_info") as asked,
    ):
        asked.return_value = info
        sbom = generate_model_sbom("o/m")
    assert _statement(sbom, "o/m").get("source_outcome", []) == [
        f"Source: {name} | Kind: {kind} | Container: {_URL} | Outcome: failed"
        " | Reason: source-malformed | Reason-Class: fault"
        for name, kind in broken
    ]


@pytest.mark.parametrize(
    ("text", "outcome", "reason"),
    [
        (b"---\nlicense: [mit\n---\n", "failed", "source-malformed"),
        ("---\nlicense: mit\n---\n".encode("utf-16"), "failed", "format-unsupported"),
        (lfs_pointer_bytes(b"x"), "refused", "lfs-pointer"),
    ],
    ids=["not-yaml", "utf-16", "pointer"],
)
def test_a_dataset_card_that_is_not_read_is_the_datasets_outcome(
    tmp_path: Path, text: bytes, outcome: cm.Outcome, reason: str
) -> None:
    card = tmp_path / "README.md"
    card.write_bytes(text)
    hub = _hub(tmp_path)
    with patch_hub_fetch(lambda *_, **__: card):
        assert _load_dataset_card(hub, "o/d", "1")[1] == {}
    (found,) = hub.outcomes_of("o/d", "c", repo_type="dataset")
    assert found == cm.SourceOutcome(
        source=cm.SourceRef(label="README.md", kind="card", container="c"),
        outcome=outcome,
        reason=reason,
    )
    assert not hub.outcomes_of("o/d", "c")
