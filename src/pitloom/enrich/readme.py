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
:data:`MODEL_CARD_MAX_BYTES`, not confined to the model's directory: a
Hugging Face cache ``snapshots/<rev>/README.md`` is a symlink into
``blobs/``. See
``working-docs/design/sbom-enrichment.md`` for the broader enrichment
design this is one piece of.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar

import yaml

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_models import (
    BASE_MODEL_FIELD,
    BASE_MODELS_ENRICHED,
    CARD_BASE_MODELS_CAP,
    StatedBase,
    base_models_entry,
    card_base_models,
    distinct_bases,
)
from pitloom.core.claim import (
    DECLARED,
    KIND_CARD,
    ORIGINATOR,
    Claim,
    ClaimText,
    SourceRef,
)
from pitloom.core.claim.entry import entry_claims
from pitloom.core.dataset_merge import dataset_model, merge_dataset_into
from pitloom.core.dataset_metadata import DatasetReference
from pitloom.core.dataset_names import CARD_DATASETS_CAP, dataset_key
from pitloom.core.frontmatter import opens_frontmatter, split_frontmatter
from pitloom.core.hub_dataset_id import (
    CARD_DATASETS_FIELD,
    CardDatasetSource,
    hub_card_datasets,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.enrich.base import EnrichedField, EnrichmentResult
from pitloom.logging_config import field_loss_suffix
from pitloom.messages import emit
from pitloom.messages.files import (
    Cap,
    warn_dir_unlistable,
    warn_file_unreadable,
    warn_over_cap,
)
from pitloom.messages.text import CARD_MALFORMED, warn_lone_surrogates

log = logging.getLogger(__name__)

#: Candidate model-card filenames, in priority order. Matched
#: case-insensitively against what's actually on disk, same convention as
#: ``_license_detect.py``'s ``_LICENSE_STEMS``.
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


#: A model card: ``license``, ``datasets`` and ``base_model`` are read.
MODEL_CARD = CardKind(
    _MODEL_CARD_STEMS,
    "model card",
    MODEL_CARD_CAP,
    field_loss_suffix("skipped", "license", "datasets", "base_model"),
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


def _parse_frontmatter(
    text: str, kind: CardKind = MODEL_CARD, *, shown: str
) -> dict[str, Any] | None:
    """Return the leading ``---\\n...\\n---`` YAML block as a dict, or
    ``None`` when absent, malformed (one ``WARNING:``, ``card-malformed``,
    naming the card *shown*), or not a mapping at the top level (quietly:
    it states none of the keys read)."""
    block = _frontmatter_block(text)
    if block is None:
        return None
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
            file=shown,
            card=kind.label,
            failure=exc,
        )
        return None
    return data if isinstance(data, dict) else None


def _read_card(card_path: Path, kind: CardKind, shown: str) -> str | None:
    """*card_path*'s text, its first :data:`MODEL_CARD_MAX_BYTES` (one byte
    past them read, never the rest), a UTF-8 BOM dropped; ``None``, with a
    ``WARNING:`` naming it *shown*, when it cannot be read
    (``file-unreadable``: what the system reported, never the path it
    names) or is over the cap with a frontmatter not closed within it. A
    frontmatter closed within the cap is the one the whole card holds, and a
    card not starting with one holds none, so neither warns. A card that
    vanished since it was found is absent: quiet."""
    try:
        with card_path.open("rb") as fh:
            raw = fh.read(MODEL_CARD_MAX_BYTES + 1)
    except OSError as exc:
        if not is_missing_errno(exc):
            warn_file_unreadable(log, exc, file=shown, use=kind.use)
        return None
    text = raw[:MODEL_CARD_MAX_BYTES].decode("utf-8-sig", errors="replace")
    over = len(raw) > MODEL_CARD_MAX_BYTES
    if over and opens_frontmatter(text) and _frontmatter_block(text) is None:
        outcome = "frontmatter not closed within it; skipped" + kind.fields_skipped
        warn_over_cap(log, kind.cap, shown, outcome, once=True)
        return None
    return text


def read_card(
    card_path: Path, kind: CardKind = MODEL_CARD, *, name: str | None = None
) -> tuple[str, dict[str, Any] | None] | None:
    """The text of the *kind* card at *card_path*, within
    :data:`MODEL_CARD_MAX_BYTES`, and its frontmatter as
    :func:`read_card_frontmatter` gives it; ``None`` when the card cannot
    be read (one ``WARNING:``). A warning names the card by *name* when
    given (a downloaded card's local path is no name for it), else by
    *card_path*; it gives the failure without a path in it."""
    shown = str(card_path) if name is None else name
    text = _read_card(card_path, kind, shown)
    if text is None:
        return None
    return text, _parse_frontmatter(text, kind, shown=shown)


def read_card_frontmatter(
    card_path: Path, kind: CardKind = MODEL_CARD
) -> dict[str, Any] | None:
    """The leading YAML frontmatter of the *kind* card at *card_path*, as a
    mapping; ``None`` when it has none (silently) or it cannot be read or
    parsed (one ``WARNING:``). Read within :data:`MODEL_CARD_MAX_BYTES`.
    A caller reads only the keys it uses, and only their plain values: YAML
    aliases can make the rest an expanded tree of exponential size."""
    read = read_card(card_path, kind)
    return None if read is None else read[1]


def _add_card_datasets(
    model: AiModelMetadata, texts: list[str], source: str, card_path: Path
) -> tuple[list[EnrichedField], list[str]]:
    """Add the datasets the local card's ``datasets`` entries *texts* name
    (cited as *source*) to *model*, each as a new ``trainedOn`` reference,
    or filling the unset location of the reference already naming it;
    return the new ones as changed fields, and the names of those whose
    location it filled.

    Named as a Hub model card's are, so a dataset page and its id are one
    dataset on every route, but a bare id is not located: a local card's
    name may be any dataset's
    (:class:`~pitloom.core.hub_dataset_id.CardDatasetSource`)."""
    card = CardDatasetSource(
        stated=source,
        from_page=provenance_segment(
            provenance_source(card_path.name), "Field", CARD_DATASETS_FIELD
        ),
        locate_ids=False,
    )
    existing = {dataset_key(ref.metadata.name): ref.metadata for ref in model.datasets}
    # A conflict is said of the model, by its file as its reader's are.
    said_of = dataset_model(model)
    changed: list[EnrichedField] = []
    filled: list[str] = []
    for meta in hub_card_datasets(texts, card, CARD_DATASETS_CAP, str(card_path)):
        known = existing.get(dataset_key(meta.name))
        if known is not None:
            # Filled in place only: an enrichment fragment would mint the
            # dataset a second id, which a fragment merge cannot unify.
            was = known.download_url
            merge_dataset_into(known, meta, set(), said_of)
            if known.download_url != was:
                filled.append(known.name)
            continue
        changed.append(
            EnrichedField(
                field=f"datasets:{meta.name}",
                before=None,
                after=meta.name,
                role="detected",
                source=source,
            )
        )
        model.datasets.append(
            DatasetReference(relationship_type="trainedOn", metadata=meta)
        )
    return changed, filled


def _base_model_claim(card_name: str, pointer: str) -> Claim:
    """The claim that the card *card_name* beside the model states a base
    model at *pointer* of its front matter: the originator's, ``declared``,
    read."""
    return Claim(
        field=BASE_MODEL_FIELD,
        source=SourceRef(label=card_name, kind=KIND_CARD, location=pointer),
        asserter=ORIGINATOR,
        basis=DECLARED,
    )


def _base_model_texts(value: object) -> str | list[str | None] | None:
    """A card's ``base_model`` *value* with only its text kept: a string, a
    list with each item that is no string as ``None`` (so each keeps its
    index), else ``None``."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return [item if isinstance(item, str) else None for item in value]
    return None


def _add_card_base_models(
    model: AiModelMetadata, stated: list[StatedBase] | None, card_path: Path
) -> list[EnrichedField]:
    """Add to *model* each base model the card at *card_path* states
    (*stated*) that the model does not name yet, after its own, with its
    claim after theirs; one enrichment field each. Nothing when the card
    states none, or the model states there is none (``[]``). At most
    :data:`~pitloom.core.base_models.MAX_BASE_MODELS` from the card, with
    one ``WARNING:`` naming the card when it states more."""
    if stated is None or model.base_models == []:
        return []
    held = model.base_models or []
    kept, cut = distinct_bases(
        stated, CARD_BASE_MODELS_CAP, str(card_path), held=held, say_on=log
    )
    if not kept and model.base_models is not None:
        return []
    claims = [_base_model_claim(card_path.name, base.location) for base in kept]
    entry = model.provenance.get(BASE_MODEL_FIELD)
    before = entry_claims(entry) if isinstance(entry, ClaimText) else None
    if claims:
        model.provenance[BASE_MODEL_FIELD] = base_models_entry(
            [*(before or ()), *claims], cut=cut
        )
    model.base_models = [*held, *(base.text for base in kept)]
    return [
        EnrichedField(
            field=f"{BASE_MODELS_ENRICHED}:{base.text}",
            before=None,
            after=base.text,
            # The card is the model's own statement of its base.
            role="declared",
            source=claims_entry(claim),
        )
        for base, claim in zip(kept, claims, strict=True)
    ]


# pylint: disable-next=too-few-public-methods
class ReadmeEnricher:
    """Fills license/dataset gaps from a local model card's YAML frontmatter,
    and adds the base models it declares that the model does not name.

    Gap-filling only: never overwrites a value the model's own extractor
    already populated, same "primary wins" discipline as
    :func:`pitloom.core.project.merge_project_metadata`.
    """

    name: ClassVar[str] = "readme"

    def enrich(self, model: AiModelMetadata, *, model_dir: Path) -> EnrichmentResult:
        card_path = _find_model_card_file(model_dir)
        if card_path is None:
            return EnrichmentResult(source_name=self.name)

        frontmatter = read_card_frontmatter(card_path, MODEL_CARD)
        if frontmatter is None:
            return EnrichmentResult(source_name=self.name)
        # Only the three keys read below, and only their strings: YAML aliases
        # make the whole frontmatter an expanded tree of exponential size (or
        # a cycle). A "\ud800" in YAML is a lone surrogate no output can hold.
        license_value = frontmatter.get("license")
        datasets_value = frontmatter.get("datasets")
        read = {
            "base_model": _base_model_texts(frontmatter.get("base_model")),
            "license": license_value if isinstance(license_value, str) else None,
            "datasets": (
                [e for e in datasets_value if isinstance(e, str)]
                if isinstance(datasets_value, list)
                else None
            ),
        }
        read, lone = escape_lone_surrogates_in(read)
        if lone:
            warn_lone_surrogates(log, file=card_path)
        license_value, datasets_value = read["license"], read["datasets"]
        base_value = read["base_model"]

        source = provenance_segment(
            provenance_source(card_path.name), "Method", "yaml_frontmatter"
        )
        changed: list[EnrichedField] = []

        if (
            not model.license
            and isinstance(license_value, str)
            and license_value.strip()
        ):
            changed.append(
                EnrichedField(
                    field="license",
                    before=None,
                    after=license_value.strip(),
                    # The card is the model's own statement of its licence.
                    role="declared",
                    source=source,
                )
            )
            model.license = license_value.strip()
            model.provenance["license"] = source

        changed += _add_card_base_models(
            model, card_base_models({"base_model": base_value}), card_path
        )
        filled: list[str] = []
        if isinstance(datasets_value, list):
            added, filled = _add_card_datasets(model, datasets_value, source, card_path)
            changed.extend(added)

        return EnrichmentResult(
            source_name=self.name, fields=changed, filled_datasets=filled
        )


__all__ = [
    "DATASET_CARD",
    "MODEL_CARD",
    "CardKind",
    "ReadmeEnricher",
    "find_card_file",
    "read_card",
    "read_card_frontmatter",
]
