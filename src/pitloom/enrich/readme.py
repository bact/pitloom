# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Local README/model-card YAML frontmatter enrichment.

Deliberately narrow: parses only the leading ``---\\n...\\n---`` YAML
frontmatter block -- the de facto convention Hugging Face model cards
popularised, already handled for *remote* HF models by
:func:`pitloom.extract.remote.huggingface_fetch._load_model_card`. This module closes
the equivalent gap for a *local* model file sitting next to a local
``README.md``/``MODEL_CARD.md``, which no local-format extractor in
:mod:`pitloom.extract.ai_model` (``gguf``, ``safetensors``, ...) reads.

Not prose parsing -- no NLP, no regex-hunting through free text. Only
structured YAML frontmatter fields are read, which keeps this
deterministic and easy to unit test. A card is read up to
:data:`MODEL_CARD_MAX_BYTES`, confined to the model's directory as every
file of a model is (:func:`~pitloom.extract._beside.link_leaves`): a
Hugging Face cache ``snapshots/<rev>/README.md``, a symlink into the
cache's own ``blobs/``, is read; a card that links anywhere else is not,
said once. See
``working-docs/design/sbom-enrichment.md`` for the broader enrichment
design this is one piece of.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, NamedTuple

import yaml

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_card import (
    card_base_model_relation,
    say_unread_card_relation,
)
from pitloom.core.claim import (
    KIND_CARD,
    OUTCOME_FAILED,
    SourceOutcome,
    SourceRef,
)
from pitloom.core.claim.outcome_names import (
    REASON_FORMAT_UNSUPPORTED,
    REASON_SOURCE_MALFORMED,
)
from pitloom.core.frontmatter import (
    frontmatter_failure,
    opens_frontmatter,
    split_frontmatter,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.json_encoding import parser_limit
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.enrich._readme_base_models import (
    add_card_base_models,
    base_model_texts,
)
from pitloom.enrich._readme_datasets import add_card_datasets, card_dataset_texts
from pitloom.enrich._readme_licence import (
    CardLicenceText,
    add_card_licences,
    keeps_own_licence,
)
from pitloom.enrich.base import EnrichmentResult
from pitloom.extract._beside import LeftFolderError, link_leaves, open_regular
from pitloom.extract._license_link import link_failure
from pitloom.extract._license_outcomes import OUTSIDE, POINTER, Unread, not_opened
from pitloom.extract.card_licence import (
    CardLicences,
    card_licences,
)
from pitloom.logging_config import field_loss_suffix, once_path
from pitloom.messages import emit
from pitloom.messages.file_discovery import warn_dir_unlistable
from pitloom.messages.files import (
    FILE_UNREADABLE_OUTSIDE_MODEL,
    OUTSIDE_MODEL_LINE,
    Cap,
    warn_file_unreadable,
    warn_over_cap,
)
from pitloom.messages.text import (
    CARD_ENCODING_LINE,
    CARD_LIMIT_LINE,
    CARD_LINE,
    CARD_MALFORMED,
    CARD_POINTER_LINE,
    warn_lone_surrogates,
)

log = logging.getLogger(__name__)

#: Candidate model-card filenames, in priority order. Matched
#: case-insensitively against what's actually on disk, same convention as
#: ``_license_file_name.py``'s ``_LICENSE_STEMS``.
_MODEL_CARD_STEMS = ("README.md", "MODEL_CARD.md")

#: The most bytes of a model card read. Only its leading YAML frontmatter
#: is used; a Hugging Face card is some KiB to a few hundred (a long
#: ``model-index`` of evaluation results included), so 1 MiB holds any
#: real frontmatter while a crafted multi-gigabyte card is never read whole.
MODEL_CARD_MAX_BYTES = 1024 * 1024
#: :data:`MODEL_CARD_MAX_BYTES` as :func:`~pitloom.messages.files.warn_over_cap`
#: names it, once per card and process (each model in a directory reads it).
MODEL_CARD_CAP = Cap(MODEL_CARD_MAX_BYTES, "byte", "model-card")


@dataclass(frozen=True)
class CardKind:
    """A kind of card with YAML frontmatter, as its warnings name it."""

    #: Candidate filenames, in priority order, matched case-insensitively.
    stems: tuple[str, ...]
    #: The card's name in a warning (``"model card"``): one of
    #: :data:`pitloom.messages.CARD_KINDS`.
    label: str
    #: The read cap, named for this kind.
    cap: Cap
    #: What a warning that names no catalogued line says is lost
    #: (:func:`field_loss_suffix`); a catalogued line's entry says it.
    fields_skipped: str
    #: What the card is read for, as a ``file-unreadable`` or
    #: ``dir-unlistable`` line says it: one of
    #: :data:`pitloom.messages.READ_USES`.
    use: str


#: A model card: ``license``, ``datasets``, ``base_model`` and
#: ``base_model_relation`` are read.
MODEL_CARD = CardKind(
    _MODEL_CARD_STEMS,
    "model card",
    MODEL_CARD_CAP,
    field_loss_suffix(
        "skipped", "license", "datasets", "base_model", "base_model_relation"
    ),
    use="for the model card",
)
#: A dataset card (Hugging Face convention: the dataset's ``README.md``),
#: read by :mod:`pitloom.extract.dataset.card`.
DATASET_CARD = CardKind(
    ("README.md",),
    "dataset card",
    Cap(MODEL_CARD_MAX_BYTES, "byte", "dataset-card"),
    field_loss_suffix(
        "skipped",
        "license",
        "license_name",
        "license_link",
        "version",
        "tags",
        "pretty_name",
    ),
    use="for the dataset card",
)


def find_card_file(directory: Path, kind: CardKind = MODEL_CARD) -> Path | None:
    """The first existing *kind* card file in *directory*, or ``None``.
    Of several files spelling one stem in different case (``README.md``,
    ``readme.md``), the one spelt as the stem, else the first by name: the
    same on every file system, whatever order it lists them in. A
    directory that cannot be listed has none, with one ``WARNING:``
    (``dir-unlistable``) naming it as given; an absent one has none,
    quietly."""
    wanted = {stem.lower() for stem in kind.stems}
    try:
        found = sorted(
            (p for p in directory.iterdir() if p.name.lower() in wanted),
            key=lambda p: p.name,
        )
    except OSError as exc:
        if not is_missing_errno(exc):
            warn_dir_unlistable(log, exc, directory=directory, use=kind.use)
        return None
    files = [p for p in found if os.path.isfile(p)]
    # one that is a link to nothing is said where it is read
    files = files or [p for p in found if link_failure(p) is not None]
    for stem in kind.stems:
        matches = [p for p in files if p.name.lower() == stem.lower()]
        exact = [p for p in matches if p.name == stem]
        if exact or matches:
            return (exact or matches)[0]
    return None


def _frontmatter_block(text: str) -> str | None:
    """The text between *text*'s leading ``---`` line and the next one, or
    ``None`` when it does not start with one or it is not closed."""
    split = split_frontmatter(text)
    return None if split is None else split[0]


def _find_model_card_file(model_dir: Path) -> Path | None:
    """Return the first existing model-card file in *model_dir*, or ``None``."""
    return find_card_file(model_dir, MODEL_CARD)


class Card(NamedTuple):
    """A card as read."""

    text: str
    #: Its frontmatter; ``None`` when it has none, or none that reads.
    frontmatter: dict[str, Any] | None
    #: Whether it has a frontmatter that does not parse.
    malformed: bool


def _parse_frontmatter(text: str, kind: CardKind = MODEL_CARD, *, shown: str) -> Card:
    """The card *text* with its leading ``---\\n...\\n---`` YAML block as a
    dict: ``None`` when absent, malformed (one ``WARNING:``,
    ``card-malformed``, naming the card *shown*, once however many models
    share it), or not a mapping at the top level (quietly: it states none of
    the keys read)."""
    block = _frontmatter_block(text)
    if block is None:
        return Card(text, None, malformed=False)
    try:
        data = yaml.safe_load(block)
    # Any failure of the parser on a third party's text is a parse failure:
    # besides YAMLError, PyYAML raises a bare ValueError for an impossible
    # date (2024-02-30) or an integer over Python's digit limit, and deep
    # nesting exhausts the recursion limit.
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_LINE if parser_limit(exc) is None else CARD_LIMIT_LINE,
            once=f"card-malformed:{kind.label}:{once_path(shown)}",
            file=shown,
            card=kind.label,
            failure=frontmatter_failure(text, exc),
        )
        return Card(text, None, malformed=True)
    return Card(text, data if isinstance(data, dict) else None, malformed=False)


def _read_card(
    card_path: Path, kind: CardKind, shown: str, folder: Path | None
) -> str | Unread | None:
    """*card_path*'s text, its first :data:`MODEL_CARD_MAX_BYTES` (one byte
    past them read, never the rest), a UTF-8 BOM dropped; why not, with a
    ``WARNING:`` naming it *shown*, when it cannot be read
    (``file-unreadable``: what the system reported, never the path it
    names) or is over the cap with a frontmatter not closed within it. A
    frontmatter closed within the cap is the one the whole card holds, and a
    card not starting with one holds none, so neither warns. One that is a Git LFS
    pointer or in UTF-16 is not read (``card-malformed``). A card that
    vanished since it was found is absent: ``None``, quiet. With *folder* (the
    model's directory), a card that is a link out of it is not opened, and
    one that leaves it once opened is not read
    (:func:`~pitloom.extract._beside.open_regular`), said once
    (``file-unreadable/outside-model``)."""
    if folder is not None and link_leaves(card_path, folder):
        _say_outside(shown)
        return OUTSIDE
    try:
        with (
            card_path.open("rb")
            if folder is None
            else open_regular(card_path, folder=folder)
        ) as fh:
            raw = fh.read(MODEL_CARD_MAX_BYTES + 1)
    except LeftFolderError:
        _say_outside(shown)
        return OUTSIDE
    except OSError as exc:
        failure = link_failure(card_path) if is_missing_errno(exc) else exc
        if failure is None:
            return None
        # Once: several models may share the card.
        key = f"card-unreadable:{once_path(shown)}"
        warn_file_unreadable(log, failure, file=shown, use=kind.use, once=key)
        return not_opened(failure)
    return _card_text(raw, kind, shown)


def _no_card_text(text: str, kind: CardKind, shown: str) -> Unread:
    """Why the *kind* card named *shown*, which holds *text*, is not read, said once:
    a Git LFS pointer, or text of two or four bytes a character."""
    is_pointer = is_pointer_text(text)
    emit(
        log,
        CARD_MALFORMED,
        logging.WARNING,
        line=CARD_POINTER_LINE if is_pointer else CARD_ENCODING_LINE,
        once=f"card-no-text:{once_path(shown)}",
        file=shown,
        card=kind.label,
    )
    if is_pointer:
        return POINTER
    return Unread(OUTCOME_FAILED, REASON_FORMAT_UNSUPPORTED)


def _card_text(raw: bytes, kind: CardKind, shown: str) -> str | Unread:
    """The text of the *kind* card named *shown*, which starts with *raw*, or why
    it is not read (:func:`_read_card`)."""
    text = raw[:MODEL_CARD_MAX_BYTES].decode("utf-8-sig", errors="replace")
    if is_pointer_text(text) or "\0" in text[:4]:
        return _no_card_text(text, kind, shown)
    over = len(raw) > MODEL_CARD_MAX_BYTES
    if over and opens_frontmatter(text) and _frontmatter_block(text) is None:
        outcome = "frontmatter not closed within it; skipped" + kind.fields_skipped
        warn_over_cap(log, kind.cap, shown, outcome, once=True, key=once_path(shown))
        return Unread(OUTCOME_FAILED, REASON_SOURCE_MALFORMED, kind.cap.note)
    return text


def _say_outside(shown: str) -> None:
    """Say, once, that the card named *shown* is a link out of its model's
    directory and is not read."""
    emit(
        log,
        FILE_UNREADABLE_OUTSIDE_MODEL,
        logging.WARNING,
        line=OUTSIDE_MODEL_LINE,
        once=f"outside-model:{once_path(shown)}",
        file=shown,
    )


def read_card(
    card_path: Path,
    kind: CardKind = MODEL_CARD,
    *,
    name: str | None = None,
    folder: Path | None = None,
    unread: list[Unread] | None = None,
) -> Card | None:
    """The text of the *kind* card at *card_path*, within
    :data:`MODEL_CARD_MAX_BYTES`, and its frontmatter as
    :func:`read_card_frontmatter` gives it; ``None`` when the card cannot
    be read (one ``WARNING:``), or, with *folder*, is a link out of it
    (:func:`_read_card`). A warning names the card by *name* when
    given (a downloaded card's local path is no name for it), else by
    *card_path*; it gives the failure without a path in it. Why a card that is
    there was not read, or whose frontmatter does not parse, is added to *unread*."""
    shown = str(card_path) if name is None else name
    text = _read_card(card_path, kind, shown, folder)
    if isinstance(text, Unread) and unread is not None:
        unread.append(text)
    if not isinstance(text, str):
        return None
    card = _parse_frontmatter(text, kind, shown=shown)
    if card.malformed and unread is not None:
        unread.append(Unread(OUTCOME_FAILED, REASON_SOURCE_MALFORMED))
    return card


def read_card_frontmatter(
    card_path: Path, kind: CardKind = MODEL_CARD, *, folder: Path | None = None
) -> dict[str, Any] | None:
    """The leading YAML frontmatter of the *kind* card at *card_path*, as a
    mapping; ``None`` when it has none (silently) or it cannot be read or
    parsed (one ``WARNING:``), or, with *folder*, is a link out of it
    (:func:`read_card`). Read within :data:`MODEL_CARD_MAX_BYTES`.
    A caller reads only the keys it uses, and only their plain values: YAML
    aliases can make the rest an expanded tree of exponential size."""
    read = read_card(card_path, kind, folder=folder)
    return None if read is None else read.frontmatter


def _model_frontmatter(
    model: AiModelMetadata, card_path: Path, model_dir: Path
) -> dict[str, Any] | None:
    """The frontmatter of the card of *model* at *card_path*; one that is not
    read or does not parse is a source outcome of the model, and leaves its
    licence open."""
    unread: list[Unread] = []
    card = read_card(card_path, MODEL_CARD, folder=model_dir, unread=unread)
    for why in unread:
        model.card_unread = card_path.name
        source = SourceRef(label=card_path.name, kind=KIND_CARD)
        model.source_outcome.append(SourceOutcome(source=source, **why._asdict()))
    return None if card is None else card.frontmatter


# pylint: disable-next=too-few-public-methods
class ReadmeEnricher:
    """Fills license/dataset gaps from a local model card's YAML frontmatter,
    and adds the base models and the licences it declares that the model
    does not (:mod:`pitloom.enrich._readme_licence`).

    Otherwise gap-filling only: never overwrites a value the model's own extractor
    already populated, same "primary wins" discipline as
    :func:`pitloom.core.project.merge_project_metadata`.
    """

    name: ClassVar[str] = "readme"

    def enrich(self, model: AiModelMetadata, *, model_dir: Path) -> EnrichmentResult:
        card_path = _find_model_card_file(model_dir)
        if card_path is None:
            return EnrichmentResult(source_name=self.name)

        frontmatter = _model_frontmatter(model, card_path, model_dir)
        if frontmatter is None:
            return EnrichmentResult(source_name=self.name)
        # Only the keys read below, and only their texts: YAML aliases
        # make the whole frontmatter an expanded tree of exponential size (or
        # a cycle), and a list one text repeated past any size: each object
        # is read once. A "\ud800" in YAML is a lone surrogate no output can
        # hold: card_licences() has escaped its own.
        licences = (
            CardLicences()
            if keeps_own_licence(model)
            else card_licences(frontmatter, str(card_path))
        )
        relation_value = frontmatter.get("base_model_relation")
        say_unread_card_relation(relation_value, str(card_path))
        relation = card_base_model_relation(relation_value)
        read = {
            "base_model": base_model_texts(frontmatter.get("base_model"), card_path),
            "base_model_relation": None if relation is None else relation.word,
            "datasets": card_dataset_texts(frontmatter.get("datasets"), card_path),
        }
        read, lone = escape_lone_surrogates_in(read)
        if lone or licences.lone:
            warn_lone_surrogates(log, file=card_path, once=True)
        if relation is not None:
            relation = relation._replace(word=read["base_model_relation"])

        # A value that names no licence stands where the card states no other.
        alone = CardLicences((licences.vague,) if licences.vague else ())
        silent = not model.license
        changed = add_card_licences(
            model,
            CardLicenceText(
                licences.stated or alone.stated,
                licences.vague if licences.texts else None,
                licences.other.name if licences.other else None,
                card_path.name,
                str(card_path),
            ),
        )
        if licences.vague and (silent or changed):
            # as a Hub card's: the value that names no licence, as written
            model.extra_data.setdefault("hf.license_raw", licences.vague)

        bases = add_card_base_models(model, read["base_model"], card_path, relation)
        changed += bases.fields
        filled: list[str] = []
        if read["datasets"]:
            added, filled = add_card_datasets(
                model, read["datasets"], card_path, bases.unapplied
            )
            changed.extend(added)

        return EnrichmentResult(
            source_name=self.name,
            fields=changed,
            filled_datasets=filled,
            held_bases=bases.held,
            related_held=bases.related_held,
        )


__all__ = [
    "DATASET_CARD",
    "MODEL_CARD",
    "Card",
    "CardKind",
    "ReadmeEnricher",
    "find_card_file",
    "read_card",
    "read_card_frontmatter",
]
