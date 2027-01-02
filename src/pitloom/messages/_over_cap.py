# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``over-cap`` family (an input over one of Pitloom's caps) and
:class:`Cap`, the limit its lines name.

A cap that a setting of the run record sets (:attr:`Cap.setting`) is said
by the variant named for that setting, ``over-cap/<setting>`` with ``_`` as
``-`` (:data:`SETTING_VARIANTS`), so a variant on stderr means the reason
of the same name in the SBOM (``over-<setting>``,
:data:`pitloom.core.claim.CATALOGUE_TO_REASON`); every other cap keeps the
bare ``over-cap``. A drift test holds each variant to a setting's name
(``tests/messages/test_over_cap_variants.py``).

See also: :mod:`pitloom.messages._over_cap_warning` (the one helper every
cap warns through).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.messages._fields import FIELDS
from pitloom.messages._templates import render
from pitloom.messages._types import ASK_FIRST, Line, Message, warning_twins

#: What an input over a cap is, in every line and in an error's text.
REASON: Final = "larger than the %(limit)s-%(unit)s %(purpose)s cap"


@dataclass(frozen=True)
class Cap:
    """A limit Pitloom puts on an input, as the ``over-cap`` lines name it:
    ``<subject>=<where>: larger than the <limit>-<unit> <purpose> cap``, or
    ``FORMAT=<model_format> FILE=<where>: ...`` for a model.

    Raises:
        pitloom.core.internal_error.InternalError: A field does not have the
            shape its value has in a line, or a model's cap names no file.
    """

    #: The most the input may hold, in *unit*.
    limit: int
    #: What *limit* counts, singular (``"byte"``, ``"entry"``).
    unit: str
    #: What the cap is for (``"license-detection"``); the setting's name when
    #: a setting sets the limit (``"max-model-extract-bytes"``).
    purpose: str
    #: The key naming the input: ``"FILE"``, ``"DIR"``, ``"FIELD"``,
    #: ``"DATASET"``, ``"MARKER"``, ``"REQUIREMENT"``, ``"RUN"``,
    #: ``"WHEEL"`` or ``"SDIST"`` (:data:`~pitloom.messages._field_tables.CAP_KEYS`).
    subject: str = "FILE"
    #: The format of the model whose file is the input (``"gguf"``), named
    #: first (:func:`pitloom.core.source_metadata.model_cap`); ``None`` otherwise.
    model_format: str | None = None
    #: The name of the run record's setting that sets the limit
    #: (``"model_extract_size"``), a key of :data:`SETTING_VARIANTS`;
    #: ``None`` for a cap no setting of the run record sets.
    setting: str | None = None

    def __post_init__(self) -> None:
        """Check each field against the shape of its value in a line."""
        try:
            render(REASON, self.reason_values())
            render("%(key)s", {"key": self.subject})
            if self.model_format is not None:
                render("%(format)s", {"format": self.model_format})
        except ValueError as exc:
            raise InternalError(f"not a cap: {exc}") from None
        if self.model_format is not None and self.subject != "FILE":
            raise InternalError(f"a model's cap names its FILE, not {self.subject}")
        named = self.setting in _VARIANT_PURPOSES or self.setting in READER_SETTINGS
        if self.setting is not None and not named:
            raise InternalError(f"no over-cap variant for setting {self.setting!r}")

    @classmethod
    def of_model(cls, limit: int, unit: str, purpose: str, model_format: str) -> Cap:
        """A model's cap, named ``FORMAT=<model_format> FILE=<where>``; a
        *model_format* that has not the shape of a format (a library
        caller's own label) is left out, so the line names the file only."""
        shaped = re.fullmatch(FIELDS["format"].pattern, model_format) is not None
        return cls(limit, unit, purpose, model_format=model_format if shaped else None)

    def reason_values(self) -> dict[str, object]:
        """The values :data:`REASON` names."""
        return {"limit": self.limit, "unit": self.unit, "purpose": self.purpose}

    @property
    def reason(self) -> str:
        """What an input over this cap is, the same in a ``WARNING:`` and
        in an error's text."""
        return render(REASON, self.reason_values())

    @property
    def note(self) -> str:
        """The ``Note`` of a source outcome that names this cap: what it is
        on, then its *unit*, singular, and its value, as ``Safetensors
        header, byte limit 16777216``, ``per field, entry limit 1000`` or
        ``GGUF datasets, dataset limit 1`` (no plural to agree at 1)."""
        return f"{self.purpose.replace('-', ' ')}, {self.unit} limit {self.limit}"


#: The settings of the run record that set a cap, each with the purpose
#: its lines name it by (the flag's name for a flag the user gives).
_VARIANT_PURPOSES: Final[dict[str, str]] = {
    "dataset_hash_size": "max-dataset-hash-bytes",
    "model_extract_size": "max-model-extract-bytes",
    "size_number_limit": "canonical-JSON-integer",
}

#: The two settings of the run record that stand for the fixed limits of
#: the model readers (one field or part, the whole model): each cap keeps
#: its own name and unit in its line, which names the model (for a file
#: beside one, that file).
READER_SETTINGS: Final[tuple[str, ...]] = ("reader_field_limit", "reader_model_limit")

#: A cap's warning, the input named by its key (``FILE=``, ``FIELD=``...).
KEY_LINE: Final = Line(
    level="WARNING", template=f"%(key)s=%(name)s: {REASON}; %(outcome)s"
)
#: A cap's warning naming a model: its format, then its file.
MODEL_LINE: Final = Line(
    level="WARNING",
    template=f"FORMAT=%(format)s FILE=%(file)s: {REASON}; %(outcome)s",
)
#: A dependency's input over a cap (an author field of an installed
#: package), named by its package, then its key.
PACKAGE_KEY_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s %(key)s=%(name)s: {REASON}; %(outcome)s",
    since="0.25.0",
)

#: A licence file whose texts would take more comparing than a cap allows: a
#: file within the size cap that holds many texts, or one of many such files.
COMPARISON_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: comparing its texts with that of %(expression)s goes "
    "over the %(limit)s-%(unit)s %(purpose)s cap; not compared, none concluded",
    since="0.26.1",
)
#: The same of a dependency.
PACKAGE_COMPARISON_LINE: Final = Line(
    level="WARNING",
    template=f"PACKAGE=%(package)s {COMPARISON_LINE.template}",
    since="0.26.1",
)

#: What the metadata-budget lines name the cap by: its size in bytes and
#: its setting.
_BUDGET_CAP: Final = "the %(limit)s-byte %(purpose)s cap"
#: A model's metadata that does not fit the budget even with no key: the
#: artifact-metadata annotation is left out.
_BUDGET_NO_FIT: Final = (
    f"its metadata does not fit {_BUDGET_CAP} even with no key; "
    "artifact-metadata annotation left out"
)
#: A model's metadata that fits the budget only with every key left out.
_BUDGET_NO_KEY: Final = f"all %(number)s metadata key(s) left out to fit {_BUDGET_CAP}"
#: The metadata budget lines, for a model named by its format and file.
BUDGET_NO_FIT_LINE: Final = Line(
    level="WARNING",
    template=f"FORMAT=%(format)s FILE=%(file)s: {_BUDGET_NO_FIT}",
    since="0.25.0",
)
BUDGET_NO_KEY_LINE: Final = Line(
    level="WARNING",
    template=f"FORMAT=%(format)s FILE=%(file)s: {_BUDGET_NO_KEY}",
    since="0.25.0",
)
#: The same, for a model whose format a library caller labelled in its own
#: words (:meth:`Cap.of_model`): named by its file only.
FILE_BUDGET_NO_FIT_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_BUDGET_NO_FIT}", since="0.25.0"
)
FILE_BUDGET_NO_KEY_LINE: Final = Line(
    level="WARNING", template=f"FILE=%(file)s: {_BUDGET_NO_KEY}", since="0.25.0"
)

#: A document over a cap (a JSON document, an sdist's own
#: ``pyproject.toml`` or ``setup.cfg`` named ``<sdist>:<member>``): it is not
#: read.
SOURCE_LINE: Final = Line(
    level="ERROR", template=f"FILE=%(file)s: {REASON} %(use)s; not read"
)
#: The project name in ``setup.cfg``, its references followed, over a cap: no
#: other is made up for it.
NAME_LINE: Final = Line(
    level="ERROR",
    template=f"FILE=%(file)s: [metadata] name is {REASON}; not read, so the "
    "project has no name",
    since="0.26.1",
)
#: A file Pitloom downloads (from PyPI, or a Hugging Face file) over the
#: download cap: it is not downloaded. A Hugging Face file is said as
#: :data:`KEY_LINE` (``FILE=``), its outcome naming what was not read.
DOWNLOAD_LINE: Final = Line(
    level="ERROR", template=f"FILE=%(file)s: {REASON}; not downloaded"
)
#: A wheel or sdist whose member names, a tar's headers, or a wheel's ``RECORD``,
#: are over a cap.
ARCHIVE_LINE: Final = Line(
    level="ERROR",
    template=f"ARCHIVE=%(archive)s: {REASON}; archive refused",
    since="0.26.1",
)
#: A wheel one member of which, an embedded SBOM, is over a cap.
ARCHIVE_ENTRY_LINE: Final = Line(
    level="ERROR",
    template=f"ARCHIVE=%(archive)s ENTRY=%(member)s: {REASON}; archive refused",
    since="0.26.2",
)
#: A wheel or sdist whose reading took too long: unpacking it, not waiting for it.
ARCHIVE_TIME_LINE: Final = Line(
    level="ERROR",
    template="ARCHIVE=%(archive)s: reading took over %(limit)s seconds of processor "
    "time; archive refused",
    since="0.26.2",
)
#: The SBOM the build hook made, over the cap of an embedded one: the build fails.
STAGED_SBOM_LINE: Final = Line(
    level="ERROR",
    template=f"FILE=%(file)s: {REASON}; not embedded",
    since="0.26.2",
)
#: A Git URL's checkout over the ``max-download-bytes`` cap.
CLONE_LINE: Final = Line(
    level="ERROR",
    template=f"the repository is {REASON}; git %(command)s was stopped",
)
#: A ``git`` call's output over its cap.
GIT_OUTPUT_LINE: Final = Line(
    level="ERROR", template="git %(command)s produced more than %(size)s"
)

#: An input over a cap.
OVER_CAP: Final = Message(
    code="over-cap",
    condition="over-cap",
    lines=(
        KEY_LINE,
        MODEL_LINE,
        PACKAGE_KEY_LINE,
        COMPARISON_LINE,
        PACKAGE_COMPARISON_LINE,
        BUDGET_NO_FIT_LINE,
        BUDGET_NO_KEY_LINE,
        FILE_BUDGET_NO_FIT_LINE,
        FILE_BUDGET_NO_KEY_LINE,
        SOURCE_LINE,
        # Twinned: 'loom fragment list' says it as a WARNING and goes on.
        *warning_twins((NAME_LINE,)),
        DOWNLOAD_LINE,
        ARCHIVE_LINE,
        ARCHIVE_ENTRY_LINE,
        ARCHIVE_TIME_LINE,
        STAGED_SBOM_LINE,
        CLONE_LINE,
        GIT_OUTPUT_LINE,
        # Said again when a run re-reads its ID registry file to save.
        Line(level="WARNING", template=SOURCE_LINE.template, since="0.25.0"),
    ),
    summary="An input is larger than a cap Pitloom puts on what it reads or "
    "records, so that a crafted or unusually large input cannot exhaust time, "
    "memory or disk.",
    did="Kept what fits the cap and left the rest out, or did not read the "
    "input; the line says which.",
    effect="thinner",
    actor="user",
    advice="Tell the user which input was over which cap and what the SBOM "
    "lacks for it. Four caps are settings, which they can raise for an input "
    "they trust and then generate again: max-model-extract-bytes (and with it "
    "the per-wheel model-scan and model-marker budgets, four times it) by "
    "--max-model-extract-bytes or its [tool.pitloom] key; "
    "max-download-bytes (a wheel or sdist downloaded from a PyPI URL, a "
    "Git URL's checkout, or each metadata file of a Hugging Face repository) "
    "by --max-download-bytes or its key (each Hugging Face file also has its "
    "own fixed cap, Hub-JSON, model-card, license-detection or dataset-card, "
    "which raising the setting does not lift); "
    "max-dataset-hash-bytes by its key, by --max-dataset-hash-bytes of loom id "
    "generate or by the max_dataset_hash_bytes argument of loom.Run; "
    "max-source-metadata-bytes (the artifact-metadata annotation, the "
    "model's metadata as read) by --max-source-metadata-bytes or its "
    "[tool.pitloom.provenance] key, 0 for no cap. "
    "Every other cap is fixed. Do not raise a cap or generate again for them; "
    f"{ASK_FIRST}",
)

#: The release whose catalogue first holds the variants.
_VARIANTS_SINCE: Final = "0.26.0"


# One value per part of the entry.
# pylint: disable-next=too-many-arguments
def _variant(
    setting: str, line: Line, unit: str, summary: str, did: str, advice: str
) -> Message:
    """The ``over-cap`` variant of the run record's *setting*: the one
    line of the family its cap is said in (*line*), the cap named by the
    name the user gives it (``cap_name``, :data:`_VARIANT_PURPOSES`) and
    its *unit* written out, so no two variants share a line."""
    template = line.template.replace("%(purpose)s", "%(cap_name)s")
    return Message(
        code="over-cap/" + setting.replace("_", "-"),
        condition="over-cap",
        lines=(
            Line(
                level=line.level,
                template=template.replace("%(unit)s", unit),
                since=_VARIANTS_SINCE,
            ),
        ),
        summary=summary,
        did=did,
        effect="thinner",
        actor="user",
        advice=f"{advice} Do not raise a cap or generate again for them; {ASK_FIRST}",
        since=_VARIANTS_SINCE,
    )


#: What the line of a model over a reader's limit on the whole of it says
#: was done: nothing of its metadata is read.
METADATA_NOT_READ: Final = "metadata not read"
#: What the line of a file beside a model over a reader's limit on the whole
#: of it says was done: nothing of the file is read; the model is kept
#: without it.
COMPANION_NOT_READ: Final = "no fact read from it"


def _reader_variant(setting: str, summary: str, did: str, advice: str) -> Message:
    """The ``over-cap`` variant of a model reader's *setting*:
    :data:`MODEL_LINE` with the cap's own name and unit (``reader_cap``,
    so no two entries share a line), and, for the whole model, what was
    done written out. A limit on a whole file has a second line, for a file
    beside a model, named by its path alone."""
    template = MODEL_LINE.template.replace("%(purpose)s", "%(reader_cap)s")
    templates = [template]
    if setting == "reader_model_limit":
        templates = [
            template.replace("%(outcome)s", METADATA_NOT_READ),
            f"FILE=%(file)s: {REASON}; {COMPANION_NOT_READ}".replace(
                "%(purpose)s", "%(reader_cap)s"
            ),
        ]
    return Message(
        code="over-cap/" + setting.replace("_", "-"),
        condition="over-cap",
        lines=tuple(
            Line(level="WARNING", template=t, since=_VARIANTS_SINCE) for t in templates
        ),
        summary=summary,
        did=did,
        effect="thinner",
        actor="user",
        advice=f"{advice} The limit is fixed. Do not look for a flag or generate "
        f"again for it; {ASK_FIRST}",
        since=_VARIANTS_SINCE,
    )


#: Each setting of the run record that sets a cap, with its variant.
SETTING_VARIANTS: Final[dict[str, Message]] = {
    "dataset_hash_size": _variant(
        "dataset_hash_size",
        KEY_LINE,
        "byte",
        "A dataset is larger than the max-dataset-hash-bytes cap (the "
        "setting dataset_hash_size of the run record).",
        "Did not hash it: its hash, and its size when not known, are "
        "recorded as not measured, reason over-dataset-hash-size.",
        "Tell the user which dataset has no hash for it. For a dataset they "
        "trust they can raise the cap (its key, --max-dataset-hash-bytes of "
        "loom id generate, or max_dataset_hash_bytes of loom.Run) and "
        "generate again.",
    ),
    "model_extract_size": _variant(
        "model_extract_size",
        MODEL_LINE,
        "byte",
        "A model file in a wheel is larger than the max-model-extract-bytes "
        "cap (the setting model_extract_size of the run record).",
        "Did not read its metadata; the model is kept with what its name "
        "gives, and the SBOM records the file as a source outcome refused, "
        "reason over-model-extract-size.",
        "Tell the user which model has no metadata for it. For a wheel they "
        "trust they can raise the cap (--max-model-extract-bytes or its "
        "[tool.pitloom] key) and generate again.",
    ),
    "reader_field_limit": _reader_variant(
        "reader_field_limit",
        "One field or part of a model file is over a fixed limit of its reader.",
        "Kept the model; the line says what was left out or cut. The SBOM "
        "records it: Outcome partial, Reason over-reader-field-limit.",
        "Tell the user what the line says is missing.",
    ),
    "reader_model_limit": _reader_variant(
        "reader_model_limit",
        "A model file, or a file beside one, is over a fixed limit of its "
        "reader on the whole of it.",
        "For a model file, kept the model with what its name gives; for a "
        "file beside one (config.json, tokenizer.json), read no fact from "
        "that file; the model is kept without it. The SBOM records the file: "
        "Outcome refused, Reason over-reader-model-limit.",
        "Tell the user which model has no metadata, or which file beside a "
        "model gave no fact.",
    ),
    "size_number_limit": _variant(
        "size_number_limit",
        KEY_LINE,
        "item",
        "A size or count is larger than the largest integer canonical JSON "
        "writes, 2**53-1 (the fixed setting size_number_limit of the run "
        "record).",
        "Did not write it; the size of a dataset, measured by loom or stated by "
        "a library caller, is recorded as not measured, reason "
        "over-size-number-limit.",
        "Tell the user which value was too large to write; the limit is fixed.",
    ),
}

OVER_CAP_DATASET_HASH_SIZE: Final = SETTING_VARIANTS["dataset_hash_size"]
OVER_CAP_MODEL_EXTRACT_SIZE: Final = SETTING_VARIANTS["model_extract_size"]
OVER_CAP_READER_FIELD_LIMIT: Final = SETTING_VARIANTS["reader_field_limit"]
OVER_CAP_READER_MODEL_LIMIT: Final = SETTING_VARIANTS["reader_model_limit"]
OVER_CAP_SIZE_NUMBER_LIMIT: Final = SETTING_VARIANTS["size_number_limit"]

ENTRIES: Final = (
    OVER_CAP,
    OVER_CAP_DATASET_HASH_SIZE,
    OVER_CAP_MODEL_EXTRACT_SIZE,
    OVER_CAP_READER_FIELD_LIMIT,
    OVER_CAP_READER_MODEL_LIMIT,
    OVER_CAP_SIZE_NUMBER_LIMIT,
)
