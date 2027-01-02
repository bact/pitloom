# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``pitloom.core.file_names.sbom_base_name``: a base name loses one
trailing ``.spdx3.json`` and says so once.

See also: :mod:`tests.test_sbom_basename_surfaces` (every surface that
takes a base name).
"""

from __future__ import annotations

import re

import pytest

from pitloom.core.file_names import (
    CONFIG_BASENAME_PLACE,
    default_sbom_basename,
    is_plain_file_name,
    sbom_base_name,
    sbom_file_name,
)
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import code_of, trusted_message
from pitloom.messages.config import ConfigPlace, Parameter
from tests.warning_helpers import logged_warnings

# The stage of a base name: read from a file, or given by a caller.
_FILE = CONFIG_BASENAME_PLACE
_PARAM = Parameter("--sbom-basename")
_WHERE = pytest.mark.parametrize("where", [_FILE, _PARAM], ids=["file", "parameter"])


def code_of_record(record: object) -> object:
    """The code a record carries."""
    return getattr(record, CODE_ATTR, None)


def _label(where: ConfigPlace | Parameter) -> str:
    """How a warning names *where*: the place's text or the parameter's name."""
    return where.text if isinstance(where, ConfigPlace) else where.name


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("x", None),
        ("x.json", None),
        ("x.spdx3", None),
        ("x.spdx3.jsonx", None),
        ("x.spdx3.json", "x"),
        ("x.SPDX3.JSON", "x"),
        ("x.Spdx3.Json", "x"),
        ("x.spdx3.json.spdx3.json", "x"),
        ("  x.spdx3.json  ", "x"),
        ("x .spdx3.json", "x"),
    ],
)
@_WHERE
def test_sbom_base_name_strips_once_and_warns_once(
    value: str,
    expected: str | None,
    where: ConfigPlace | Parameter,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A stripped value is announced by exactly one ``WARNING``, naming the
    label and both values; an unchanged value is returned as given, quietly."""
    assert sbom_base_name(value, where) == (value if expected is None else expected)
    # Read twice, as a config is: still one line.
    sbom_base_name(value, where)
    warnings = logged_warnings(caplog)
    if expected is None:
        assert not warnings
        return
    assert len(warnings) == 1
    assert warnings[0].startswith(f"{_label(where)}: a string {value!r} ")
    assert warnings[0].endswith(f"; using {expected}")
    (record,) = [r for r in caplog.records if r.levelname == "WARNING"]
    assert code_of_record(record) == "sbom-name-invalid"


@_WHERE
def test_a_long_base_name_is_cut_in_the_line(
    where: ConfigPlace | Parameter, caplog: pytest.LogCaptureFixture
) -> None:
    """A 1 MB base name: used whole, shown cut, one trusted line."""
    value = " " + "b" * 1_000_000
    assert sbom_base_name(value, where) == value.strip()
    (warning,) = logged_warnings(caplog)
    assert len(warning) < 2000
    assert warning.endswith("b...")
    (record,) = [r for r in caplog.records if r.levelname == "WARNING"]
    printed = f"WARNING: {record.getMessage()} [{code_of_record(record)}]"
    assert trusted_message(printed) is not None


@_WHERE
def test_each_stripped_value_warns_once(
    where: ConfigPlace | Parameter, caplog: pytest.LogCaptureFixture
) -> None:
    """Two different values at one place: one ``WARNING`` each."""
    for value in (" a ", " b ", " a "):
        sbom_base_name(value, where)
    warnings = logged_warnings(caplog)
    assert [w.rsplit(" ", 1)[-1] for w in warnings] == ["a", "b"]


@pytest.mark.parametrize(
    "value",
    [".spdx3.json", ".SPDX3.JSON", "  .spdx3.json", "..spdx3.json", "...spdx3.json"],
)
@pytest.mark.parametrize(
    ("where", "text", "code"),
    [
        (
            _FILE,
            "[tool.pitloom] sbom-basename: must be a plain file name",
            "config-invalid",
        ),
        (_PARAM, "--sbom-basename: must be a plain file name", "option-invalid"),
    ],
    ids=["file", "parameter"],
)
def test_sbom_base_name_refuses_only_the_extension(
    value: str,
    where: ConfigPlace | Parameter,
    text: str,
    code: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Nothing is left to name the file: an error, not a warning; the stage
    (a file or a caller's value) picks the code."""
    with pytest.raises(ValueError, match=re.escape(text)) as exc:
        sbom_base_name(value, where)
    assert code_of(exc.value) == code
    assert not logged_warnings(caplog)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("x", "x.spdx3.json"), ("x.SPDX3.json", "x.spdx3.json")],
)
def test_sbom_file_name_adds_the_extension_once(value: str, expected: str) -> None:
    assert sbom_file_name(value, _FILE) == expected
    assert sbom_file_name(value) == expected  # the default place


@pytest.mark.parametrize(
    ("name", "plain"),
    [
        ("x", True),
        ("x.json", True),
        (" x ", True),
        ("com10", True),
        ("", False),
        ("..", False),
        ("a/b", False),
        ("a\\b", False),
        ("a:b", False),
        ("a\x00b", False),
        ("a\tb", False),
        ("a\nb", False),
        ("a\u202eb", False),
        ('a"b', False),
        ("a<b", False),
        ("a>b", False),
        ("a|b", False),
        ("a?b", False),
        ("a*b", False),
        ("x.", False),
        ("CON", False),
        ("nul.spdx3.json", False),
        ("Com1.txt", False),
        ("lpt9 .x", False),
    ],
)
def test_is_plain_file_name(name: str, plain: bool) -> None:
    """A name that stays a file name on Windows too: no separator, control
    character, trailing dot or device name."""
    assert is_plain_file_name(name) is plain


@pytest.mark.parametrize(
    ("name", "version", "expected"),
    [
        ("demo", "1.0", "demo-1.0"),
        ("demo", None, "demo"),
        ("demo", "", "demo"),
        (None, "1.0", "sbom-1.0"),
        (None, None, "sbom"),
        ("../../escaped", "1.0", ".._.._escaped-1.0"),
        ("a/b\\c:d", "1\n2", "a_b_c_d-1_2"),
        ('a"<b>|?*', None, "a__b____"),
        ("con", None, "sbom"),
        ("Nul", "", "sbom"),
        ("con", "1.0", "con-1.0"),
        ("https://u:S3CRET@h/x", "1.0", "sbom-1.0"),
        ("demo", "https://u:S3CRET@h/x", "demo"),
        ("x?token=S3CRET", "1.0", "sbom-1.0"),
        ("https://u:S3CRET/x", "1.0", "sbom-1.0"),
        ("urn:x:https://u:S3CRET@h", "1.0", "sbom-1.0"),
        ("https://h.example/x", None, "https___h.example_x"),
        # A valid project name: as the file name of its wheel has it.
        ("My-Project", "1.0", "my_project-1.0"),
        ("Zope.-_Interface", "1.0-RC.1", "zope_interface-1.0rc1"),
        # A valid version: so too. Another is only escaped.
        ("a", "v01.0+Ab-1", "a-1.0+ab.1"),
        ("a", "1.0-SNAPSHOT x", "a-1.0-SNAPSHOT_x"),
        ("a", "1.0\n", "a-1.0_"),
        ("a", "1" * 700, "a-" + "1" * 700),
        ("A", None, "a"),
        ("CON", None, "sbom"),
        # No valid one (an end that is no letter or digit, a space, a line
        # break, not ASCII): only escaped.
        ("_My-Pkg", None, "_My-Pkg"),
        ("My-Pkg.", "1", "My-Pkg.-1"),
        ("My Pkg", None, "My_Pkg"),
        ("My-Pkg\n", None, "My-Pkg_"),
        ("Caf\u00e9-X", None, "Caf\u00e9-X"),
    ],
)
def test_default_sbom_basename(
    name: str | None, version: str | None, expected: str
) -> None:
    """Parts are escaped, so a project cannot choose a directory; a name that
    Windows would open as a device falls back to ``sbom``. A part that holds
    a credential is left out."""
    base = default_sbom_basename(name, version)
    assert base == expected
    assert is_plain_file_name(f"{base}.spdx3.json")


@pytest.mark.parametrize(
    ("value", "expected"),
    [(" x", "x"), ("x ", "x"), ("\tx\t", "x")],
)
def test_sbom_base_name_trims_white_space_and_says_so(
    caplog: pytest.LogCaptureFixture, value: str, expected: str
) -> None:
    assert sbom_base_name(value, _FILE) == expected
    assert len(logged_warnings(caplog)) == 1
