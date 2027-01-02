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

import pytest

from pitloom.core.unshown import UNSHOWN, key_shown
from pitloom.id_registry import PACKAGE_TYPE
from pitloom.id_registry._ambiguous import say_ambiguous_keys

_URL = "https://u:made-up-1@h.example/x"
_MASKED = "https://***:***@h.example/x"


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
    ],
)
def test_a_registry_name_is_shown_by_one_rule(key: str, shown: str) -> None:
    """Masked, or the line says that it is not shown."""
    assert key_shown(key) == shown


@pytest.mark.parametrize(
    "text",
    [
        "{}/p@1.0",
        "{}/r.git@v1:sub",
        "{}/img:1.0@k",
        "{}/img:tag@sha256:0a1b",
        "v:***@k.example {}",
        "{}?token=***",
        "npm:a@1.0 {}",
        "npm:a@v1.2.3 {}",
        "img:tag@sha256:0a1b {}",
        "{}#port:8080",
        "git+{}?token=***&v=1@2",
    ],
)
def test_an_ordinary_name_keeps_its_line(text: str) -> None:
    """A version, a port, a tag or a digest beside a mask is none."""
    masked = text.format(_MASKED)
    assert key_shown(text.format(_URL)) == key_shown(masked) == masked


@pytest.mark.parametrize("debug", [False, True], ids=["info", "debug"])
def test_a_name_held_by_several_elements_is_shown_by_the_shared_rule(
    debug: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Each name of the line; one with no credential as it is."""
    split = "x-glpat-Ab3cDe5fG\x01h7jKl9mNp2q"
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
