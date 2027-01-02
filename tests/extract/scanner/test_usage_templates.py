# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edge cases of ``str.format`` / ``%`` templates, path joining and matching
(:mod:`pitloom.extract._usage_match`) and ``usage_models`` found by
mutation testing.

See also: :mod:`tests.extract.scanner.test_usage_match` (the main cases) and
:mod:`tests.extract.scanner.test_usage_ast_edges`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import logging
import sys
from collections.abc import Callable

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.model_usage import ModelUsage, UsageAccess
from pitloom.extract import _usage_match
from pitloom.extract._usage_attach import usage_models
from pitloom.extract._usage_match import (
    Templates,
    UsageModel,
    UsageOverCap,
    after_first_separator,
    join_path,
    matches,
)
from pitloom.extract._usage_table import access_of_mode
from pitloom.extract.scan_candidates import UsageSource
from pitloom.extract.scanner import attach_usage_references
from tests._code_records import coded
from tests._linear_time import assert_linear_time

from ._usage_helpers import accesses

_ONE = ("model.pkl",)


@pytest.mark.parametrize(
    ("template", "args", "expected"),
    [
        ("{[0]}/{}", ["a", "model.pkl"], "model.pkl"),
        ("{1}", ["a"], None),
        ("{:{}}/{}", ["a", "b", "model.pkl"], None),
        ("{.real}", ["model.pkl"], None),
        ("{:s}", ["d/model.pkl"], "d/model.pkl"),
        ("{!s}", ["d/model.pkl"], "d/model.pkl"),
        ("{!r}", ["d/model.pkl"], None),
        ("{:>9}", ["d/model.pkl"], None),
        ("{0}/{0}", ["d"], "d/d"),
        ("{", ["d"], None),
        ("x/{}/{}", ["a", None], None),
        ("{}{}/{{}}", [None, "b"], "{}"),
    ],
    ids=str,
)
def test_format_template(
    template: str, args: list[str | None], expected: str | None
) -> None:
    assert Templates().format(template, args, {}) == expected


@pytest.mark.parametrize(
    ("template", "values", "expected"),
    [
        ("% s/model.pkl", ["a"], "model.pkl"),
        ("%*s/model.pkl", ["5", "x"], "model.pkl"),
        ("%.*f/model.pkl", ["2", "3.14"], "model.pkl"),
        ("%ls/model.pkl", ["d"], "d/model.pkl"),
        ("%()s/model.pkl", ["a"], "model.pkl"),
        ("%X/model.pkl", ["a"], "model.pkl"),
        ("%da/%db/model.pkl", ["1", "2"], "model.pkl"),
        ("%*s/%s", ["5", "x", "model.pkl"], None),
        ("%.3s/model.pkl", ["other"], "model.pkl"),
        ("%-s/model.pkl", ["other"], "model.pkl"),
        ("%s/model.pkl", ["other"], "other/model.pkl"),
        ("", [], None),
        ("100%%/model.pkl", [], "100%/model.pkl"),
    ],
    ids=str,
)
def test_percent_template(
    template: str, values: list[str], expected: str | None
) -> None:
    assert Templates().percent(template, values) == expected


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("data", "\\abs\\model.pkl", "\\abs\\model.pkl"),
        ("data", "C:/model.pkl", "C:/model.pkl"),
        ("data/", "model.pkl", "data/model.pkl"),
        ("data\\", "model.pkl", "data/model.pkl"),
    ],
    ids=str,
)
def test_join_path(left: str, right: str, expected: str) -> None:
    assert join_path(left, right) == expected


def test_after_first_separator_drops_every_leading_separator() -> None:
    assert after_first_separator("a//model.pkl") == "model.pkl"
    assert after_first_separator("a\\model.pkl") == "model.pkl"
    assert after_first_separator("a/") is None


@pytest.mark.parametrize(
    ("text", "paths", "expected"),
    [
        ("c:/model.pkl", ("a/model.pkl",), False),
        ("~/model.pkl", _ONE, True),
        ("/%s/../model.pkl", _ONE, True),
        ("/%s/../model.pkl", ("data/model.pkl",), True),
        ("/%s/model.pkl", ("data/model.pkl",), True),
        ("data/C:/model.pkl", ("data/model.pkl",), False),
        ("/%s/model.pkl", _ONE, True),
    ],
    ids=str,
)
def test_matches_corners(text: str, paths: tuple[str, ...], expected: bool) -> None:
    assert matches(text, UsageModel("model.pkl", paths)) is expected


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("open('%d/model.pkl' % 'other')", {UsageAccess.READ}),
        ("open('%s/model.pkl' % 'other')", set()),
    ],
    ids=str,
)
def test_only_a_bare_percent_s_is_filled(code: str, expected: set[UsageAccess]) -> None:
    assert accesses(code, "model.pkl", ("data/model.pkl",)) == expected


def test_access_of_mode_reads_universal_newlines_only_with_r() -> None:
    assert access_of_mode("rU") is UsageAccess.READ
    assert access_of_mode("U") is UsageAccess.UNKNOWN


def test_usage_models_keeps_a_relative_physical_path_beside_the_relative_one() -> None:
    meta = AiModelMetadata(
        format_info=AiModelFormatInfo(
            model_format=AiModelFormat.ONNX,
            file_name="m.onnx",
            file_path_relative="pkg/m.onnx",
            physical_path="src/pkg/m.onnx",
        )
    )
    assert [m.paths for _, m in usage_models([meta])] == [
        ("pkg/m.onnx", "src/pkg/m.onnx")
    ]


def test_a_field_number_is_a_decimal_digit_as_in_cpython() -> None:
    """``{\u0663}`` is position 3; ``{\u00b2}`` is a keyword, as in ``str.format``."""
    args = ["a", "b", "c", "d/model.pkl"]
    kwargs = {"\u00b2": "k/model.pkl"}
    assert Templates().format("{\u0663}", args, kwargs) == "d/model.pkl"
    assert Templates().format("{\u00b2}", args, kwargs) == "k/model.pkl"


@pytest.mark.skipif(
    not hasattr(sys, "set_int_max_str_digits"), reason="no int digit limit"
)
def test_a_field_number_over_the_int_digit_limit_is_not_known() -> None:
    set_limit = sys.set_int_max_str_digits
    old = sys.get_int_max_str_digits()
    set_limit(640)
    try:
        assert Templates().format("{" + "9" * 1000 + "}/model.pkl", ["a"], {}) == (
            "model.pkl"
        )
    finally:
        set_limit(old)


def test_one_reading_serves_each_use_with_its_own_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A template of 4,000 characters used 2,500 times was read 2,500 times.
    ``%`` and ``str.format`` read one text differently."""
    read: list[str] = []
    for name in ("_format_tail", "_percent_tail"):
        plain = getattr(_usage_match, name)

        def counted(template: str, plain: Callable[[str], object] = plain) -> object:
            read.append(template)
            return plain(template)

        monkeypatch.setattr(_usage_match, name, counted)
    templates = Templates()
    both = "%s/{}"
    for given in ("a", None, "b", "a"):
        tail = f"%s/{given}" if given else None
        assert templates.format(both, [given], {}) == tail
        assert templates.percent(both, [given]) == (f"{given}/{{}}" if given else "{}")
    assert read == [both, both]


def test_a_script_reads_its_template_once(monkeypatch: pytest.MonkeyPatch) -> None:
    read: list[str] = []
    plain: Callable[[str], object] = vars(_usage_match)["_percent_tail"]

    def counted(template: str) -> object:
        read.append(template)
        return plain(template)

    monkeypatch.setattr(_usage_match, "_percent_tail", counted)
    uses = "".join(f"open(A % 'd{n}', 'rb')\n" for n in range(20))
    found = accesses(f"A = '%s/model.pkl'\n{uses}", paths=("d7/model.pkl",))
    assert found and read == ["%s/model.pkl"]


def test_a_named_field_and_one_by_position_take_their_own_argument() -> None:
    assert Templates().format("{a}/{}", ["x"], {"a": "d"}) == "d/x"
    assert Templates().percent("%s/m", {"a": "d"}) == "m"


def test_the_templates_kept_are_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    """The oldest is read again once more than those kept have been used."""
    read: list[str] = []
    plain: Callable[[str], object] = vars(_usage_match)["_percent_tail"]

    def counted(template: str) -> object:
        read.append(template)
        return plain(template)

    monkeypatch.setattr(_usage_match, "_percent_tail", counted)
    templates = Templates()
    for n in [*range(300), 299, 0]:
        assert templates.percent(f"{n}/%s", ["a"]) == f"{n}/a"
    assert read == [f"{n}/%s" for n in [*range(300), 0]]


@pytest.mark.parametrize(
    ("template", "values", "expected"),
    [
        ("%(a%(b)s/m", {"a%(b": "d"}, "d/m"),
        ("%(a)!/%(b)s", {"b": "d"}, "%(a)!/d"),
        ("%(a/%s", ["d"], "%(a/d"),
        ("%(%(a)", {"a": "d"}, "%(%(a)"),
        ("a%05d/m", ["d"], "m"),
        ("x/%s/%d/m", ["a"], "m"),
        ("a%00!/%s", ["d"], "a%00!/d"),
        ("%(*)d/%s/m", ["d"], "m"),
    ],
    ids="nested no-type open open-twice zeros last zeros-open star-key".split(),
)
def test_a_percent_sign_that_starts_no_field_is_text(
    template: str, values: list[str] | dict[str, str], expected: str
) -> None:
    assert Templates().percent(template, values) == expected


@pytest.mark.parametrize("unit", ["%(", "0"])
@pytest.mark.parametrize("end", ["", ")", ")!"])
def test_a_percent_template_is_read_in_linear_time(
    monkeypatch: pytest.MonkeyPatch, unit: str, end: str
) -> None:
    monkeypatch.setattr(_usage_match, "MAX_TEMPLATE_CHARS", sys.maxsize)
    assert_linear_time(
        lambda text: Templates().percent(text, []),
        lambda size: f"%{unit * (size // len(unit))}{end}",
        1000,
    )


def test_no_template_is_read_past_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """The characters of the two kinds are counted together, each template once."""
    monkeypatch.setattr(_usage_match, "MAX_TEMPLATE_CHARS", 8)
    templates = Templates()
    for _ in range(3):
        assert templates.format("a/{}", ["m"], {}) == "a/m"
        assert templates.percent("b/%s", ["m"]) == "b/m"
    over = [templates.over_cap]
    with pytest.raises(UsageOverCap):
        templates.percent("%s", ["m"])
    assert [*over, templates.over_cap] == [False, True]
    with pytest.raises(UsageOverCap):
        templates.format("{}", ["m"], {})
    assert templates.percent("b/%s", ["m"]) == "b/m"  # read before


@pytest.mark.parametrize("cap", [4, 1024], ids=["over", "under"])
@pytest.mark.parametrize(
    "path",
    [
        "os.path.join('/elsewhere/{}'.format('x'), 'model.pkl')",
        "Path('other/%s' % 'x') / 'model.pkl'",
        "'other/%s' % 'x' + '/model.pkl'",
        "f\"{'other/%s' % 'x'}/model.pkl\"",
        "'{}/model.pkl'.format('other/%s' % 'x')",
    ],
    ids=["join", "path", "plus", "f-string", "format"],
)
def test_a_path_with_a_template_not_read_is_not_followed(
    monkeypatch: pytest.MonkeyPatch, path: str, cap: int
) -> None:
    """Its start is not the unknown start of a path that may be the model's."""
    script = f"import os\nfrom pathlib import Path\nopen({path}, 'wb')\n"
    model = ("ep/models/model.pkl",)
    monkeypatch.setattr(_usage_match, "MAX_TEMPLATE_CHARS", cap)
    assert accesses(script, paths=model) == frozenset()
    known = script.replace("/elsewhere", "ep").replace("other", "ep")
    known = known.replace("'x'", "'models'")
    wanted = {UsageAccess.WRITE} if cap == 1024 else set()
    assert accesses(known, paths=model) == wanted


@pytest.mark.parametrize("lines", [200, 270], ids=["under", "over"])
def test_a_script_over_the_template_cap_is_said(
    caplog: pytest.LogCaptureFixture, lines: int
) -> None:
    """A path that is no template is followed still. Of templates as deep, the last
    is read first, so that of the ``wb`` is one of those left."""
    meta = AiModelMetadata(format_info=AiModelFormatInfo(AiModelFormat.ONNX))
    meta.format_info.file_name = "m.onnx"
    joined = "".join(f"print((A + '{n}') % 1)\n" for n in range(lines))
    script = (
        f"A = '{'%d/' * 1300}'\nopen('%s.onnx' % 'm', 'wb')\nopen('m.onnx')\n{joined}"
    )
    source = UsageSource("a.py", "src/a.py", lambda: io.BytesIO(script.encode()))
    with caplog.at_level(logging.WARNING, logger="pitloom.extract.scanner"):
        attach_usage_references([meta], [source])
    line = (
        "FILE=src/a.py: larger than the 1048576-character usage-scan-template cap; "
        "the rest of its path templates not read"
    )
    access, said = (
        (UsageAccess.READ, [("over-cap", line)])
        if lines == 270
        else (UsageAccess.READ_WRITE, [])
    )
    assert meta.usage_files == [ModelUsage("a.py", access)]
    assert coded(caplog) == said
