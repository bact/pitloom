# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings of a run that the run record lists, and their names.

A setting is listed when a ``Reason`` on a claim or a source outcome can
point at it, every one of them, in the alphabetical order of RFC 8785,
also when it cannot act on the route (then with what was in force). A
setting is named for what it limits, ``<what>_<dimension>`` in snake_case
(a property name); a size is written exactly, in bytes, with its unit
(``4294967296 B``); a limit no flag changes is ``fixed`` (the many limits
of the model readers are two such settings, by what a limit stops: one
field, or the whole model); a value is kebab-case. The reason a limit leaves is
``over-`` and the setting's name with ``_`` as ``-``
(:func:`setting_reason`).

See also: :mod:`pitloom.assemble.spdx3._run_record` (the statement and its
Annotation) and :mod:`pitloom.core.clone_mark` (the gate on a remote
clone's model readers).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from decimal import Decimal
from typing import Final, Literal

from pitloom.core.clone_mark import in_remote_clone, remote_clone_trusted
from pitloom.core.internal_error import InternalError
from pitloom.core.model_extract_limit import (
    DEFAULT_MAX_DATASET_HASH_BYTES,
    DEFAULT_MAX_MODEL_EXTRACT_BYTES,
)

__all__ = [
    "APPLIES_TO_WORDS",
    "MODEL_READERS_ALL",
    "MODEL_READERS_SAFE_ONLY",
    "READER_LIMIT_SETTINGS",
    "RUN_RECORD_TEXT_MAX",
    "RUN_SETTING_NAMES",
    "SETTING_DATASET_HASH_SIZE",
    "SETTING_FIXED",
    "SETTING_HUB_FETCH_LIMIT",
    "SETTING_HUB_TIMEOUT",
    "SETTING_MODEL_EXTRACT_SIZE",
    "SETTING_MODEL_READER",
    "SETTING_READER_FIELD_LIMIT",
    "SETTING_READER_MODEL_LIMIT",
    "SETTING_SIZE_NUMBER_LIMIT",
    "SECONDS_PATTERN",
    "SOCKET_TIMEOUT_SECONDS",
    "ModelReaders",
    "RunSettings",
    "model_readers_in_force",
    "run_record_text",
    "seconds_text",
    "setting_reason",
]

#: The longest text a run record holds as an id, a namespace or an
#: address asked for, in characters: its writers keep to it and a merge
#: refuses a record over it.
RUN_RECORD_TEXT_MAX: Final = 2048


def run_record_text(value: object) -> bool:
    """Whether *value* is a text the run record may hold as an id, a
    namespace or what was asked for: not empty, at most
    :data:`RUN_RECORD_TEXT_MAX` characters, every one printable (no control
    or format character: a line break, a soft hyphen, a zero-width space, a
    bidi mark). Its writers keep to it; a merge refuses a record that does
    not."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= RUN_RECORD_TEXT_MAX
        and value.isprintable()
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
#: The one form of a time in the run record (:func:`seconds_text`): a
#: decimal with no exponent, no sign, no leading zero, no trailing zero
#: after the point, then `` s``.
SECONDS_PATTERN: Final = r"(0|[1-9][0-9]{0,19})(\.[0-9]{0,19}[1-9])? s"


def seconds_text(seconds: float) -> str:
    """*seconds* as the run record writes a time: the shortest decimal that
    is the float (no exponent, nothing rounded), its trailing zeros and a
    bare point dropped, then `` s`` (``30.0`` is ``30 s``, ``1e-05`` is
    ``0.00001 s``).

    Raises:
        pitloom.core.internal_error.InternalError: *seconds* is negative
            or not finite: no time limit is.
    """
    value = Decimal(repr(float(seconds)))
    if not value.is_finite() or value.is_signed():
        raise InternalError(f"no time limit is {seconds!r} seconds")
    return f"{format(value.normalize(), 'f')} s"


#: The model extract cap (``max-model-extract-bytes``).
SETTING_MODEL_EXTRACT_SIZE: Final = "model_extract_size"
#: Which model readers may run (``--trust-model-files``).
SETTING_MODEL_READER: Final = "model_reader"
#: The fixed limits of a model reader on one field or part of a model
#: file; the model is kept (a source outcome ``partial``).
SETTING_READER_FIELD_LIMIT: Final = "reader_field_limit"
#: The fixed limits of a model reader on a whole model file; its metadata
#: is not read (a source outcome ``refused``).
SETTING_READER_MODEL_LIMIT: Final = "reader_model_limit"
#: The largest size or count the SBOM writes, 2**53-1 (canonical JSON).
SETTING_SIZE_NUMBER_LIMIT: Final = "size_number_limit"
#: Every setting of the run record, in its written (RFC 8785) order.
RUN_SETTING_NAMES: Final[tuple[str, ...]] = (
    SETTING_DATASET_HASH_SIZE,
    SETTING_HUB_FETCH_LIMIT,
    SETTING_HUB_TIMEOUT,
    SETTING_MODEL_EXTRACT_SIZE,
    SETTING_MODEL_READER,
    SETTING_READER_FIELD_LIMIT,
    SETTING_READER_MODEL_LIMIT,
    SETTING_SIZE_NUMBER_LIMIT,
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
        pitloom.core.internal_error.InternalError: *name* is not a limit
            of the run record.
    """
    if name not in RUN_SETTING_NAMES or name == SETTING_MODEL_READER:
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
        dataset_hash_size: ``max-dataset-hash-bytes``, in bytes.
        model_extract_size: ``max-model-extract-bytes``, in bytes.
        model_readers: :data:`MODEL_READERS_ALL` or
            :data:`MODEL_READERS_SAFE_ONLY`.
        asks_hub: Whether the run asks the Hugging Face Hub: only such a
            run writes the Hub's settings (owner, 2026-12-09: "A: only Hub
            runs"; the condition of ``hub_access`` too).
    """

    dataset_hash_size: int = DEFAULT_MAX_DATASET_HASH_BYTES
    model_extract_size: int = DEFAULT_MAX_MODEL_EXTRACT_BYTES
    model_readers: ModelReaders = MODEL_READERS_ALL
    asks_hub: bool = False

    def asking_hub(self, asks: bool) -> RunSettings:
        """These settings, with :attr:`asks_hub` *asks*: the one place a
        run says it asked the Hub (the model route's Hub branch)."""
        return dataclasses.replace(self, asks_hub=asks)

    def written(self) -> dict[str, str]:
        """Each setting by name, as the run record writes it: a size in
        bytes or a time in seconds with its unit (the time in force when
        the record is written), a word, or :data:`SETTING_FIXED`; the
        Hub's settings only when the run asks the Hub (:attr:`asks_hub`),
        in the same (RFC 8785) order."""
        written = {
            SETTING_DATASET_HASH_SIZE: f"{self.dataset_hash_size} B",
            SETTING_MODEL_EXTRACT_SIZE: f"{self.model_extract_size} B",
            SETTING_MODEL_READER: self.model_readers,
            SETTING_READER_FIELD_LIMIT: SETTING_FIXED,
            SETTING_READER_MODEL_LIMIT: SETTING_FIXED,
            SETTING_SIZE_NUMBER_LIMIT: SETTING_FIXED,
        }
        if self.asks_hub:
            written[SETTING_HUB_FETCH_LIMIT] = SETTING_FIXED
            written[SETTING_HUB_TIMEOUT] = seconds_text(SOCKET_TIMEOUT_SECONDS)
        return dict(sorted(written.items()))
