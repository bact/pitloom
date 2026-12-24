# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The config files of a Hugging Face model folder (``config.json``,
``generation_config.json``, ``tokenizer_config.json``): whether a
``config.json`` is a model's config (:func:`is_model_config`), the one
evidence that the model files beside it are serialisations of one model;
and what the three files, already parsed, state of the model
(:func:`config_fields`).

Each value :func:`config_fields` gives carries the file and the JSON
Pointer it was read at (:class:`Stated`), from which the reader of the
files beside a local model, and that of a Hugging Face Hub repository, make
their claims: the two routes take the same values. Every value is
type-checked: a key whose value is of the wrong type is left out, with a
``DEBUG`` line (the file parsed, so it is no read failure). A scalar, or a
list of one or more scalars, becomes a hyperparameter; one that is a blank
text is absent, quietly.

See also: :mod:`pitloom.extract._model_evidence` (the bounded read of the
grouping), :mod:`pitloom.extract._model_grouping` (the rule that asks),
:mod:`pitloom.extract._model_sidecars` (the reader of the files beside a
local model), :mod:`pitloom.extract.remote._hub_config_fields` (the Hub's)
and :mod:`pitloom.extract.ai_model.hf_tokenizer` (the tokenizer's own file).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from json import detect_encoding, loads
from typing import Any, Final, NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.messages.files import Cap

__all__ = [
    "CONFIG_FILE",
    "CONFIG_FILES",
    "GENERATION_CONFIG_FILE",
    "GENERATION_KEYS",
    "GENERATION_PREFIX",
    "HYPERPARAMETER_KEYS",
    "MODEL_CONFIG_CAP",
    "MODEL_CONFIG_CONTAINERS_CAP",
    "MODEL_CONFIG_MAX_BYTES",
    "MODEL_CONFIG_MAX_CONTAINERS",
    "TOKENIZER_CONFIG_FILE",
    "TOKENIZER_MAX_LENGTH_UNLIMITED",
    "ConfigFields",
    "Stated",
    "config_fields",
    "is_model_config",
    "is_utf8_json",
    "merge_fields",
    "over_containers",
]

_log = logging.getLogger(__name__)

#: The file a Hugging Face model folder states its model in.
CONFIG_FILE: Final = "config.json"
#: The file that states the model's default generation settings.
GENERATION_CONFIG_FILE: Final = "generation_config.json"
#: The file that states the tokenizer's class and settings.
TOKENIZER_CONFIG_FILE: Final = "tokenizer_config.json"
#: The config files :func:`config_fields` maps, in the order it takes them.
CONFIG_FILES: Final = (CONFIG_FILE, GENERATION_CONFIG_FILE, TOKENIZER_CONFIG_FILE)

#: Most bytes of a config file read, to tell whether a ``config.json`` is a
#: model's and for the facts it states. The largest ``config.json`` met on
#: the Hugging Face Hub are about 1.7 MB: an ImageNet-22k classifier's
#: (``facebook/convnext-large-224-22k``,
#: ``microsoft/beit-base-patch16-224-pt22k-ft22k``), whose ``id2label`` and
#: ``label2id`` hold 21,841 labels each; most hold under 100 kB. 4 MiB is
#: over twice the largest, so no real one reaches it.
MODEL_CONFIG_MAX_BYTES: Final = 4 * 1024 * 1024

#: Most arrays and objects a config file may open (its ``[`` and ``{``
#: bytes outside its strings, counted before any parse:
#: :func:`over_containers`). A ``config.json`` opens tens; a
#: ``tokenizer_config.json`` one per added token (thousands at most). It
#: bounds what the parse builds: a file of the size above made of empty
#: arrays would otherwise take some 30 times its size in memory.
MODEL_CONFIG_MAX_CONTAINERS: Final = 100_000

#: The two limits as an ``over-cap`` line names them for a file beside a
#: local model.
MODEL_CONFIG_CAP: Final = Cap(MODEL_CONFIG_MAX_BYTES, "byte", "model-config")
MODEL_CONFIG_CONTAINERS_CAP: Final = Cap(
    MODEL_CONFIG_MAX_CONTAINERS, "item", "model-config-array-or-object"
)

#: The ``config.json`` keys kept as hyperparameters, under their own names.
HYPERPARAMETER_KEYS: Final = (
    "vocab_size",
    "hidden_size",
    "num_hidden_layers",
    "num_attention_heads",
    "num_key_value_heads",
    "head_dim",
    "intermediate_size",
    "max_position_embeddings",
    "torch_dtype",
    "rope_theta",
    "sliding_window",
    "seq_length",
)
#: The ``generation_config.json`` keys kept as hyperparameters, each under
#: :data:`GENERATION_PREFIX`.
GENERATION_KEYS: Final = (
    "temperature",
    "top_p",
    "top_k",
    "repetition_penalty",
    "max_new_tokens",
)
GENERATION_PREFIX: Final = "generation."
#: From this number up, a ``model_max_length`` is the ``transformers``
#: library's stand-in for "no limit" (it writes ``int(1e30)``), not a length.
TOKENIZER_MAX_LENGTH_UNLIMITED: Final = 10**20


#: The encodings whose bytes are walked as text: in every other one a JSON
#: parser accepts (UTF-16, UTF-32) the byte ``"`` occurs inside characters.
_BYTE_ENCODINGS: Final = frozenset({"utf-8", "utf-8-sig"})
#: How far back a closing quote's backslashes are first looked for.
_BACKSLASH_WINDOW: Final = 64


def is_utf8_json(raw: bytes) -> bool:
    """Whether a JSON parser reads *raw* as UTF-8 (with or without a byte
    order mark), told as the parser tells it, from the first bytes."""
    return detect_encoding(raw) in _BYTE_ENCODINGS


def _backslashes_before(raw: bytes, low: int, at: int) -> int:
    """How many backslashes end right before *at* in *raw*, none looked for
    before *low*: the string is never copied, only a window of
    :data:`_BACKSLASH_WINDOW` bytes before *at*, doubled while it holds
    nothing but backslashes (so at most twice the run, and the window)."""
    window = _BACKSLASH_WINDOW
    while True:
        start = max(low, at - window)
        text = raw[start:at]
        run = len(text) - len(text.rstrip(b"\\"))
        if run < len(text) or start == low:
            return run
        window *= 2


def _string_end(raw: bytes, at: int) -> int:
    """Where the JSON string whose text starts at *at* in *raw* (UTF-8)
    ends: the index after its closing quote (one an odd number of
    backslashes does not escape), or ``-1`` for a string never closed."""
    while True:
        close = raw.find(b'"', at)
        if close < 0:
            return -1
        if _backslashes_before(raw, at, close) % 2 == 0:
            return close + 1
        at = close + 1


def _opened_outside_strings(raw: bytes, limit: int) -> int:
    """How many ``[`` and ``{`` bytes of *raw* (UTF-8) are outside its
    strings, counted until the count is over *limit*."""
    count = at = 0
    while count <= limit:
        quote = raw.find(b'"', at)
        end = len(raw) if quote < 0 else quote
        count += raw.count(b"[", at, end) + raw.count(b"{", at, end)
        if quote < 0:
            break
        at = _string_end(raw, quote + 1)
        if at < 0:
            break
    return count


def over_containers(raw: bytes, limit: int) -> bool:
    """Whether *raw* opens more than *limit* arrays and objects, told
    before any parse: its ``[`` and ``{`` bytes, those inside a string left
    out (a chat template, a vocabulary's ``[PAD]``). The strings are walked
    only when the plain count of the bytes is over *limit*, and only in
    UTF-8 (:func:`is_utf8_json`), where they are told as a JSON parser
    tells them, so up to the first byte a parser would refuse the count is
    the parser's. In UTF-16 or UTF-32, which a parser also accepts, the
    plain count stands: every ``[`` and ``{`` character holds that byte, so
    it is never under the true count."""
    if raw.count(b"[") + raw.count(b"{") <= limit:
        return False
    if not is_utf8_json(raw):
        return True
    return _opened_outside_strings(raw, limit) > limit


def _stated(value: object) -> bool:
    """Whether *value* is a string with a visible character: an empty one is
    a placeholder, not a claim."""
    return isinstance(value, str) and bool(value.strip())


def is_model_config(raw: bytes | None) -> bool:
    """Whether *raw*, the bytes of a ``config.json`` read at most
    :data:`MODEL_CONFIG_MAX_BYTES` plus one, is a Hugging Face model's
    config: a JSON object (a UTF-8 BOM allowed) holding a ``model_type``
    that is a string, or an ``architectures`` that is a list holding one,
    not empty (:func:`_stated`). Quiet: a file that is absent (``None``),
    over the limit, of more arrays and objects than
    :data:`MODEL_CONFIG_MAX_CONTAINERS` or that does not parse is no such
    config."""
    if raw is None or len(raw) > MODEL_CONFIG_MAX_BYTES:
        return False
    if over_containers(raw, MODEL_CONFIG_MAX_CONTAINERS):
        return False
    try:
        data = loads(raw)
    except (ValueError, RecursionError) as exc:  # UnicodeDecodeError: ValueError
        reraise_internal(exc)
        return False
    if not isinstance(data, dict):
        return False
    listed = data.get("architectures")
    return _stated(data.get("model_type")) or (
        isinstance(listed, list) and any(_stated(name) for name in listed)
    )


class Stated(NamedTuple):
    """A value as a config file states it."""

    value: Any
    #: The config file's name (:data:`CONFIG_FILE`, ...).
    file: str
    #: Where in that file, a JSON Pointer (``/model_type``).
    pointer: str


class ConfigFields(NamedTuple):
    """What the config files state, mapped to model fields; a field the
    files do not state is ``None`` or left out of its map."""

    type_of_model: Stated | None
    architecture: Stated | None
    #: Hyperparameter name -> value: the ``config.json`` keys in
    #: :data:`HYPERPARAMETER_KEYS` order, then the ``generation.*`` ones.
    hyperparameters: dict[str, Stated]
    tokenizer_class: Stated | None
    #: The most tokens the tokenizer is stated to take, a whole number.
    tokenizer_max_length: Stated | None

    @property
    def loader_model_type(self) -> Stated | None:
        """``model_type``, the key a library such as ``transformers`` picks
        the model's loading code by: the one statement :attr:`type_of_model`
        holds too, so the two the files give never disagree. A model file
        that states a type of its own keeps it, and this stays the
        folder's: the two can then differ in one SBOM, each with its
        claim."""
        return self.type_of_model


def _ignored(file: str, key: str, kind: str) -> None:
    """The ``DEBUG`` line for a key left out because it is not *kind*."""
    _log.debug("%s %s is not %s; ignored", file, key, kind)


def _text(data: Mapping[str, Any], file: str, key: str) -> Stated | None:
    """*data*'s *key* when it is a string with a visible character."""
    value = data.get(key)
    if value is None:
        return None
    if _stated(value):
        return Stated(value, file, f"/{key}")
    _ignored(file, key, "a non-blank string")
    return None


def _max_length(tokenizer: Mapping[str, Any]) -> Stated | None:
    """The ``model_max_length`` of ``tokenizer_config.json``, when it is a
    number under :data:`TOKENIZER_MAX_LENGTH_UNLIMITED` (the stand-in for
    "no limit" states none, quietly): whole, a fraction cut off. A
    boolean, ``NaN`` and the infinities are no length."""
    key = "model_max_length"
    value = tokenizer.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _ignored(TOKENIZER_CONFIG_FILE, key, "a number")
        return None
    # Compared, never converted first: an integer may be over any float.
    if not float("-inf") < value < TOKENIZER_MAX_LENGTH_UNLIMITED:
        return None
    return Stated(int(value), TOKENIZER_CONFIG_FILE, f"/{key}")


def _first_architecture(config: Mapping[str, Any]) -> Stated | None:
    """The first of ``config.json``'s ``architectures``, when it is a
    string with a visible character (a number or a list there is none); an
    empty list states none."""
    value = config.get("architectures")
    if value is None or value == []:
        return None
    if isinstance(value, list) and _stated(value[0]):
        return Stated(value[0], CONFIG_FILE, "/architectures/0")
    _ignored(CONFIG_FILE, "architectures", "a list of non-blank strings")
    return None


def _scalar(value: object) -> bool:
    """Whether *value* is a string with a visible character, a number or a
    boolean."""
    return _stated(value) or isinstance(value, (int, float))  # a bool is an int


def _hyperparameters(
    data: Mapping[str, Any], file: str, keys: tuple[str, ...], prefix: str = ""
) -> dict[str, Stated]:
    """Each of *keys* that *data* states as a scalar (:func:`_scalar`) or a
    list holding scalars only, one at least, kept in its order; named
    *prefix* and the key. ``null`` and a blank string (empty, or white
    space only) state none, quietly; nor does any other value."""
    found: dict[str, Stated] = {}
    for key in keys:
        value = data.get(key)
        if value is None or (isinstance(value, str) and not _stated(value)):
            continue
        listed = value if isinstance(value, list) else [value]
        if listed and all(map(_scalar, listed)):
            found[f"{prefix}{key}"] = Stated(value, file, f"/{key}")
        else:
            _ignored(file, key, "a scalar or a list of scalars")
    return found


def _mapping(data: object, file: str) -> Mapping[str, Any]:
    """*data* when it is a JSON object, else an empty one (``None``: the
    file is absent or was not read, quietly)."""
    if data is None:
        return {}
    if isinstance(data, Mapping):
        return data
    _ignored(file, "(top level)", "an object")
    return {}


def merge_fields(parts: Iterable[ConfigFields | None]) -> ConfigFields:
    """The fields of *parts* as one, each part what :func:`config_fields`
    made of one file alone (``None``: nothing of that file): a field is
    the first stated, and no two files state one hyperparameter."""
    kept = [part for part in parts if part is not None]
    hyperparameters: dict[str, Stated] = {}
    for part in kept:
        hyperparameters.update(part.hyperparameters)
    return ConfigFields(
        type_of_model=next((p.type_of_model for p in kept if p.type_of_model), None),
        architecture=next((p.architecture for p in kept if p.architecture), None),
        hyperparameters=hyperparameters,
        tokenizer_class=next(
            (p.tokenizer_class for p in kept if p.tokenizer_class), None
        ),
        tokenizer_max_length=next(
            (p.tokenizer_max_length for p in kept if p.tokenizer_max_length), None
        ),
    )


def config_fields(
    config: object, generation_config: object, tokenizer_config: object
) -> ConfigFields:
    """Map the parsed ``config.json``, ``generation_config.json`` and
    ``tokenizer_config.json`` (each ``None`` when absent) onto model fields:

    - ``model_type`` -> ``type_of_model`` and ``loader_model_type``; the first
      ``architectures`` entry -> ``architecture``;
    - the ``config.json`` keys of :data:`HYPERPARAMETER_KEYS` and the
      ``generation_config.json`` keys of :data:`GENERATION_KEYS` (prefixed
      ``generation.``) -> ``hyperparameters``;
    - ``tokenizer_class`` and ``model_max_length`` of
      ``tokenizer_config.json`` -> the tokenizer's class and maximum length.

    A value of the wrong type is left out (``DEBUG``); so is a file whose
    top level is no object.
    """
    model = _mapping(config, CONFIG_FILE)
    generation = _mapping(generation_config, GENERATION_CONFIG_FILE)
    tokenizer = _mapping(tokenizer_config, TOKENIZER_CONFIG_FILE)
    hyperparameters = _hyperparameters(model, CONFIG_FILE, HYPERPARAMETER_KEYS)
    hyperparameters.update(
        _hyperparameters(
            generation, GENERATION_CONFIG_FILE, GENERATION_KEYS, GENERATION_PREFIX
        )
    )
    return ConfigFields(
        type_of_model=_text(model, CONFIG_FILE, "model_type"),
        architecture=_first_architecture(model),
        hyperparameters=hyperparameters,
        tokenizer_class=_text(tokenizer, TOKENIZER_CONFIG_FILE, "tokenizer_class"),
        tokenizer_max_length=_max_length(tokenizer),
    )
