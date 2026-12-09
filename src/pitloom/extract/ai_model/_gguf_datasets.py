# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The training datasets a GGUF file names, in its two spellings.

The ggml spec (``docs/gguf.md``) defines ``general.datasets``, a string
array of "datasets that the model was trained upon". llama.cpp's ``gguf-py``
writes ``general.dataset.count`` and ``general.dataset.{id}.{name, author,
version, organization, description, url, doi, uuid, repo_url}`` instead,
from the model card's ``datasets``. Both are read, the numbered entries
first; each becomes a ``trainedOn`` dataset, as a Hub model card's
``datasets`` does.

``gguf-py`` turns a card's Hub id ``owner/name`` into ``name`` =
``id_to_title(name)``, ``organization`` = ``id_to_title(owner)``, a
``version`` guessed from the name, and the model-path URL
``https://huggingface.co/owner/name`` as ``repo_url``; a card's link
``https://huggingface.co/<a>/<b>`` it splits the same way. An entry whose
``repo_url`` matches gguf-py's pattern and whose ``name`` is that title of
the name part was written so: the made-up organisation and version are not
read, and it is named by the Hub id, located at the dataset's page, as the
Hub route names and places a card's dataset (unless the first part is a
site area such as ``papers``). A ``repo_url`` (or ``general.datasets``
link) that is a Hub dataset page, ``https://huggingface.co/datasets/<id>``,
names the dataset by that id too, unless its owner is such a name
(:func:`~pitloom.core.hub_dataset_id.hub_dataset_page`). Any other link
stays as written; the stated values stay in ``properties``. A card's id
with no owner gets no ``repo_url``: its titled name and guessed version
cannot be told from stated ones, and are read.

``quantize.imatrix.dataset`` (written by ``llama-quantize``) names the
calibration text of an importance matrix, not training data: it is never a
dataset here, and stays in ``properties``.

See also: :mod:`pitloom.extract.ai_model.gguf` (the reader) and
:mod:`pitloom.core.dataset_names` (one name per dataset, the count cap).
"""

from __future__ import annotations

import dataclasses
import logging
import re
from collections.abc import Iterator, Mapping, Sequence
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_cap
from pitloom.core.dataset_merge import merge_dataset_into
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.dataset_names import (
    MAX_CARD_DATASETS,
    DatasetIdentity,
    dataset_identity,
    dataset_key,
    distinct_datasets,
)
from pitloom.core.hub_dataset_id import (
    HUB_DATASET_ID_METHOD,
    HUB_DATASETS_PREFIX,
    hub_dataset_page,
    is_hub_dataset_id,
)
from pitloom.core.legacy_entry import (
    LegacyForm,
    claim_entry,
    legacy_claim_entry,
    record_claim,
    record_legacy_claim,
)
from pitloom.extract.ai_model._content_claims import (
    keys_location,
    model_claim,
    record_model_claim,
)
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.dataset.values import stated_url
from pitloom.messages.datasets import DatasetModel
from pitloom.messages.files import Cap

log = logging.getLogger(__name__)

#: The spec's string array of dataset names or links.
DATASETS_KEY = "general.datasets"
#: llama.cpp's count of numbered dataset entries.
DATASET_COUNT_KEY = "general.dataset.count"
#: The prefix of a numbered entry's keys: ``general.dataset.<id>.<field>``.
_ENTRY_PREFIX = "general.dataset."
#: How the provenance names the numbered entries as one field.
_NUMBERED_FIELD = _ENTRY_PREFIX + "<id>.*"

#: The most datasets read from one GGUF file, as for a model card.
GGUF_DATASETS_CAP = Cap(MAX_CARD_DATASETS, "dataset", "GGUF-datasets")

#: :class:`~pitloom.core.dataset_metadata.DatasetMetadata` field -> the
#: entry keys stating it, in the order tried. ``url`` is a home page or
#: paper, not where the data is: only ``repo_url`` is a download location.
_ENTRY_FIELDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("version", ("version",)),
    ("description", ("description",)),
    ("creator", ("author", "organization")),
)


def _entry_key(index: int, field: str) -> str:
    """The key of *field* of the numbered dataset entry *index*."""
    return f"{_ENTRY_PREFIX}{index}.{field}"


_VERSION_WORD = re.compile(r"^(v\d+(?:\.\d+)*|\d.*)$")


def gguf_py_title(text: str) -> str:
    """``gguf-py``'s ``Metadata.id_to_title`` (``gguf/metadata.py``): each
    ``-``/space-separated word title-cased, unless it has a capital or is a
    version or number."""
    return " ".join(
        word.title() if word.islower() and not _VERSION_WORD.match(word) else word
        for word in text.strip().replace("-", " ").split()
    )


#: The ``repo_url`` ``gguf-py`` writes for a card's Hub id ``owner/name``,
#: and the pattern it reads a card's Hub link by (``gguf/metadata.py``).
_GGUF_PY_HUB_URL = re.compile(r"https?://huggingface\.co/([^/]+)/([^/]+)")


class GgufPyId(NamedTuple):
    """The two parts ``gguf-py`` split a card's Hub link or id into."""

    owner: str
    name: str


def _gguf_py_id(repo_url: str, name: str | None) -> GgufPyId | None:
    """The Hub id ``gguf-py`` split *repo_url* into when it wrote the entry:
    its pattern matches and the stated *name* is its title of the name
    part; ``None`` otherwise."""
    match = _GGUF_PY_HUB_URL.fullmatch(repo_url)
    if match is None or name != gguf_py_title(match[2]):
        return None
    return GgufPyId(match[1], match[2])


def _read(
    meta: DatasetMetadata, field: str, label: str, key: str, read: list[str]
) -> None:
    """Record on *meta* that *field* is read at *key* of the file *label*,
    and add *key* to the keys *read*."""
    record_model_claim(meta.provenance, field, label, key)
    read.append(key)


def _hub_entry(
    hub_id: str, page: str | None, label: str, url_key: str
) -> DatasetMetadata:
    """The dataset Hub id *hub_id* names, from the URL at *url_key* of the
    file *label*: named by the id picked out of that URL (``parsed``,
    ``url-path``); located at its dataset *page* when that is the URL
    stated, else at the page derived from the id."""
    meta = DatasetMetadata(
        name=hub_id, download_url=page or HUB_DATASETS_PREFIX + hub_id
    )
    named = model_claim("name", label, url_key)
    named = dataclasses.replace(
        named, method=cm.PARSED, technique=cm.TECHNIQUE_URL_PATH
    )
    record_claim(meta.provenance, named)
    located = model_claim("download_url", label, url_key)
    if page:
        record_claim(meta.provenance, located)
    else:
        # An entry of today's form: the page composed from the id is no
        # read at repo_url, and its claim (Written, Change: respelled)
        # needs a Tool no ruling names.
        derived = LegacyForm(method=HUB_DATASET_ID_METHOD)
        record_legacy_claim(meta.provenance, located, derived)
    return meta


def _named_entry(
    fields: Mapping[str, Any], index: int, file_name: str, read: list[str]
) -> tuple[DatasetMetadata | None, GgufPyId | None]:
    """Entry *index* named and placed, and the Hub id ``gguf-py`` wrote it
    from (``None`` otherwise): by the Hub id of a dataset-page ``repo_url``
    or of one ``gguf-py`` wrote from an ``owner/name`` id, else by its
    ``name`` (then ``repo_url``, its download location); no dataset
    (silently) when it states neither. The keys used join *read*."""
    url_key = _entry_key(index, "repo_url")
    repo_url = stated_url(fields.get(url_key), file_name, url_key)
    name_key = _entry_key(index, "name")
    name = stated_text(fields.get(name_key))
    if repo_url is None:
        written = None
    else:
        written = _gguf_py_id(repo_url, name)
        page_id = hub_dataset_page(repo_url)
        if page_id is not None:
            read.append(url_key)
            return _hub_entry(page_id, repo_url, file_name, url_key), written
        if written is not None and is_hub_dataset_id(hub_id := "/".join(written)):
            # The stated name is read too: it shows gguf-py wrote the URL.
            read.extend((url_key, name_key))
            return _hub_entry(hub_id, None, file_name, url_key), written
    if name is not None:
        meta = DatasetMetadata(name=name)
        _read(meta, "name", file_name, name_key, read)
    elif repo_url is not None:
        meta = DatasetMetadata(name=repo_url)
        _read(meta, "name", file_name, url_key, read)
    else:
        return None, None
    if repo_url:
        meta.download_url = repo_url
        _read(meta, "download_url", file_name, url_key, read)
    return meta, written


def _made_up(key: str, text: str, written: GgufPyId | None) -> bool:
    """Whether entry field *key*'s *text* is what ``gguf-py`` derived from
    the Hub id *written*: the owner's title as ``organization``, or words
    of the name part, ``-``-joined in their order, as ``version``."""
    if written is None:
        return False
    if key == "organization":
        return text == gguf_py_title(written.owner)
    words = iter(written.name.split("-"))
    return key == "version" and all(word in words for word in text.split("-"))


def _numbered_entry(
    fields: Mapping[str, Any], index: int, file_name: str, read: list[str]
) -> DatasetMetadata | None:
    """The dataset of entry *index*, its name and location as
    :func:`_named_entry` gives them and its other stated fields; ``None``
    (silently) when it names none. The keys used join *read*."""
    meta, written = _named_entry(fields, index, file_name, read)
    if meta is None:
        return None
    for attr, keys in _ENTRY_FIELDS:
        for key in keys:
            value = fields.get(_entry_key(index, key))
            text = stated_text(value, scalar=attr == "version")
            if text and not _made_up(key, text, written):
                setattr(meta, attr, text)
                _read(meta, attr, file_name, _entry_key(index, key), read)
                break
    return meta


def _entry_count(fields: Mapping[str, Any]) -> int:
    """``general.dataset.count`` when it is a whole number, else 0; never
    more than the file has keys, so a hostile count costs nothing."""
    count = fields.get(DATASET_COUNT_KEY)
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        return 0
    return min(count, len(fields))


def _listed_names(listed: Sequence[str] | None) -> Iterator[str]:
    """Each element of the ``general.datasets`` array *listed*, as read
    (decoded with ``surrogateescape``); nothing when there is none."""
    if listed is not None:
        yield from listed


def _listed_entry(text: str, file_name: str) -> DatasetMetadata:
    """The dataset a ``general.datasets`` element *text* (stripped) names;
    a link is also its download location, and a Hub dataset page names the
    dataset by its Hub id."""
    url = None
    if text.lower().startswith(("https://", "http://")):
        url = stated_url(text, file_name, DATASETS_KEY)
    hub_id = hub_dataset_page(url) if url else None
    if hub_id is not None:
        return _hub_entry(hub_id, url, file_name, DATASETS_KEY)
    read: list[str] = []
    meta = DatasetMetadata(name=text)
    _read(meta, "name", file_name, DATASETS_KEY, read)
    if url:
        meta.download_url = url
        _read(meta, "download_url", file_name, DATASETS_KEY, read)
    return meta


def _trained_on(meta: DatasetMetadata, said: set[str] | None) -> DatasetReference:
    """The ``trainedOn`` reference to *meta*, with the fields whose
    conflict the reader *said* (``None``: none), so the assembler does not
    say them again."""
    return DatasetReference(
        relationship_type="trainedOn",
        metadata=meta,
        said_conflicts=frozenset(said or ()),
    )


def read_gguf_datasets(
    fields: Mapping[str, Any],
    listed: Sequence[str] | None,
    where: str,
    file_name: str,
) -> tuple[list[DatasetReference], str | None]:
    """The ``trainedOn`` datasets of a GGUF file, and the provenance of the
    model's ``datasets`` field (``None`` with none): one claim, read at the
    keys the datasets kept were read from (one key a string, several a
    list), printed as today's entry.

    The numbered entries come first, then the ``general.datasets``
    elements; each dataset once by its first spelling, the name and version
    its identity (:func:`~pitloom.core.dataset_names.distinct_datasets`): one
    name at two versions is two datasets, which the assembler folds into
    one package with a ``WARNING:``. An element, which states no version,
    is another spelling of the first numbered entry of its name. A later
    entry of a kept identity fills the fields the first leaves unset, with
    a ``WARNING:`` for each that both state differently
    (:func:`~pitloom.core.dataset_merge.merge_dataset_into`, the model
    named by *file_name*, on this reader's logger so that a model scan
    relays it naming the model's stable path), recorded on its reference
    (:attr:`~pitloom.core.dataset_metadata.DatasetReference.said_conflicts`)
    so the assembler does not say it again. At most
    :data:`GGUF_DATASETS_CAP` datasets, with one ``WARNING:`` naming *where*
    when more are listed.

    Args:
        fields: The file's fields as
            :func:`~pitloom.extract.ai_model.gguf.read_gguf` reads them.
        listed: The elements of the ``general.datasets`` array of strings,
            or ``None`` when the file has none.
        where: The model's path, for the over-cap warning.
        file_name: The model's file name, the source of every claim and
            naming it in a URL or a conflict warning (a model scan names it
            by its stable path).
    """
    found: dict[DatasetIdentity, DatasetMetadata] = {}
    # The field each dataset came from, so the provenance names only the
    # fields of the datasets kept.
    origin: dict[DatasetIdentity, str] = {}
    # The keys each kept dataset was read from, its later spellings too.
    keys: dict[DatasetIdentity, list[str]] = {}
    # The fields said to conflict, per dataset name: the line names no
    # version, so two releases share one memo.
    warned: dict[str, set[str]] = {}
    model = DatasetModel(file=file_name)
    # The version of the first numbered entry of each name: an array
    # element, which states none, is another spelling of that entry.
    first_version: dict[str, str | None] = {}

    def keep(
        meta: DatasetMetadata, version: str | None, field: str, read: list[str]
    ) -> None:
        identity = dataset_identity(meta.name, version)
        keys.setdefault(identity, []).extend(read)
        if identity in found:
            merge_dataset_into(
                found[identity],
                meta,
                warned.setdefault(identity[0], set()),
                model,
                say_on=log,
            )
        else:
            found[identity] = meta
            origin[identity] = field

    def entries() -> Iterator[tuple[str, str | None]]:
        for index in range(_entry_count(fields)):
            read: list[str] = []
            meta = _numbered_entry(fields, index, file_name, read)
            if meta is not None:
                first_version.setdefault(dataset_key(meta.name), meta.version)
                keep(meta, meta.version, _NUMBERED_FIELD, read)
                yield meta.name, meta.version
        named: dict[str, tuple[str, str | None]] = {}  # element text -> entry
        for listed_text in _listed_names(listed):
            text = listed_text.strip()
            if text and text not in named:
                meta = _listed_entry(text, file_name)
                version = first_version.get(dataset_key(meta.name))
                named[text] = (meta.name, version)
                keep(meta, version, DATASETS_KEY, [DATASETS_KEY])
            yield named.get(text, (text, None))

    cap = model_cap(GGUF_DATASETS_CAP, "gguf")
    kept = [
        dataset_identity(*entry) for entry in distinct_datasets(entries(), cap, where)
    ]
    if not kept:
        return [], None
    datasets = [_trained_on(found[i], warned.get(i[0])) for i in kept]
    used = dict.fromkeys(origin[i] for i in kept)
    return datasets, _datasets_entry(
        file_name, list(dict.fromkeys(k for i in kept for k in keys[i])), list(used)
    )


def _datasets_entry(label: str, read: list[str], used: list[str]) -> str:
    """The entry of the model's ``datasets``, read at the keys *read* of
    the file *label*: a claim for one key; for several, an entry of today's
    form (a claim string holds no list of keys), ``Field`` the spellings
    *used* (``general.dataset.<id>.*``, ``general.datasets``) joined."""
    claim = model_claim("datasets", label, keys_location(read))
    if len(read) == 1:
        return claim_entry(claim)
    return legacy_claim_entry(claim, LegacyForm(field=", ".join(used)))
