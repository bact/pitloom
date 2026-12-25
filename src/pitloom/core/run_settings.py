# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings of a run that the run record lists, and their names.

A setting is listed when a ``Reason`` on a claim or a source outcome can
point at it (a limit, a gate) or when it shapes the output
(:mod:`pitloom.core.output_settings`), every one of them, in the
alphabetical order of RFC 8785, also when it cannot act on the route (then
with what was in force). A limit is named for what it limits,
``<what>_<dimension>`` in snake_case (a property name); a size is written
exactly, in bytes, with its unit (``4294967296 B``); a limit no flag
changes is ``fixed`` (the many limits of the model readers are two such
settings, by what a limit stops: one field, or the whole model; those on
the licence files are one); a value
is kebab-case. The reason a limit leaves is ``over-`` and the setting's
name with ``_`` as ``-`` (:func:`setting_reason`).

See also: :mod:`pitloom.assemble.spdx3._run_record` (the statement and its
Annotation), :mod:`pitloom.core.run_route` (a run's settings from its
configuration) and :mod:`pitloom.core.clone_mark` (the gate on a remote
clone's model readers).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Literal

from pitloom.core._setting_text import (
    SECONDS_PATTERN,
    SIZE_PATTERN,
    seconds_text,
    size_text,
)
from pitloom.core.clone_mark import in_remote_clone, remote_clone_trusted
from pitloom.core.internal_error import InternalError
from pitloom.core.model_extract_limit import (
    DEFAULT_MAX_DATASET_HASH_BYTES,
    DEFAULT_MAX_MODEL_EXTRACT_BYTES,
)
from pitloom.core.output_settings import OUTPUT_SETTING_NAMES, OutputSettings

__all__ = [
    "APPLIES_TO_WORDS",
    "LIMIT_SETTINGS",
    "MODEL_READERS_ALL",
    "MODEL_READERS_SAFE_ONLY",
    "READER_LIMIT_SETTINGS",
    "RUN_RECORD_ID_PATTERN",
    "RUN_RECORD_TEXT_MAX",
    "RUN_SETTING_NAMES",
    "SETTING_DATASET_HASH_SIZE",
    "SETTING_FIXED",
    "SETTING_HUB_FETCH_LIMIT",
    "SETTING_HUB_TIMEOUT",
    "SETTING_LICENSE_FILE_LIMIT",
    "SETTING_MODEL_EXTRACT_SIZE",
    "SETTING_MODEL_READER",
    "SETTING_READER_FIELD_LIMIT",
    "SETTING_READER_MODEL_LIMIT",
    "SETTING_SIZE_NUMBER_LIMIT",
    "SECONDS_PATTERN",
    "SIZE_PATTERN",
    "SOCKET_TIMEOUT_SECONDS",
    "ModelReaders",
    "RunSettings",
    "model_readers_in_force",
    "run_record_id",
    "run_record_text",
    "seconds_text",
    "setting_reason",
]

#: The longest text a run record holds as an id, a namespace or an
#: address asked for, in characters: its writers keep to it and a merge
#: refuses a record over it.
RUN_RECORD_TEXT_MAX: Final = 2048


def run_record_text(value: object) -> bool:
    """Whether *value* is a text the run record may hold as what was asked
    for (an id: :func:`run_record_id`): not empty, at most
    :data:`RUN_RECORD_TEXT_MAX` characters, every one printable (no control
    or format character: a line break, a soft hyphen, a zero-width space, a
    bidi mark). Its writers keep to it; a merge refuses a record that does
    not."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= RUN_RECORD_TEXT_MAX
        and value.isprintable()
    )


#: An id of a run record's ``scope``, matched whole: any character but a
#: control, a white space other than U+0020, one of
#: :data:`pitloom.core.untrusted_text.DISPLAY_CONTROLS` (invisible or bidi),
#: a surrogate, a private-use character and those RFC 3987 leaves out of an
#: IRI. A fixed list, so that every Python version and the JSON schema agree;
#: it takes the ids Pitloom writes, a name's non-ASCII letters included, but
#: for two kinds: one with a non-ASCII space that
#: :func:`pitloom.core.iri.iri_segment` keeps (U+00A0, U+1680, U+2000 to
#: U+200A, U+202F, U+205F, U+3000), and one over :data:`RUN_RECORD_TEXT_MAX`
#: characters (a very long name). A merge does not adopt such a record.
RUN_RECORD_ID_PATTERN: Final = (
    r"[^\u0000-\u001f\u007f-\u00a0\u00ad\u034f\u061c\u1680\u180e"
    r"\u2000-\u200f\u2028-\u202f\u205f-\u2064\u2066-\u206f\u3000"
    r"\ud800-\uf8ff\ufdd0-\ufdef\ufeff\ufff0-\uffff"
    # Above U+FFFF the characters themselves: Python and ECMA-262 share no
    # escape for them.
    "\U000e0000-\U000e0fff\U000f0000-\U0010ffff]+"
)
_RUN_RECORD_ID: Final = re.compile(RUN_RECORD_ID_PATTERN)


def run_record_id(value: object) -> bool:
    """Whether *value* is a text a run record may hold as an id or a
    namespace: at most :data:`RUN_RECORD_TEXT_MAX` characters of
    :data:`RUN_RECORD_ID_PATTERN`."""
    return (
        isinstance(value, str)
        and len(value) <= RUN_RECORD_TEXT_MAX
        and _RUN_RECORD_ID.fullmatch(value) is not None
    )


#: The dataset hash cap (``max-dataset-hash-bytes``).
SETTING_DATASET_HASH_SIZE: Final = "dataset_hash_size"
#: The fixed caps of what is fetched from the Hugging Face Hub: a file
#: over the cap of its kind, the dataset repositories looked up for one
#: model.
SETTING_HUB_FETCH_LIMIT: Final = "hub_fetch_limit"
#: The time one socket operation of each request Pitloom makes to the
#: Hugging Face Hub may take; not the overall deadlines of a request, nor
#: the library's own request.
SETTING_HUB_TIMEOUT: Final = "hub_timeout"
#: Seconds one socket operation of a request may take on the Hub, the
#: PyPI address and the authors file routes (their requests read it when
#: made; the run record of a Hub run writes it as
#: :data:`SETTING_HUB_TIMEOUT`). Not ``Final``: a test shortens it.
#: Other limits are their own: the overall deadlines of
#: a request, the dependency lookups' and the Git redirect check's, and the
#: Croissant fetch's 30 seconds (``fetch_json``), a whole read of one file.
SOCKET_TIMEOUT_SECONDS: float = 30.0
#: The fixed limits on the licence files of one package: the size read of
#: each, and how many are read.
SETTING_LICENSE_FILE_LIMIT: Final = "license_file_limit"
#: The model extract cap (``max-model-extract-bytes``).
SETTING_MODEL_EXTRACT_SIZE: Final = "model_extract_size"
#: Which model readers may run (``--trust-model-files``).
SETTING_MODEL_READER: Final = "model_reader"
#: The fixed limits of a reader on one field or part of a file: a model
#: file, which is kept (a source outcome ``partial``), or an installed
#: package's metadata headers (``failed``, :mod:`pitloom.extract.env_left_out`).
SETTING_READER_FIELD_LIMIT: Final = "reader_field_limit"
#: The fixed limits of a model reader on a whole model file; its metadata
#: is not read (a source outcome ``refused``).
SETTING_READER_MODEL_LIMIT: Final = "reader_model_limit"
#: The largest size or count the SBOM writes, 2**53-1 (canonical JSON).
SETTING_SIZE_NUMBER_LIMIT: Final = "size_number_limit"
#: The settings that stop a read, or a number from being written: the only
#: ones a ``Reason`` is named after (:func:`setting_reason`).
LIMIT_SETTINGS: Final[frozenset[str]] = frozenset(
    {
        SETTING_DATASET_HASH_SIZE,
        SETTING_HUB_FETCH_LIMIT,
        SETTING_HUB_TIMEOUT,
        SETTING_LICENSE_FILE_LIMIT,
        SETTING_MODEL_EXTRACT_SIZE,
        SETTING_READER_FIELD_LIMIT,
        SETTING_READER_MODEL_LIMIT,
        SETTING_SIZE_NUMBER_LIMIT,
    }
)
#: Every setting of the run record, in its written (RFC 8785) order.
RUN_SETTING_NAMES: Final[tuple[str, ...]] = tuple(
    sorted({*LIMIT_SETTINGS, SETTING_MODEL_READER, *OUTPUT_SETTING_NAMES})
)
#: The two settings of the model readers' fixed limits: each stands for
#: several limits, so a source outcome for one names the limit reached in
#: its ``Note``.
READER_LIMIT_SETTINGS: Final[frozenset[str]] = frozenset(
    {SETTING_READER_FIELD_LIMIT, SETTING_READER_MODEL_LIMIT}
)

ModelReaders = Literal["all", "safe-only"]
#: Every model reader ran: no gate on the route, or the user trusted the
#: files.
MODEL_READERS_ALL: Final = "all"
#: Only the readers no hostile file can crash or hang ran.
MODEL_READERS_SAFE_ONLY: Final = "safe-only"
#: The value of a limit no setting changes.
SETTING_FIXED: Final = "fixed"

#: The words of ``applies_to``, the element types a default holds for: a
#: closed list of Pitloom's own, kebab-case, never a type name of one
#: format. ``dataset``, ``file`` and ``model`` are the words the ID
#: registry's lines name an element kind by
#: (:data:`pitloom.messages._field_tables.ELEMENT_KINDS`).
APPLIES_TO_WORDS: Final[tuple[str, ...]] = ("dataset", "file", "model", "package")


def setting_reason(name: str) -> str:
    """The ``Reason`` a read stopped by the setting *name* leaves:
    ``over-`` and *name* with ``_`` as ``-``.

    Raises:
        pitloom.core.internal_error.InternalError: *name* is no limit
            of the run record (:data:`LIMIT_SETTINGS`).
    """
    if name not in LIMIT_SETTINGS:
        raise InternalError(f"no limit of the run record is named {name!r}")
    return "over-" + name.replace("_", "-")


def model_readers_in_force(trust: bool | None = None) -> ModelReaders:
    """The model readers that may run: with *trust* given (a wheel's
    route), ``all`` when it is true; else ``safe-only`` within the reading
    of a remote clone not trusted (:func:`pitloom.core.clone_mark.in_remote_clone`),
    ``all`` anywhere else, where no reader is gated."""
    if trust is not None:
        return MODEL_READERS_ALL if trust else MODEL_READERS_SAFE_ONLY
    if in_remote_clone() and not remote_clone_trusted():
        return MODEL_READERS_SAFE_ONLY
    return MODEL_READERS_ALL


@dataclass(frozen=True)
class RunSettings:
    """What was in force during a run, for its run record.

    Attributes:
        output: The settings that shaped the SBOM, with no default: ``None``
            only for a merge's own record, whose run writes no claim (each
            fragment's record holds those of its run).
        dataset_hash_size: ``max-dataset-hash-bytes``, in bytes.
        model_extract_size: ``max-model-extract-bytes``, in bytes.
        model_readers: :data:`MODEL_READERS_ALL` or
            :data:`MODEL_READERS_SAFE_ONLY`.
        asks_hub: Whether the run asks the Hugging Face Hub: only such a
            run writes the Hub's settings (owner, 2026-12-09: "A: only Hub
            runs"; the condition of ``hub_access`` too).
    """

    output: OutputSettings | None
    dataset_hash_size: int = DEFAULT_MAX_DATASET_HASH_BYTES
    model_extract_size: int = DEFAULT_MAX_MODEL_EXTRACT_BYTES
    model_readers: ModelReaders = MODEL_READERS_ALL
    asks_hub: bool = False

    def written(self) -> dict[str, str]:
        """Each setting by name, as the run record writes it: a size in
        bytes or a time in seconds with its unit (the time in force when
        the record is written), a word, or :data:`SETTING_FIXED`; those of
        :attr:`output`, when there are any; the Hub's settings only when
        the run asks the Hub (:attr:`asks_hub`), in the same (RFC 8785)
        order."""
        written = {
            SETTING_DATASET_HASH_SIZE: size_text(self.dataset_hash_size),
            SETTING_LICENSE_FILE_LIMIT: SETTING_FIXED,
            SETTING_MODEL_EXTRACT_SIZE: size_text(self.model_extract_size),
            SETTING_MODEL_READER: self.model_readers,
            SETTING_READER_FIELD_LIMIT: SETTING_FIXED,
            SETTING_READER_MODEL_LIMIT: SETTING_FIXED,
            SETTING_SIZE_NUMBER_LIMIT: SETTING_FIXED,
        }
        if self.output is not None:
            written.update(self.output.written())
        if self.asks_hub:
            written[SETTING_HUB_FETCH_LIMIT] = SETTING_FIXED
            written[SETTING_HUB_TIMEOUT] = seconds_text(SOCKET_TIMEOUT_SECONDS)
        return dict(sorted(written.items()))
