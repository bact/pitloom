# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one set of checks a dataset source's field values go through before
they reach :class:`~pitloom.core.dataset_metadata.DatasetMetadata`, for
every dataset reader (Croissant: every field it returns, its data types
included; a local or Hub dataset card: licence, ``pretty_name``,
``version`` and tags), so a wrong type is refused the same way everywhere.

Each helper returns ``None`` (or ``[]``) silently when the field is absent
or blank (nothing was stated), and also when the value has a shape the
field cannot hold, then with one ``WARNING:`` (the source stated something
not recordable). A list is never walked past its own items: a YAML alias
can make a tree of exponential size, or a cycle.

See also: :mod:`pitloom.extract.dataset.licence` (the licence rules, on
top of :func:`stated_text`).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from urllib.parse import urlsplit

from pitloom.core.canonical_json import MAX_SAFE_INTEGER
from pitloom.core.dataset_metadata import is_placeholder
from pitloom.core.internal_error import reraise_internal
from pitloom.core.run_settings import SETTING_SIZE_NUMBER_LIMIT
from pitloom.messages.datasets import (
    NOT_A_COUNT,
    NOT_A_URL,
    NOT_TEXT,
    UNQUOTED_VERSION,
    warn_dataset_field,
)
from pitloom.messages.files import (
    Cap,
    warn_over_cap,
)

log = logging.getLogger(__name__)

__all__ = [
    "MAX_VERSION_DIGITS",
    "is_placeholder",
    "is_over_count_cap",
    "is_stated_count",
    "stated_count",
    "stated_items",
    "stated_name",
    "stated_name_at",
    "stated_text",
    "stated_texts",
    "stated_texts_split",
    "stated_url",
    "stated_version",
    "text_of",
    "url_of",
    "warn_not_text",
]

#: A URL a download can name: a scheme, then a host (``https://``, ``s3://``,
#: ``hf://``), and no whitespace or control character.
_URL_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*")
#: A port and a path, read as the path of a URI.
_PORT = re.compile(r"[0-9]+/")

#: A size or count over the largest integer canonical JSON (RFC 8785) can
#: write: the SBOM could not be serialised with it.
_COUNT_CAP = Cap(
    MAX_SAFE_INTEGER,
    "item",
    "canonical-JSON-integer",
    "FIELD",
    setting=SETTING_SIZE_NUMBER_LIMIT,
)

#: The most digits a version written as a number (Croissant JSON) may have:
#: far more than any version, well under Python's int-to-text limit.
MAX_VERSION_DIGITS = 64
_VERSION_CAP = Cap(MAX_VERSION_DIGITS, "digit", "dataset-version", "FIELD")


def warn_not_text(
    source: str, field: str, value: object, *, once: str | None = None
) -> None:
    """The one ``WARNING:`` (``dataset-field-invalid``) for a *field* of
    *source* holding *value*, of a type that is not text; with *once*, one
    in this process for the *field* of the source known by that key."""
    warn_dataset_field(log, NOT_TEXT, source, field, value, once=once)


def _is_blank(item: object) -> bool:
    """Whether *item* states nothing: ``None`` or blank text."""
    return item is None or (isinstance(item, str) and not item.strip())


def text_of(value: object) -> tuple[str | None, bool]:
    """The stripped text *value* states (``None``: none), and whether its
    shape can hold text: a string, a one-item list of one, or a JSON-LD
    node's ``@value`` (a literal) or ``@id`` (a reference) string."""
    if isinstance(value, list):
        if len(value) > 1:
            return None, False
        value = value[0] if value else None
    if isinstance(value, dict):
        for key in ("@value", "@id"):
            if isinstance(value.get(key), str):
                value = value[key]
                break
    if _is_blank(value):
        return None, True
    if isinstance(value, str):
        return value.strip(), True
    return None, False


def stated_text(
    value: object, source: str, field: str, *, once: str | None = None
) -> str | None:
    """*value*, a source's *field*, as stripped text (:func:`text_of`).
    ``None`` when absent or blank (``[None]`` and ``[""]`` too), silently;
    for any other shape (a number, another mapping, several items) also
    ``None``, with one ``WARNING:`` (*once*: :func:`warn_not_text`)."""
    text, holds_text = text_of(value)
    if not holds_text:
        warn_not_text(source, field, value, once=once)
    return text


def stated_texts(
    value: object, source: str, field: str, *, split: bool = True
) -> list[str]:
    """*value* as a list of stripped texts: each item of a list that reads
    as text (a string or a JSON-LD node's string), the others left out with
    one ``WARNING:`` for the field; a single text is one item, or, with
    *split*, several when it reads as a comma-separated list (a comma, no
    semicolon, under 200 characters)."""
    if split:
        return stated_texts_split(value, source, field)[0]
    if isinstance(value, list):
        return [text for _, text in stated_items(value, source, field)]
    text = stated_text(value, source, field)
    return [] if text is None else [text]


def stated_texts_split(
    value: object, source: str, field: str
) -> tuple[list[str], bool]:
    """:func:`stated_texts` of *value*, and whether they are the parts of
    one text split at its commas."""
    texts = stated_texts(value, source, field, split=False)
    if isinstance(value, list) or not texts:
        return texts, False
    (text,) = texts
    if "," in text and ";" not in text and len(text) < 200:
        return [part.strip() for part in text.split(",") if part.strip()], True
    return texts, False


def stated_items(
    items: Sequence[object], source: str, field: str, *, once: str | None = None
) -> list[tuple[int, str]]:
    """The stripped text of each of *items* that reads as text, with its
    place; one ``WARNING:`` for those of another shape (*once*:
    :func:`warn_not_text`)."""
    found: list[tuple[int, str]] = []
    refused: list[object] = []
    for place, item in enumerate(items):
        text, holds_text = (None, False) if isinstance(item, list) else text_of(item)
        if text is not None:
            found.append((place, text))
        elif not holds_text:
            refused.append(item)
    if refused:
        warn_not_text(source, field, refused[0], once=once)
    return found


def stated_name(value: object, source: str, field: str) -> str | None:
    """The name a *field* such as a creator states: text, or the ``name``
    of a node (a ``Person`` or ``Organization``); of a list, its first item
    that states something. A blank name or a placeholder
    (:func:`is_placeholder`) is none, silently."""
    return stated_name_at(value, source, field)[0]


def stated_name_at(
    value: object, source: str, field: str
) -> tuple[str | None, tuple[str | int, ...]]:
    """:func:`stated_name`, and where in *value* it was read: the place in a
    list, the key of a node, neither for a text by itself."""
    where: tuple[str | int, ...] = ()
    if isinstance(value, list):
        for place, item in enumerate(value):
            if not _is_blank(item) and not (
                isinstance(item, str) and is_placeholder(item)
            ):
                value, where = item, (place,)
                break
        else:
            return None, ()
    if isinstance(value, dict):
        for key in ("name", "sc:name", "schema:name"):
            if key in value:
                value, field = value[key], f"{field} name"
                where = (*where, key)
                break
        else:
            return None, ()
    return _not_placeholder(stated_text(value, source, field)), where


def _not_placeholder(text: str | None) -> str | None:
    """*text*, or ``None`` when it is a placeholder."""
    return None if text is not None and is_placeholder(text) else text


def _is_url(text: str, any_uri: bool) -> bool:
    """Whether *text* is a URL with a scheme and a host, or, with
    *any_uri*, another absolute URI (:func:`url_of`)."""
    if any(c.isspace() or not c.isprintable() for c in text):
        return False
    try:
        parts = urlsplit(text)
    except ValueError as exc:
        reraise_internal(exc)
        return False
    if _URL_SCHEME.fullmatch(parts.scheme) is None:
        return False
    if parts.netloc:
        return True
    # A one-letter scheme is a Windows drive; urlsplit lower-cases it.
    # A dot or a port's digits: a host with no scheme ("h.example:8080/x"), but
    # not a Handle ("hdl:2027/x").
    hosted = (
        len(parts.scheme) == 1
        or parts.scheme in ("http", "https")
        or "." in parts.scheme
        or (parts.scheme != "hdl" and _PORT.match(parts.path) is not None)
    )
    return any_uri and not hosted and bool(parts.path or parts.query)


def url_of(value: object, *, any_uri: bool = False) -> tuple[str | None, str | None]:
    """The URL *value* states, and why it states none
    (:data:`~pitloom.messages.datasets.NOT_TEXT` or
    :data:`~pitloom.messages.datasets.NOT_A_URL`); neither when it is
    absent, blank or a placeholder (:func:`is_placeholder`). A URL is text
    with a scheme and a host, no whitespace; with *any_uri*, a URI with no
    host too (``doi:10.1/x``, ``file:///data``, ``urn:x:y``)."""
    text, holds_text = text_of(value)
    if not holds_text:
        return None, NOT_TEXT
    text = _not_placeholder(text)
    if text is None or _is_url(text, any_uri):
        return text, None
    return None, NOT_A_URL


def stated_url(value: object, source: str, field: str) -> str | None:
    """A URL a *field* such as a download location states (:func:`url_of`).
    ``None`` when absent, blank or a placeholder, silently; for any other
    text, or another shape, with one ``WARNING:``."""
    text, problem = url_of(value)
    if problem is not None:
        warn_dataset_field(log, problem, source, field, value)
    return text


def stated_version(
    value: object, source: str, *, numbers: bool, field: str = "version"
) -> str | None:
    """A ``version``: text. With *numbers* (JSON, whose integers are
    unambiguous decimals), also a whole number as written, up to
    :data:`MAX_VERSION_DIGITS` digits. A placeholder
    (:func:`is_placeholder`) is none, silently. Anything else (a float:
    ``1.10`` reads as ``1.1``; a YAML 1.1 integer: ``1:1:1`` reads as
    ``3661``) is no version, with one ``WARNING:``."""
    if value is None or isinstance(value, (str, list, dict)):
        return _not_placeholder(stated_text(value, source, field))
    if numbers and isinstance(value, int) and not isinstance(value, bool):
        if abs(value) >= 10**MAX_VERSION_DIGITS:
            warn_over_cap(log, _VERSION_CAP, f"{source} {field}")
            return None
        return str(value)
    if numbers:
        warn_not_text(source, field, value)
    else:
        # The quoting advice only for a scalar YAML read from unquoted text.
        warn_dataset_field(log, UNQUOTED_VERSION, source, field, value)
    return None


def _count_of(value: object) -> tuple[int | None, str | None]:
    """The count *value* states, or why it states none: ``"count"`` (not a
    whole number of zero or more) or ``"cap"`` (over :data:`_COUNT_CAP`);
    ``(None, None)`` when absent."""
    if value is None:
        return None, None
    count: int | None = None
    if isinstance(value, bool):
        return None, "count"
    if isinstance(value, int):
        count = value
    elif isinstance(value, float) and value.is_integer():  # not inf or nan
        count = int(value)
    elif isinstance(value, str) and value.strip().isascii():
        digits = value.strip()
        if digits.isdigit():
            digits = digits.lstrip("0") or "0"
            if len(digits) > len(str(_COUNT_CAP.limit)):
                return None, "cap"
            count = int(digits)
    if count is None or count < 0:
        return None, "count"
    if count > _COUNT_CAP.limit:
        return None, "cap"
    return count, None


def _warn_count(reason: str, source: str, field: str) -> None:
    """The one ``WARNING:`` for a *field* of *source* that states no count,
    for *reason* (:func:`_count_of`)."""
    if reason == "cap":
        warn_over_cap(log, _COUNT_CAP, f"{source} {field}")
    else:
        warn_dataset_field(log, NOT_A_COUNT, source, field)


def stated_count(value: object, source: str, field: str) -> int | None:
    """A size or count: a whole number of zero or more, as a number, an
    integral float (``3.0``) or ASCII digits as text, up to the largest
    integer canonical JSON can write. Anything else (a negative, ``true``,
    ``1.9``, an infinity, other text, a larger number) is none, with one
    ``WARNING:``."""
    count, reason = _count_of(value)
    if reason is not None:
        _warn_count(reason, source, field)
    return count


def is_stated_count(value: object) -> bool:
    """Whether *value* states a count :func:`stated_count` keeps; silent."""
    return _count_of(value)[0] is not None


def is_over_count_cap(value: object) -> bool:
    """Whether *value* states a count too large to write
    (:func:`stated_count` says so); silent."""
    return _count_of(value)[1] == "cap"
