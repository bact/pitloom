# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said of an entry of an extra that has an extra test of its own.

See also: test_dep_scope.py (the edge of each dependency).
"""

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from tests._code_records import coded
from tests.assemble.test_dep_scope import dependency_edge

_OPT = spdx3.RelationshipType.hasOptionalDependency


#: A term whose extra cannot be isolated beside the extra ``dev`` that declares
#: the entry: (marker, comment, lines said, by the end of their code).
_PARTIAL = {
    "arbitrary-equal": (
        'extra === "x" and extra == "dev"',
        "extras: dev",
        ["unusable"],
    ),
    "not-equal": ('extra == "dev" and extra != "x"', "extras: dev", ["unusable"]),
    "or-python": (
        '(extra == "x" or python_version < "3.9") and extra == "dev"',
        "extras: dev",
        ["unusable"],
    ),
    "in-parentheses": (
        '(extra != "x" and extra == "dev") and os_name == "nt"',
        "extras: dev",
        ["unusable"],
    ),
    "blank": ('extra == " " and extra == "dev"', "extras: dev", ["unusable"]),
    # What a term ignored needs together is ignored too.
    "joined-inside": (
        '((extra == "a" and extra == "b" and extra != "c") or os_name == "nt") '
        'and extra == "dev"',
        "extras: dev",
        ["unusable"],
    ),
    "joined-beside": (
        'extra == "x" and extra != "y" and extra == "dev"',
        "extras: dev, x",
        ["unusable", "ambiguous"],
    ),
}


@pytest.mark.parametrize(
    ("marker", "comment", "said"), _PARTIAL.values(), ids=list(_PARTIAL)
)
def test_an_entry_keeps_the_extra_that_declares_it(
    marker: str, comment: str, said: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    """Whatever its own marker: it is never installed without that extra."""
    dep = f"foo; {marker}"
    with caplog.at_level("WARNING"):
        edge = dependency_edge([dep, dep], "demo")

    assert (edge.rel_type, edge.comment) == (_OPT, comment)
    lines = coded(caplog)
    assert [code for code, _ in lines] == [f"extra-gate-{word}" for word in said]
    names = ", ".join(repr(x) for x in comment.removeprefix("extras: ").split(", "))
    assert lines[0][1].startswith("PACKAGE=foo: ")
    assert lines[0][1].endswith(
        f"cannot be isolated in full; read as optional for extras {names}"
    )


@pytest.mark.parametrize(
    ("declared", "said"),
    [
        # Listed under an extra that includes its own, as Pitloom, Hatchling:
        # neither stands for the other, whichever comes first.
        (
            [
                'foo; extra == "q" and extra == "all"',
                'foo; extra == "q" and extra == "dev"',
            ],
            [("'foo; extra == \"q\"'", "'all', 'dev', 'q'")],
        ),
        (
            [
                "foo; (extra == 'q') and extra == 'a'",
                "foo; (extra == 'q') and extra == 'b'",
            ],
            [("\"foo; (extra == 'q')\"", "'a', 'b', 'q'")],
        ),
        (
            [
                'foo; extra != "q" and extra == "a"',
                'foo; extra != "q" and extra == "b"',
            ],
            [("'foo; extra != \"q\"'", "'a', 'b'")],
        ),
        # An entry another one starts with keeps its own line.
        (
            [
                'foo; extra == "q" and extra == "a"',
                'foo; extra == "q" and extra == "r" and extra == "b"',
            ],
            [
                ('\'foo; extra == "q" and extra == "a"\'', "'a', 'q'"),
                (
                    '\'foo; extra == "q" and extra == "r" and extra == "b"\'',
                    "'b', 'q', 'r'",
                ),
            ],
        ),
        (
            [
                'foo>1; extra == "q" and extra == "a"',
                'foo; extra == "q" and extra == "a"',
            ],
            [
                ('\'foo>1; extra == "q" and extra == "a"\'', "'a', 'q'"),
                ('\'foo; extra == "q" and extra == "a"\'', "'a', 'q'"),
            ],
        ),
        (
            [
                'foo; extra != "q" and extra == "a"',
                'foo; extra != "q" and python_version < "3.9" and extra == "b"',
            ],
            [
                ('\'foo; extra != "q" and extra == "a"\'', "'a'"),
                (
                    '\'foo; extra != "q" and python_version < "3.9" and extra == "b"\'',
                    "'b'",
                ),
            ],
        ),
        # Only the last test is of the extra it is listed under.
        (
            [
                'foo; extra == "q" and extra == "a" and extra == "b"',
                'foo; extra == "q" and extra == "c" and extra == "b"',
            ],
            [
                (
                    '\'foo; extra == "q" and extra == "a" and extra == "b"\'',
                    "'a', 'b', 'q'",
                ),
                (
                    '\'foo; extra == "q" and extra == "c" and extra == "b"\'',
                    "'b', 'c', 'q'",
                ),
            ],
        ),
        # The form of flit: the extra is first, so each is an entry.
        (
            [
                "foo ; extra == 'a' and ( extra == 'q')",
                "foo ; extra == 'a' and ( extra == 'r')",
            ],
            [
                ("\"foo ; extra == 'a' and ( extra == 'q')\"", "'a', 'q'"),
                ("\"foo ; extra == 'a' and ( extra == 'r')\"", "'a', 'r'"),
            ],
        ),
    ],
    ids=[
        "pitloom",
        "hatchling",
        "partial",
        "prefix",
        "versions",
        "other-term",
        "last-test",
        "flit",
    ],
)
def test_an_entry_is_said_once_with_the_extras_of_all(
    declared: list[str], said: list[tuple[str, str]], caplog: pytest.LogCaptureFixture
) -> None:
    """However many extras list it."""
    with caplog.at_level("WARNING"):
        dependency_edge(declared, "demo")
    lines = [text for _, text in coded(caplog)]
    assert len(lines) == len(said)
    for (entry, extras), text in zip(said, lines, strict=True):
        assert f" {entry}" in text
        assert f"extras {extras}" in text
