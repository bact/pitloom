# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""GGUF training datasets: the spec's ``general.datasets`` array and
llama.cpp's numbered ``general.dataset.<id>.*`` entries.

See also: :mod:`tests.extract.ai_model.test_gguf_producer_count` (the
producer) and :mod:`tests.extract.ai_model.gguf_builders` (the builders).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3.document import build_model
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import id_to_title
from pitloom.core.claim.entry import entry_claims
from pitloom.core.creation import CreationMetadata
from pitloom.extract.ai_model import _gguf_datasets
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.messages.files import Cap
from tests.extract.ai_model.entry_text import implied, of_facets, stated
from tests.extract.ai_model.gguf_builders import (
    BOOL,
    STRING,
    UINT32,
    array,
    gguf_file,
    kv,
    string,
)
from tests.warning_helpers import logged_warnings

_F = "m.gguf"
_D0 = "general.dataset.0."
_LISTED = stated(_F, "general.datasets")
_URL_KEY = "general.dataset.0.repo_url"


def _at(meta: AiModelMetadata) -> str | tuple[str, ...] | None:
    """Where the model's ``datasets`` claim was read: one key, or the keys
    in the order read (a list in the record)."""
    entry = meta.provenance["dataset"]
    assert isinstance(entry, cm.ClaimText)
    (claim,) = entry_claims(entry) or ()
    assert claim.source is not None
    return claim.source.location


def _text(key: str, value: str) -> bytes:
    return kv(key.encode(), STRING, string(value))


def _number(key: str, value: int) -> bytes:
    return kv(key.encode(), UINT32, struct.pack("<I", value))


def _listed(*names: str) -> bytes:
    payload = b"".join(string(name) for name in names)
    return array(STRING, len(names), payload, key=b"general.datasets")


def _read(tmp_path: Path, *pairs: bytes) -> AiModelMetadata:
    pytest.importorskip("gguf")
    path = tmp_path / "m.gguf"
    path.write_bytes(gguf_file(0, len(pairs), b"".join(pairs)))
    return read_gguf(path)


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    """The ``pitloom_code`` of each ``WARNING`` record captured so far."""
    return [
        getattr(r, "pitloom_code", None)
        for r in caplog.records
        if r.levelno == logging.WARNING
    ]


def _names(meta: AiModelMetadata) -> list[str]:
    return [ref.metadata.name for ref in meta.datasets]


def test_numbered_entries_are_trained_on_datasets(tmp_path: Path) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 2),
        _text("general.dataset.0.name", "Ultrachat_200K"),
        _text("general.dataset.0.organization", "Huggingfaceh4"),
        _text("general.dataset.0.author", "Jane Doe"),
        _text("general.dataset.0.version", "1.0"),
        _text("general.dataset.0.description", "Dialogues"),
        _text("general.dataset.0.url", "https://example.org/paper"),
        _text("general.dataset.0.repo_url", "https://example.org/ultrachat"),
        _text("general.dataset.1.organization", "Org"),  # no name, no repo_url
    )
    assert [ref.relationship_type for ref in meta.datasets] == ["trainedOn"]
    data = meta.datasets[0].metadata
    assert (data.name, data.creator, data.version, data.description) == (
        "Ultrachat_200K",
        "Jane Doe",  # author before organization
        "1.0",
        "Dialogues",
    )
    # repo_url is where the data is; url (a home page) is not
    assert data.download_url == "https://example.org/ultrachat"
    assert data.provenance == {
        "name": stated(_F, "general.dataset.0.name"),
        "download_url": stated(_F, _URL_KEY),
        "version": stated(_F, "general.dataset.0.version"),
        "description": stated(_F, "general.dataset.0.description"),
        "creator": stated(_F, "general.dataset.0.author"),
    }
    assert _at(meta) == tuple(
        _D0 + key for key in ("name", "repo_url", "version", "description", "author")
    )
    # the keys stay properties too
    assert meta.properties["general.dataset.0.name"] == "Ultrachat_200K"


#: A name picked out of the URL at ``repo_url``.
_HUB = of_facets(_F, _URL_KEY, ("originator", "parsed", "url-path", "declared", ()))
#: The page built from the id at ``repo_url``: no ``Written`` (Q-d, A).
_HUB_PAGE = implied(_F, _URL_KEY, "identifier-composition")


def test_an_entry_gguf_py_wrote_is_named_by_its_hub_id(tmp_path: Path) -> None:
    """gguf-py writes a card's ``teknium/OpenHermes-2.5`` as the title
    ``OpenHermes 2.5``, the titled owner, a version guessed from the name
    and the model-path URL: the dataset is the Hub id, at its page, and the
    made-up organisation and version are not read."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "OpenHermes 2.5"),
        _text("general.dataset.0.organization", "Teknium"),
        _text("general.dataset.0.version", "2.5"),
        _text("general.dataset.0.author", "Ann"),  # not gguf-py's: read
        _text(
            "general.dataset.0.repo_url",
            "http://huggingface.co/teknium/OpenHermes-2.5",
        ),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.download_url, data.version, data.creator) == (
        "teknium/OpenHermes-2.5",
        "https://huggingface.co/datasets/teknium/OpenHermes-2.5",
        None,
        "Ann",
    )
    assert data.provenance["name"] == _HUB
    assert data.provenance["download_url"] == _HUB_PAGE
    assert meta.properties["general.dataset.0.name"] == "OpenHermes 2.5"


@pytest.mark.parametrize(
    ("organization", "version", "creator", "read_version"),
    [
        ("Allenai", "2", None, "2"),  # the titled owner; 2 is not in the id
        ("AI2", "c4", "AI2", None),  # a word of the name part is gguf-py's
    ],
    ids=["titled-owner", "name-word"],
)
def test_only_what_gguf_py_derives_from_the_id_is_left_out(
    tmp_path: Path,
    organization: str,
    version: str,
    creator: str | None,
    read_version: str | None,
) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "C4"),
        _text("general.dataset.0.organization", organization),
        _text("general.dataset.0.version", version),
        _text("general.dataset.0.repo_url", "https://huggingface.co/allenai/c4"),
    )
    data = meta.datasets[0].metadata
    assert (data.creator, data.version) == (creator, read_version)


def test_an_author_or_description_from_name_words_is_read(tmp_path: Path) -> None:
    """gguf-py derives only the organisation and the version from the id."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "C4"),
        _text("general.dataset.0.author", "c4"),
        _text("general.dataset.0.description", "c4"),
        _text("general.dataset.0.repo_url", "https://huggingface.co/allenai/c4"),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.creator, data.description) == ("allenai/c4", "c4", "c4")


@pytest.mark.parametrize(
    "repo_url",
    [
        "https://huggingface.co/datasets/teknium/OpenHermes-2.5/",
        "https://HuggingFace.co/datasets/c4",  # a legacy id, any host case
    ],
    ids=["dataset-page", "legacy-id"],
)
def test_a_hub_dataset_page_names_the_dataset_by_its_hub_id(
    tmp_path: Path, repo_url: str
) -> None:
    """A dataset page is a dataset whatever the entry's name; its stated
    fields are the writer's own (not gguf-py's), so all are read."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "Anything"),
        _text("general.dataset.0.organization", "Allenai"),
        _text("general.dataset.0.repo_url", repo_url),
    )
    data = meta.datasets[0].metadata
    name = repo_url.rstrip("/").split("/datasets/")[1]
    assert (data.name, data.download_url, data.creator) == (name, repo_url, "Allenai")
    assert data.provenance == {
        "name": _HUB,
        "download_url": stated(_F, _URL_KEY),
        "creator": stated(_F, "general.dataset.0.organization"),
    }


@pytest.mark.parametrize(
    "repo_url",
    [
        "https://huggingface.co/papers/2301.00001",  # the name is not its title
        "https://huggingface.co/allenai/d",  # a model page, not gguf-py's
        "https://huggingface.co:abc/allenai/c4",  # a port, even unparsable
        "https://huggingface.co:99999/allenai/c4",
        "https://huggingface.co:443/allenai/c4",
        "https://huggingface.co./allenai/c4",
        "ftp://huggingface.co/allenai/c4",
        "https://huggingface.co/allenai",  # one segment: a model, if anything
        "https://huggingface.co/allenai/c4/tree/main",
        "https://huggingface.co/datasets/a/b/c",
        "https://huggingface.co/datasets/",
        "https://huggingface.co/datasets/allenai/c4?x=1",
        "https://huggingface.co/datasets/allenai/c4#x",
        "https://huggingface.co/allenai/c4?x=1",
        "https://huggingface.co/allenai/c4#x",
        "https://u@huggingface.co/allenai/c4",
        "https://hf.co/allenai/c4",
        "https://HuggingFace.co/allenai/c4",  # gguf-py's pattern: exact case
        "https://huggingface.co/allenai/c4/",
        "https://huggingface.co/datasets/a--b/c",  # no Hub id
        "https://huggingface.co/datasets/docs/x",  # a reserved owner
        "https://huggingface.co/datasets/Models/y",
    ],
)
def test_any_other_repo_url_is_kept_as_written(tmp_path: Path, repo_url: str) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "C4"),
        _text("general.dataset.0.organization", "Allenai"),
        _text("general.dataset.0.repo_url", repo_url),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.download_url, data.creator) == ("C4", repo_url, "Allenai")


def test_gguf_py_s_legacy_dataset_page_drops_what_it_made_up(
    tmp_path: Path,
) -> None:
    """gguf-py's pattern splits a card's ``.../datasets/wikitext-103`` link
    into the owner ``datasets`` and the name ``wikitext-103``."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "Wikitext 103"),
        _text("general.dataset.0.organization", "Datasets"),
        _text("general.dataset.0.version", "103"),
        _text(
            "general.dataset.0.repo_url",
            "https://huggingface.co/datasets/wikitext-103",
        ),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.creator, data.version) == ("wikitext-103", None, None)


#: Site areas of the Hub, no dataset's owner in any case ("Models").
_AREAS = ("api", "blog", "collections", "docs", "papers", "spaces", "Models")


@pytest.mark.parametrize(
    ("url", "name", "organization"),
    [
        *((f"https://huggingface.co/{area}/x", "X", area.title()) for area in _AREAS),
        ("https://huggingface.co/papers/2301.00001", "2301.00001", "Papers"),
        ("https://huggingface.co/a--b/c", "C", "A B"),  # no Hub id
    ],
    ids=[*_AREAS, "paper-id", "no-hub-id"],
)
def test_a_split_gguf_py_wrote_that_is_no_dataset_id_stays_as_written(
    tmp_path: Path, url: str, name: str, organization: str
) -> None:
    """Without the organisation gguf-py made up."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", name),
        _text("general.dataset.0.organization", organization),
        _text("general.dataset.0.repo_url", url),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.download_url, data.creator) == (name, url, None)


@pytest.mark.parametrize(
    ("version", "read"),
    [("v1-2", None), ("instruct-2", None), ("2-v1", "2-v1"), ("v1-3", "v1-3")],
)
def test_a_version_gguf_py_joined_from_name_words_is_left_out(
    tmp_path: Path, version: str, read: str | None
) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "Foo Instruct v1 2"),
        _text("general.dataset.0.version", version),
        _text(
            "general.dataset.0.repo_url",
            "https://huggingface.co/o/foo-instruct-v1-2",
        ),
    )
    assert meta.datasets[0].metadata.version == read


@pytest.mark.parametrize(
    "listed",
    ["AllenAI/C4", "https://huggingface.co/datasets/allenai/c4"],
    ids=["hub-id", "dataset-page"],
)
def test_a_hub_repo_url_and_the_spec_array_give_one_dataset(
    tmp_path: Path, listed: str
) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "C4"),
        _text("general.dataset.0.repo_url", "https://huggingface.co/allenai/c4"),
        _listed(listed),
    )
    assert _names(meta) == ["allenai/c4"]
    # The URL is read first: it may name the dataset.
    assert _at(meta) == (f"{_D0}repo_url", f"{_D0}name", "general.datasets")


def test_a_listed_dataset_page_is_named_by_its_hub_id(tmp_path: Path) -> None:
    page, model = "https://huggingface.co/datasets/o/d", "https://huggingface.co/o/d"
    meta = _read(tmp_path, _listed(page, model, "HTTP://huggingface.co/datasets/o/x"))
    # a model-path link is kept as written; a scheme in any case is a link
    assert _names(meta) == ["o/d", model, "o/x"]
    hub, other, _ = (ref.metadata for ref in meta.datasets)
    assert (hub.download_url, other.download_url) == (page, model)
    assert hub.provenance == {
        "name": _HUB.replace(_URL_KEY, "general.datasets"),
        "download_url": _LISTED,
    }


@pytest.mark.parametrize(
    "words",
    [
        "c4",
        "OpenHermes-2.5",
        "ultrachat_200k",
        "open-orca",
        "v2-beta",
        "LLaMA-v1.5-x",
        "1b-instruct",
    ],
)
def test_the_title_is_gguf_py_s(words: str) -> None:
    """Drift guard: Pitloom's copy of ``Metadata.id_to_title``."""
    metadata = pytest.importorskip("gguf.metadata")
    assert id_to_title(words) == metadata.Metadata.id_to_title(words)


def test_an_entry_without_a_name_is_named_by_its_repo_url(tmp_path: Path) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "  "),
        _text("general.dataset.0.organization", "Org"),
        _text("general.dataset.0.repo_url", "https://example.org/d"),
    )
    data = meta.datasets[0].metadata
    assert (data.name, data.download_url, data.creator) == (
        "https://example.org/d",
        "https://example.org/d",
        "Org",
    )
    assert data.provenance["name"] == stated(_F, _URL_KEY)


def test_a_repo_url_that_is_no_url_is_warned_and_left_out(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        meta = _read(
            tmp_path,
            _number("general.dataset.count", 1),
            _text("general.dataset.0.name", "d"),
            _text("general.dataset.0.repo_url", "not a url"),
        )
    assert _names(meta) == ["d"]
    assert meta.datasets[0].metadata.download_url is None
    assert logged_warnings(caplog) == [
        "dataset metadata: SOURCE='m.gguf' FIELD=general.dataset.0.repo_url: "
        "not a URL; skipped"
    ]
    assert _codes(caplog) == ["dataset-field-invalid"]


def test_the_spec_array_names_datasets_and_a_link_is_a_download_location(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        meta = _read(
            tmp_path,
            _listed("OpenAssistant/oasst1", " https://x.org/d ", "", "https://a b"),
        )
    assert _names(meta) == ["OpenAssistant/oasst1", "https://x.org/d", "https://a b"]
    plain, link, broken = (ref.metadata for ref in meta.datasets)
    assert plain.download_url is None  # a name is not guessed into a Hub URL
    assert link.download_url == "https://x.org/d"
    assert plain.provenance == {"name": _LISTED}
    assert link.provenance == {"name": _LISTED, "download_url": _LISTED}
    # a link with a space is a name only, with the not-a-URL warning
    assert broken.download_url is None
    assert logged_warnings(caplog) == [
        "dataset metadata: SOURCE='m.gguf' FIELD=general.datasets: not a URL; skipped"
    ]
    assert _codes(caplog) == ["dataset-field-invalid"]
    assert meta.provenance["dataset"] == _LISTED


def test_entry_fields_are_read_as_their_kind(tmp_path: Path) -> None:
    """A version may be a number; a creator must be text, and a blank or
    non-text ``author`` gives way to ``organization``."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 2),
        _text("general.dataset.0.name", "a"),
        _number("general.dataset.0.version", 2),
        _number("general.dataset.0.author", 5),
        _text("general.dataset.0.organization", "Org"),
        _text("general.dataset.1.name", "b"),
        _text("general.dataset.1.author", "  "),
        _text("general.dataset.1.organization", "Org"),
    )
    first, second = (ref.metadata for ref in meta.datasets)
    assert (first.version, first.creator, second.creator) == ("2", "Org", "Org")


def _two_releases(tmp_path: Path, second: str) -> AiModelMetadata:
    """Entries ``d`` 1 and ``d`` *second*, the first located, the second
    described, and an array element ``d``."""
    return _read(
        tmp_path,
        _number("general.dataset.count", 2),
        _text("general.dataset.0.name", "d"),
        _text("general.dataset.0.version", "1"),
        _text("general.dataset.0.repo_url", "https://x.org/d1"),
        _text("general.dataset.1.name", "d"),
        _text("general.dataset.1.version", second),
        _text("general.dataset.1.repo_url", "https://x.org/d2"),
        _text("general.dataset.1.description", "Second"),
        _listed("d"),
    )


def test_one_name_at_two_versions_is_two_datasets(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The array element is another spelling of the first entry."""
    with caplog.at_level(logging.INFO):
        meta = _two_releases(tmp_path, "2")
    data = [ref.metadata for ref in meta.datasets]
    assert [(d.name, d.version, d.download_url) for d in data] == [
        ("d", "1", "https://x.org/d1"),
        ("d", "2", "https://x.org/d2"),
    ]
    assert data[0].description is None
    assert not logged_warnings(caplog)
    # The element joined: the array's key after the first entry's keys.
    one = ("name", "repo_url", "version")
    assert _at(meta) == (
        *(_D0 + key for key in one),
        "general.datasets",
        *(f"general.dataset.1.{key}" for key in (*one, "description")),
    )


def test_one_name_at_one_version_is_one_dataset_and_a_dropped_fact_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The first entry is kept; the second fills what it leaves unset and
    its differing location is warned of."""
    with caplog.at_level(logging.WARNING):
        meta = _two_releases(tmp_path, "1")
    (ref,) = meta.datasets
    data = ref.metadata
    assert (data.version, data.download_url, data.description) == (
        "1",
        "https://x.org/d1",
        "Second",
    )
    assert logged_warnings(caplog) == [
        "FILE=m.gguf DATASET='d' FIELD=download_url: references differ; kept the first"
    ]
    assert _codes(caplog) == ["dataset-conflict"]


def test_two_versions_reach_the_sbom_as_one_package_with_a_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The assembler's fold names one dataset by its name: it keeps the
    first version and says so."""
    meta = _two_releases(tmp_path, "2")
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    with caplog.at_level(logging.WARNING):
        graph = json.loads(build_model(meta, creation).to_json())["@graph"]
    (package,) = [e for e in graph if e["type"] == "dataset_DatasetPackage"]
    assert package["software_packageVersion"] == "1"
    assert [w for w in logged_warnings(caplog) if "DATASET='d'" in w] == [
        "FILE=m.gguf DATASET='d' FIELD=version: references differ; kept the first",
        "FILE=m.gguf DATASET='d' FIELD=download_url: references differ; kept the first",
    ]
    assert _codes(caplog) == ["dataset-conflict"] * 2


def test_a_field_differing_in_three_entries_of_one_dataset_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pairs = [_number("general.dataset.count", 3)]
    for index in range(3):
        pairs.append(_text(f"general.dataset.{index}.name", "d"))
        pairs.append(
            _text(f"general.dataset.{index}.repo_url", f"https://x.org/{index}")
        )
    with caplog.at_level(logging.WARNING):
        meta = _read(tmp_path, *pairs)
    assert [ref.metadata.download_url for ref in meta.datasets] == ["https://x.org/0"]
    assert logged_warnings(caplog) == [
        "FILE=m.gguf DATASET='d' FIELD=download_url: references differ; kept the first"
    ]
    assert _codes(caplog) == ["dataset-conflict"]


def test_an_element_joins_the_first_entry_of_its_name_in_any_spelling(
    tmp_path: Path,
) -> None:
    """``O/D`` and ``o/d`` are one Hub id; the element fills the first
    entry's location, not the second's."""
    page = "https://huggingface.co/datasets/o/d"
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 2),
        _text("general.dataset.0.name", "O/D"),
        _text("general.dataset.0.version", "1"),
        _text("general.dataset.1.name", "O/D"),
        _text("general.dataset.1.version", "2"),
        _listed(page),
    )
    data = [ref.metadata for ref in meta.datasets]
    assert [(d.name, d.version, d.download_url) for d in data] == [
        ("O/D", "1", page),
        ("O/D", "2", None),
    ]


def test_a_repeated_element_is_read_and_warned_of_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        meta = _read(tmp_path, _listed("https://a b", "https://a b"))
    assert _names(meta) == ["https://a b"]
    assert len(logged_warnings(caplog)) == 1


def test_the_last_entry_a_count_names_is_read(tmp_path: Path) -> None:
    """The count is bounded by the file's fields (here 5, with the
    reader's header fields), never below the ids it names."""
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 5),
        _text("general.dataset.4.name", "d"),
    )
    assert _names(meta) == ["d"]


def test_a_huge_count_reads_no_more_ids_than_the_file_has_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    real = _gguf_datasets._numbered_entry  # pylint: disable=protected-access

    def spy(fields: dict[str, object], index: int, *rest: Any) -> object:
        calls.append(index)
        return real(fields, index, *rest)

    monkeypatch.setattr(_gguf_datasets, "_numbered_entry", spy)
    _read(tmp_path, _number("general.dataset.count", 0xFFFFFFFF))
    assert 0 < len(calls) < 10


def test_a_listed_name_keeps_bytes_that_are_not_utf8(tmp_path: Path) -> None:
    raw = b"d\xff"
    pair = array(STRING, 1, struct.pack("<Q", len(raw)) + raw, key=b"general.datasets")
    meta = _read(tmp_path, pair)
    assert _names(meta) == ["d\udcff"]


def test_a_plain_http_link_is_a_download_location(tmp_path: Path) -> None:
    meta = _read(tmp_path, _listed("http://x.org/d"))
    assert meta.datasets[0].metadata.download_url == "http://x.org/d"


def test_the_real_cap_keeps_a_thousand(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        meta = _read(tmp_path, _listed(*(f"d{i}" for i in range(1001))))
    assert len(meta.datasets) == 1000
    assert "1000-dataset GGUF-datasets cap" in logged_warnings(caplog)[0]


def test_imatrix_calibration_data_is_never_a_dataset(tmp_path: Path) -> None:
    meta = _read(tmp_path, _text("quantize.imatrix.dataset", "imatrix-training-3"))
    assert not meta.datasets
    assert "dataset" not in meta.provenance
    assert meta.properties["quantize.imatrix.dataset"] == "imatrix-training-3"


@pytest.mark.parametrize(
    "pairs",
    [
        # a count the file has no entries for: bounded by the keys there are
        (_number("general.dataset.count", 0xFFFFFFFF),),
        (_text("general.dataset.count", "1"), _text("general.dataset.0.name", "d")),
        (
            kv(b"general.dataset.count", BOOL, b"\x01"),
            _text("general.dataset.0.name", "d"),
        ),
        (_text("general.dataset.0.name", "d"),),  # no count: no entries
        (array(UINT32, 1, struct.pack("<I", 1), key=b"general.datasets"),),
        (array(STRING, 0, key=b"general.datasets"),),
    ],
    ids=[
        "huge-count",
        "text-count",
        "bool-count",
        "no-count",
        "number-array",
        "empty-array",
    ],
)
def test_no_dataset_from_what_names_none_and_no_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, pairs: tuple[bytes, ...]
) -> None:
    with caplog.at_level(logging.WARNING):
        meta = _read(tmp_path, *pairs)
    assert not meta.datasets
    assert "dataset" not in meta.provenance
    assert not logged_warnings(caplog)


def test_over_the_cap_keeps_the_first_and_warns_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        _gguf_datasets, "GGUF_DATASETS_CAP", Cap(2, "dataset", "GGUF-datasets")
    )
    with caplog.at_level(logging.WARNING):
        meta = _read(tmp_path, _listed("a", "a", "b", "c", "d"))
    assert _names(meta) == ["a", "b"]
    assert meta.provenance["dataset"] == _LISTED + " | Change: cut"
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert record.name == _gguf_datasets.log.name  # a scan relays it
    assert record.getMessage().startswith("FILE=")  # and names the model
    assert "2-dataset GGUF-datasets cap; the first 2 kept" in record.getMessage()


@pytest.mark.parametrize(("listed", "cut"), [(2, False), (3, True)])
def test_the_dataset_claim_is_cut_only_past_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listed: int, cut: bool
) -> None:
    """At the cap the claim is as read; one more: ``Change: cut``."""
    monkeypatch.setattr(
        _gguf_datasets, "GGUF_DATASETS_CAP", Cap(2, "dataset", "GGUF-datasets")
    )
    meta = _read(tmp_path, _listed(*"abc"[:listed]))
    assert len(meta.datasets) == 2
    assert meta.provenance["dataset"] == _LISTED + (" | Change: cut" if cut else "")


def test_a_listed_name_past_the_cap_is_not_in_the_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        _gguf_datasets, "GGUF_DATASETS_CAP", Cap(1, "dataset", "GGUF-datasets")
    )
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "a"),
        _listed("x"),
    )
    assert _names(meta) == ["a"]
    kept = stated(_F, "general.dataset.0.name") + " | Change: cut"
    assert meta.provenance["dataset"] == kept


def test_the_sbom_links_each_dataset_with_trained_on(tmp_path: Path) -> None:
    meta = _read(
        tmp_path,
        _number("general.dataset.count", 1),
        _text("general.dataset.0.name", "d"),
        _text("general.dataset.0.repo_url", "https://example.org/d"),
        _listed("e"),
    )
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    graph = json.loads(build_model(meta, creation).to_json())["@graph"]
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    (model,) = [e for e in graph if e["type"] == "ai_AIPackage"]
    trained = [e for e in graph if e.get("relationshipType") == "trainedOn"]
    assert [r["from"] for r in trained] == [model["spdxId"]] * 2
    datasets = [by_id[t] for r in trained for t in r["to"]]
    assert sorted(d["name"] for d in datasets) == ["d", "e"]
    (located,) = [d for d in datasets if "software_downloadLocation" in d]
    assert located["software_downloadLocation"] == "https://example.org/d"
