# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How the lines of the ID registry show a name that holds a credential.

See also: :mod:`tests.id_registry.test_credentials_registry_shapes` (which names
hold one) and :mod:`tests.cli.test_cli_id_import_ambiguous` (the line of
``loom id import`` about a name held by several elements).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from pitloom.core.unshown import UNSHOWN, key_shown
from pitloom.id_registry import PACKAGE_TYPE, IdRegistry
from pitloom.id_registry._ambiguous import WrittenKey, say_ambiguous_keys, shown_id
from pitloom.id_registry._harvest import (
    _harvest_elements,
    _import_sbom_element,
    _log_r_kept,
)
from pitloom.id_registry._harvest._skip import without_base_stubs
from pitloom.messages._field_writers import (
    cut_entity_text,
    entities_text,
    entity_text,
)

_URL = "https://u:made-up-1@h.example/x"
_MASKED = "https://***:***@h.example/x"
_BODY = "Ab3cDe5fG" + "h7jKl9mNp2q"


@pytest.mark.parametrize(
    ("key", "shown"),
    [
        (_URL, _MASKED),
        (f"{_URL};v:made-up-2@k.example", UNSHOWN),
        (f"{_URL}\nv :made-up-2@k.example", UNSHOWN),
        (f"{_URL}\nv:made-up-2%40k.example", UNSHOWN),
        (f"{_URL}, v:made-up-2\u200b@k.example", UNSHOWN),
        (f"{_URL};v\u200b:made-up-2@k.example", UNSHOWN),
        (f"{_URL}, /v:made-up-2@k.example", UNSHOWN),
        (f"{_URL};v:made-up-2@10.0.0.1", UNSHOWN),
        (f"v:made-up-2@k.example;{_URL}", UNSHOWN),
        ("ann:made-up-1@k:o/r;x://u: made-up-2@h", UNSHOWN),
        (f"{_MASKED} v:made-up-2@3com.example", UNSHOWN),
        (f"{_MASKED} v:made-up-2@1-host", UNSHOWN),
        (f"{_MASKED} v:made-up-2@2fa.corp", UNSHOWN),
        (f"{_URL};v:made-up-2@1-host", UNSHOWN),
        (f"{_MASKED} v:made-up-2@1.0", UNSHOWN),
        (f"{_MASKED} made-up-2@1:22", UNSHOWN),
        (f"{_MASKED} x://made-up-2@1.0", UNSHOWN),
        (f"{_MASKED}v:made-up-2@k.example", UNSHOWN),
        (f"{_MASKED}v%3Amade-up-2%40k.example", UNSHOWN),
        (f"{_MASKED} v%3Amade-up-2%40k.example", UNSHOWN),
        (f"{_MASKED} v:made-up-2@sha256:x", UNSHOWN),
        (f"{_MASKED} v:made-up-2@sha256:2222", UNSHOWN),
    ],
    ids=[
        "one",
        "after",
        "line",
        "encoded",
        "format",
        "name",
        "slash",
        "address",
        "before",
        "colon",
        "host-3com",
        "host-1",
        "host-2fa",
        "host-after",
        "host-number",
        "host-port",
        "other-url",
        "glued",
        "glued-encoded",
        "masked-encoded",
        "host-sha",
        "host-sha-port",
    ],
)
def test_a_registry_name_is_shown_by_one_rule(key: str, shown: str) -> None:
    """Masked, or the line says that it is not shown."""
    assert key_shown(key) == shown


@pytest.mark.parametrize(
    "text",
    [
        "{}/p@1.0",
        "{}/p@1.0?a=b",
        "{} a@1.0 b@v2",
        "{}/r.git@v1:sub",
        "{}/img:tag@sha256:0a1b2c3d4e5f",
        "{}?token=***",
        "img:tag@sha256:0a1b2c3d4e5f {}",
        "{}#port:8080",
        "git+{}?token=***&v=1@2",
    ],
)
def test_an_ordinary_name_keeps_its_line(text: str) -> None:
    """A version, a port, a tag or a digest beside a mask is none."""
    masked = text.format(_MASKED)
    assert key_shown(text.format(_URL)) == key_shown(masked) == masked


@pytest.mark.parametrize(
    "text",
    [
        "{}/img:1.0@k",
        "npm:a@1.0 {}",
        "npm:a@v1.2.3 {}",
        "npm:a@1.0/b {}",
        "npm:@scope/p {}",
        "{} mailto:a@b",
        "v:***@k.example {}",
    ],
)
def test_a_name_that_may_be_a_user_is_shown_when_its_url_is_masked_here(
    text: str,
) -> None:
    """Beside a mask written before, what it is cannot be told."""
    assert key_shown(text.format(_URL)) == text.format(_MASKED)
    assert key_shown(text.format(_MASKED)) == UNSHOWN


@pytest.mark.parametrize("debug", [False, True], ids=["info", "debug"])
def test_a_name_held_by_several_elements_is_shown_by_the_shared_rule(
    debug: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Each name of the line; one with no credential as it is."""
    split = f"x-glpat-{_BODY[:9]}\x01{_BODY[9:]}"
    names = ("a b", _URL, "x://u: made-up-1@h", split)
    log = logging.getLogger("pitloom.id_registry")
    with caplog.at_level(logging.DEBUG, log.name):
        say_ambiguous_keys(log, "left", [(PACKAGE_TYPE, n) for n in names], debug=debug)
    (line,) = caplog.messages
    assert line.endswith(
        "(name held by several elements): "
        f"{PACKAGE_TYPE} 'a b', {PACKAGE_TYPE} '{_MASKED}', "
        f"{PACKAGE_TYPE} {UNSHOWN}, {PACKAGE_TYPE} {UNSHOWN}"
    )


_SHOWN = {
    "a@1.0": "a@1.0",
    _URL: _MASKED,
    _MASKED: _MASKED,
    "x://u: made-up-1@h": UNSHOWN,
    f"{_URL};v:made-up-2@k.example": UNSHOWN,
    f"x-glpat-{_BODY[:9]}\x01{_BODY[9:]}": UNSHOWN,
}


@pytest.mark.parametrize("write", [entity_text, cut_entity_text])
def test_a_line_shows_an_element_by_the_same_rule(
    write: Callable[[object], str],
) -> None:
    assert [write(name) for name in _SHOWN] == list(_SHOWN.values())
    assert entities_text(tuple(_SHOWN)) == ", ".join(_SHOWN.values())


def test_a_registry_line_shows_a_held_name_by_the_same_rule(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The line that says a name's recorded content changed."""
    registry = IdRegistry.new("https://spdx.example/m")
    name = "see x://u: made-up-1@h"
    with caplog.at_level(logging.INFO, "pitloom.id_registry"):
        for digit in "ab":
            registry.register(PACKAGE_TYPE, name, sha256=digit * 64)
    assert UNSHOWN in caplog.messages[-1] and "made-up" not in caplog.messages[-1]


def test_a_debug_line_shows_a_name_by_the_same_rule(
    caplog: pytest.LogCaptureFixture,
) -> None:
    key, held = (
        (PACKAGE_TYPE, "x://u: made-up-1@h"),
        (PACKAGE_TYPE, "y://v: made-up-2@k"),
    )
    registry = IdRegistry.new("https://spdx.example/m")
    twin = SimpleNamespace(spdxId="https://spdx.example/m#a", name="a")
    twins = {twin.spdxId: (key, "https://spdx.example/m#b")}
    with (
        caplog.at_level(logging.DEBUG, "pitloom.id_registry"),
        patch("pitloom.id_registry._harvest.pointer_twins", return_value=twins),
    ):
        _log_r_kept(WrittenKey(key, True), held, imported=False)
        _harvest_elements(registry, [twin], imported=False)
    kept, same = caplog.messages
    assert f"{PACKAGE_TYPE} {UNSHOWN} not" in kept and kept.endswith(f"under {UNSHOWN}")
    assert f"{PACKAGE_TYPE} {UNSHOWN}: element id {twin.spdxId}" in same


@pytest.mark.parametrize(
    ("spdx_id", "shown"),
    [
        ("https://k.example/m#a", "https://k.example/m#a"),
        ("https://k.example/m#a\x1b", "'https://k.example/m#a\\x1b'"),
        (f"https://k.example/m#x-glpat-{_BODY[:9]}\x01{_BODY[9:]}", UNSHOWN),
    ],
    ids=["plain", "escape", "token"],
)
def test_an_id_of_a_debug_line_is_one_line(spdx_id: str, shown: str) -> None:
    assert shown_id(spdx_id) == shown


def test_a_debug_line_shows_an_id_by_the_same_rule(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The ids of an element left out, and a name with no type of a key."""
    registry = IdRegistry.new("https://spdx.example/m")
    plain, masked, held = (
        SimpleNamespace(spdxId=f"{start}k.example/m#a", name=name)
        for start, name in (
            ("https://", "a\nb"),
            ("https://u:made-up-1@", "https://u:made-up-2@k.example/b"),
            ("x://u: made-up-3@", "x://u: made-up-4@h"),
        )
    )
    other = (PACKAGE_TYPE, "b"), held.spdxId
    with (
        caplog.at_level(logging.DEBUG, "pitloom.id_registry"),
        patch(
            "pitloom.id_registry._harvest.pointer_twins",
            return_value={masked.spdxId: other},
        ),
        patch("pitloom.id_registry._harvest._written_key", return_value=None),
    ):
        _harvest_elements(registry, [masked], imported=False)
        with patch("pitloom.id_registry._harvest._skip.is_base_model_stub", bool):
            without_base_stubs([plain, masked, held], registry.reserve_id)
        for obj in (plain, masked, held):
            _import_sbom_element(registry, obj)
    shown = "https://***:***@k.example/m#a"
    assert caplog.messages == [
        f"ID registry: {PACKAGE_TYPE} 'b': element id {shown} not harvested: same oid"
        f" as {UNSHOWN}",
        *(
            f"ID registry: base-model stub {text} not harvested: no model of its own"
            for text in (plain.spdxId, shown, UNSHOWN)
        ),
        *(
            f"Import: skipping {text} (no SPDX 3 compact type)"
            for text in (r"'a\nb'", "'https://***:***@k.example/b'", UNSHOWN)
        ),
    ]
