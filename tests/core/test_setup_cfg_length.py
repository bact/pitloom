# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The caps on what the references of a ``setup.cfg`` put into its values."""

from __future__ import annotations

import configparser
import contextlib
import logging
import re
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core import setup_cfg_length
from pitloom.core._models_wheel import get_wheel_files
from pitloom.core.discovery_limit import FileListNotReadError
from pitloom.core.setup_cfg_length import (
    FILE_CHARACTERS,
    VALUE_CHARACTERS,
    SetupCfgParser,
    value_in_cap,
)
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.extract.project._setup_cfg_keys import interpolated_keys
from pitloom.extract.project.setuptools_cfg import (
    read_setup_cfg_options,
    setup_cfg_pitloom_config,
)
from pitloom.logging_config import CODE_ATTR
from tests._linear_time import assert_linear_time

_CHAIN = (
    "".join(f"x{n} = " + f"%(x{n + 1})s" * 20 + "\n" for n in range(8)) + "x8 = a\n"
)


def _read(cfg: configparser.ConfigParser, key: str) -> str:
    """The value, or the class and text of the error."""
    try:
        return cfg.get("s", key)
    except configparser.InterpolationError as exc:
        return f"{type(exc).__name__}: {exc} {exc.args}"


def _links(count: int) -> str:
    return "".join(f"x{n} = %(x{n + 1})s\n" for n in range(count))


@pytest.mark.parametrize(
    "text",
    [
        "v = a%(B)s%%c%(D)s%%\nb = <%(d)s>\n",
        "v = %(d)s\nd = own %%\n",
        "v = a %(gone)s\n",
        "v = %(b)s\nb = %(gone)s\n",
        "v = 50% more\n",
        "v = %(d)s 50%\n",
        "v = %()s\n",
        "v = %(d)x)s\n",
        "v = %(d %(d)s\n",
        "v = %(d\n  )s\n",
        "v = %(v)s\n",
        "v = %(x0)s\n" + _links(9) + "x9 = %%\n",
        "v = %(x0)s\n" + _links(8) + "x8 = %%\n",
        "v = %(x0)s\n" + _links(9) + "x9 = plain\n",
        "v =\n",
    ],
)
def test_a_value_is_what_configparser_makes_it(text: str) -> None:
    text = f"[DEFAULT]\nd = shared\n[s]\n{text}"
    plain, capped = configparser.ConfigParser(), SetupCfgParser()
    for cfg in (plain, capped):
        cfg.read_string(text)
    keys = plain.options("s")
    assert "v" in keys
    assert [_read(capped, key) for key in keys] == [_read(plain, key) for key in keys]


def _in_cap(text: str) -> tuple[list[str], SetupCfgParser]:
    """The keys of ``[s]`` whose value is read, in order."""
    cfg = SetupCfgParser()
    cfg.read_string(text)
    keys = [key for key, _ in cfg.items("s", raw=True)]
    return [key for key in keys if value_in_cap(cfg, "s", key) is not None], cfg


@pytest.mark.parametrize(("extra", "over"), [(0, False), (1, True)], ids=["at", "over"])
def test_the_cap_is_on_what_the_references_put_in(extra: int, over: bool) -> None:
    half = "a" * (VALUE_CHARACTERS // 2)
    long = "c" * (VALUE_CHARACTERS + 1)
    text = f"[s]\nhalf = {half}{'b' * extra}\nv = {long}%(half)s%(HALF)s\n"
    read, cfg = _in_cap(text)
    assert ("v" not in read) is over
    assert list(cfg.overlong) == ([("s", "v")] if over else [])


@pytest.mark.parametrize(
    ("text", "made"),
    [
        (f"d = {'%%' * 60_000}\nv = %(d)s\n", "%" * 60_000),
        (f"e =\nd = {'%(e)s' * 20_000}\nv = %(d)sa\n", "a"),
        (f"{'n' * 70_000} = b\nd = %({'n' * 70_000})s\nv = %(d)s%(d)s\n", "bb"),
    ],
    ids=["escapes", "to-nothing", "long-name"],
)
def test_the_cap_is_on_the_text_made_not_as_written(text: str, made: str) -> None:
    cfg = SetupCfgParser()
    cfg.read_string(f"[s]\n{text}")
    assert value_in_cap(cfg, "s", "v") == made


def test_a_value_over_the_cap_fails_no_other() -> None:
    """Its own part of it is read, and so is what refers to what it holds."""
    text = (
        f"[s]\nb = %(a)s\na = %(c)s\nc = {'x' * 40_000}\n"
        "over = %(c)s%(c)s\nrefers = %(over)s\nafter = %(a)s\n"
    )
    read, cfg = _in_cap(text)
    assert read == ["b", "a", "c", "after"]
    assert list(cfg.overlong) == [("s", "over"), ("s", "refers")]


def test_the_values_of_a_file_share_a_cap() -> None:
    """It is spent by the references of each read, those of one over the cap
    too; a value that has none needs none of it."""
    keys = "".join(f"k{n} = %(long)s\n" for n in range(40))
    long = "x" * (VALUE_CHARACTERS - 1)
    read, _ = _in_cap(f"[s]\nlong = {long}\n{keys}plain = 100%%\n")
    fits = FILE_CHARACTERS // VALUE_CHARACTERS
    assert read == ["long", *(f"k{n}" for n in range(fits)), "plain"]


#: ``[metadata]`` and ``[tool:pitloom]`` of a file of about *n* characters.
_GROWING: dict[str, Callable[[int], str]] = {
    "no-parenthesis": lambda n: "d = " + "%(" * (n // 2),
    "one-at-the-end": lambda n: "d = " + "%(a" * (n // 3) + ")x",
    "one-long-name": lambda n: "d = %(" + "a" * n + ")s",
    "escapes": lambda n: "d = " + "%%" * (n // 2),
    "to-nothing": lambda n: "e =\nd = " + "%(e)s" * (n // 5),
    "to-a-text-to-nothing": lambda n: (
        f"e =\nt = {'%(e)s' * (n // 10)}\n"
        + "".join(f"r{i} = {'%(t)s' * 4}\n" for i in range(n // 60))
    ),
    "over-after-nothing": lambda n: (
        f"e =\nl = {'x' * 40_000}\nt = {'%(e)s' * (n // 10)}%(l)s%(l)s\n"
        + "".join(f"r{i} = %(t)s\n" for i in range(n // 28))
    ),
    "to-a-long-name": lambda n: (
        f"t = %({'e' * (n // 3)})s\nv = {'%(t)s' * (n // 15)}\n"
        f"[DEFAULT]\n{'e' * (n // 3)} =\n"
    ),
    "levels-to-nothing": lambda n: (
        "".join(f"x{i} = {f'%(x{i + 1})s' * (n // 70)}\n" for i in range(8))
        + "x8 =\nv = %(x0)s%(gone)s\n"
    ),
    "to-itself": lambda n: "d = " + "%(d)s" * (n // 5),
    "to-one-long-value": lambda n: (
        f"l = {'x' * (n // 2)}\n" + "".join(f"r{i} = %(l)s\n" for i in range(n // 28))
    ),
    "links": lambda n: "".join(f"x{i} = %(x{i + 1})s\n" for i in range(n // 20)),
    "sections": lambda n: "".join(
        f"[tool:pitloom.x{i}]\na = 1\n" for i in range(n // 26)
    ),
}


@pytest.mark.parametrize("shape", _GROWING)
@pytest.mark.parametrize(
    "section", ["metadata", "options.extras_require", "tool:pitloom"]
)
def test_a_file_is_read_in_linear_time(
    tmp_path: Path, shape: str, section: str
) -> None:
    """From a directory and from an archive's member, whatever it holds."""
    named = "[metadata]\nname = p\nversion = 1\n"
    start = named if section == "metadata" else f"{named}[{section}]\n"

    def read(text: str) -> None:
        (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
        for reads in (
            lambda: read_setup_cfg_options(tmp_path),
            lambda: setup_cfg_pitloom_config(text, "sdist/setup.cfg"),
        ):
            with contextlib.suppress(ValueError):  # a bad "%"
                reads()

    assert_linear_time(read, lambda n: start + _GROWING[shape](n) + "\n", 40_000)


def test_an_overlong_option_is_as_one_not_stated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = (
        "[DEFAULT]\n" + _CHAIN + "[metadata]\nname = p\nversion = 1.%(name)s2\n"
        "description = %(x0)s\n[options]\ninstall_requires = %(x0)s\n"
        "[options.extras_require]\nall = %(x0)s\nfew = q\n"
        "[tool:pitloom]\ncreator-name = %(x0)s\n"
    )
    (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
    started = time.monotonic()
    options, config = read_setup_cfg_options(tmp_path)
    assert time.monotonic() - started < 20
    assert options["version"].value == "1.p2"
    assert "description" not in options and "install_requires" not in options
    extras = options["extras_require"].value
    assert "few" in extras and "all" not in extras
    assert not config.creators
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "over-cap"
    assert "more held as not stated" in caplog.text


def test_an_archive_members_settings_have_the_bound_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = f"[metadata]\nname = p\n[tool:pitloom]\n{_CHAIN}creator-name = %(x0)s\n"
    config = setup_cfg_pitloom_config(text, "sdist/setup.cfg")
    assert not config.creators
    assert "FILE=sdist/setup.cfg: larger than the 65536-character" in caplog.text


@pytest.mark.parametrize("over", [True, False], ids=["over", "ordinary"])
def test_setuptools_never_makes_an_overlong_value(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, over: bool
) -> None:
    """It makes every section's values, those of another tool too."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_bytes(b"")
    # Two spellings of one key: two keys, as setuptools reads them.
    chain = f"{_CHAIN}K = 1\nk = 2\n" if over else "x0 = %(x1)s\nx1 = a\n"
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = p\n[options]\npackages = pkg\n[flake8]\n{chain}",
        encoding="utf-8",
    )
    unseen = UnseenPayload()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        _merkle, files, cleanup = get_wheel_files(tmp_path, unseen=unseen)
    cleanup()
    assert bool(files) is not over
    if over:
        assert unseen.not_listed == ("setup cfg interpolation, character limit 65536")
        assert [getattr(r, CODE_ATTR) for r in caplog.records] == ["over-cap"]


def test_a_value_is_made_once() -> None:
    """So reading it again takes none of what the file may have."""
    cfg = SetupCfgParser()
    long = "x" * (VALUE_CHARACTERS - 1)
    cfg.read_string(f"[s]\nlong = {long}\nv = %(long)s\n")
    for _ in range(2 * FILE_CHARACTERS // VALUE_CHARACTERS):
        assert value_in_cap(cfg, "s", "v") == long
    assert not cfg.overlong


@pytest.mark.parametrize(
    "keys",
    [["over"] * 40, [f"k{n}" for n in range(40)]],
    ids=["itself", "references"],
)
def test_a_value_over_the_cap_is_followed_once(keys: list[str]) -> None:
    """However often it is asked for, or other values refer to it."""
    cfg = SetupCfgParser()
    cfg.read_string(
        f"[s]\nlong = {'x' * 40_000}\nover = %(long)s%(long)s\nlast = %(long)s\n"
        + "".join(f"k{n} = %(over)s\n" for n in range(40))
    )
    assert [value_in_cap(cfg, "s", key) for key in keys] == [None] * len(keys)
    assert value_in_cap(cfg, "s", "last") is not None


def test_a_name_stands_for_another_text_in_each_section() -> None:
    text = "".join(f"[{s}]\nm = {s}\nn = %(m)s\nv = %(n)s\n" for s in "ab")
    cfg = SetupCfgParser()
    cfg.read_string(text)
    assert [value_in_cap(cfg, section, "v") for section in "ab"] == ["a", "b"]


_OVER = f"l = {'x' * 40_000}\ndescription = %(l)s%(l)s\nsummary = short\n"


def test_no_other_spelling_stands_for_a_value_over_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``summary`` is setuptools' older name of ``description``, which wins."""
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = p\n{_OVER}home-page = https://example.org\n",
        encoding="utf-8",
    )
    options, _config = read_setup_cfg_options(tmp_path)
    assert "description" not in options
    assert options["url"].value == "https://example.org"
    [record] = caplog.records
    assert "[metadata] description held as not stated" in record.getMessage()


def test_a_reading_as_written_follows_no_reference(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The dynamic fields of a ``[project]`` table: a ``%`` is not read."""
    (tmp_path / "setup.cfg").write_text(f"[metadata]\n{_OVER}", encoding="utf-8")
    options, _config = read_setup_cfg_options(
        tmp_path, read_config=False, raw=True, wanted={"description"}
    )
    assert not options
    assert [getattr(r, CODE_ATTR) for r in caplog.records] == ["metadata-invalid"]


#: More keys than the cap on a file has room for, each of one long value.
_LONG = f"long = {'x' * (VALUE_CHARACTERS - 1)}\n"
_MANY = _LONG + "".join(f"k{n} = %(long)s\n" for n in range(20))
_NAMED = "n = demo\nname = %(n)s\nversion = 1.%(n)s\ndescription = %(long)s\n"


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    return [getattr(record, CODE_ATTR) for record in caplog.records]


@pytest.mark.parametrize("where", ["[metadata]\n", "[DEFAULT]\n"])
def test_a_key_nothing_uses_takes_none_of_the_files_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, where: str
) -> None:
    """Nor is one a loss that a line would say."""
    metadata = "[metadata]\n" if where == "[DEFAULT]\n" else ""
    text = (
        f"{where}{_MANY}{metadata}{_NAMED}[options]\ninstall_requires = q\n"
        "[tool:pitloom]\ncreator-name = %(creator-email)s\ncreator-email = a@b.c\n"
    )
    (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
    options, config = read_setup_cfg_options(tmp_path)
    assert options["name"].value == "demo"
    assert options["version"].value == "1.demo"
    assert len(options["description"].value) == VALUE_CHARACTERS - 1
    for creators in (config.creators, setup_cfg_pitloom_config(text).creators):
        assert [creator.name for creator in creators] == ["a@b.c"]
    assert "over-cap" not in _codes(caplog)


@pytest.mark.parametrize(
    "text",
    [
        f"[DEFAULT]\n{_MANY}[options.extras_require]\ndev = q\n[tool:pitloom]\n",
        f"[options.extras_require]\n{_MANY}[tool:pitloom]\n",
        f"[tool:pitloom:content-type:override]\n{_MANY}[tool:pitloom]\n",
        f"[tool:pitloom]\n{_MANY}",
    ],
    ids=["shared", "extras", "patterns", "unknown"],
)
def test_no_other_key_takes_what_a_setting_may_have(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: str
) -> None:
    """A key that Pitloom only warns of is named still, and is no loss."""
    text = f"[metadata]\nname = p\n{text}org = Ann\ncreator-name = %(org)s\n"
    text += "no-creation-tool = %(yes)s\nyes = true\n"
    (tmp_path / "setup.cfg").write_text(text, encoding="utf-8")
    with contextlib.suppress(ValueError):  # of the patterns, once all is read
        for config in (
            read_setup_cfg_options(tmp_path)[1],
            setup_cfg_pitloom_config(text),
        ):
            assert [creator.name for creator in config.creators] == ["Ann"]
            assert config.tools == []
    assert "[tool:pitloom]: unknown key org" in caplog.text
    assert "[tool:pitloom] " not in caplog.text


def test_a_pattern_over_the_cap_is_held_as_not_stated(
    caplog: pytest.LogCaptureFixture,
) -> None:
    config = setup_cfg_pitloom_config(
        "[metadata]\nname = p\n[tool:pitloom:content-type]\nenabled = true\n"
        f"[tool:pitloom:content-type:override]\nl = {'x' * 40_000}/y\n"
        "*.a = %(l)s%(l)s\n*.b = text/x-b\n",
        "setup.cfg",
    )
    assert [o.pattern for o in config.content_type.overrides] == ["l", "*.b"]
    assert "[tool:pitloom:content-type:override] *.a held as not" in caplog.text


def test_an_option_another_spelling_states_is_no_loss(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``summary`` comes first, and has a value, so ``description`` is not used."""
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = p\nl = {'x' * 40_000}\nsummary = short\n"
        "description = %(l)s%(l)s\n",
        encoding="utf-8",
    )
    options, _config = read_setup_cfg_options(tmp_path)
    assert options["description"].value == "short"
    assert not caplog.records


def test_a_value_is_said_of_the_section_it_was_read_for(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The version that ``[metadata]`` has from ``[DEFAULT]`` is read; the extra
    of that name is not."""
    (tmp_path / "setup.cfg").write_text(
        "[DEFAULT]\nv = 1.0\nversion = %(v)s%(v)s\n[metadata]\nname = p\n"
        f"[options.extras_require]\nv = {'x' * 40_000}\n",
        encoding="utf-8",
    )
    options, _config = read_setup_cfg_options(tmp_path)
    assert options["version"].value == "1.01.0"
    [record] = caplog.records
    assert "; [options.extras_require] version (of [DEFAULT]) held as not" in (
        record.getMessage()
    )


def test_a_bad_reference_fails_in_the_order_written(tmp_path: Path) -> None:
    """In a key nothing uses too, past what those may take."""
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\n{_MANY}bad = 5%\nname = %(gone)s\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"\[metadata\] bad: "):
        read_setup_cfg_options(tmp_path)


def test_the_cap_of_a_file_has_room_for_every_option() -> None:
    """So no other leaves none for the name or the version."""
    cfg = SetupCfgParser(raw=True)
    keys = "name version summary description long_description license classifiers "
    keys += "keywords author author_email url project_urls install_requires "
    keys += "python_requires"
    body = "".join(f"{key} = 1\n" for key in keys.split())
    cfg.read_string(f"[metadata]\n{body}[options]\n{body}")
    read = [k for s in cfg.sections() for k in interpolated_keys(cfg, s, None)]
    assert sorted(read) == sorted(keys.split())
    assert len(read) * VALUE_CHARACTERS <= FILE_CHARACTERS


def test_a_line_names_the_cap_that_was_reached(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """That of one value, or that of the whole file; and an extra as written,
    in the section that states it."""
    extras = "".join(f"Extra{n} = %(long)s\n" for n in range(18))
    (tmp_path / "setup.cfg").write_text(
        f"[metadata]\nname = p\n[options.extras_require]\n{_LONG}"
        f"Bad = %(long)s%(long)s\n{extras}",
        encoding="utf-8",
    )
    read_setup_cfg_options(tmp_path)
    of_value, of_file = [record.getMessage() for record in caplog.records]
    assert "larger than the 65536-character setup-cfg-interpolation cap" in of_value
    assert "[options.extras_require] Bad held as not stated" in of_value
    assert f"the {FILE_CHARACTERS}-character setup-cfg-interpolation-total" in of_file
    assert "[options.extras_require] Extra15 and 2 more held as not" in of_file


@pytest.mark.parametrize("less", [0, 1], ids=["as-much", "less"])
def test_the_cap_of_the_file_is_named_where_it_leaves_less(less: int) -> None:
    cfg = SetupCfgParser()
    half = "x" * (VALUE_CHARACTERS // 2 + 1)
    cfg.read_string(f"[s]\nhalf = {half}\nv = %(half)s%(half)s\n")
    cfg.left["options"] = VALUE_CHARACTERS - less
    assert value_in_cap(cfg, "s", "v") is None
    assert ("-total cap" in cfg.overlong["s", "v"].reason) is bool(less)


def test_the_guard_of_setuptools_names_the_cap_reached(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "setup.cfg"
    path.write_text(f"[flake8]\n{_MANY}", encoding="utf-8")
    log = logging.getLogger("pitloom")
    with pytest.raises(FileListNotReadError) as caught:
        setup_cfg_length.refuse_overlong_values(log, path)
    total = "setup-cfg-interpolation-total"
    assert f"larger than the {FILE_CHARACTERS}-character {total} cap" in caplog.text
    assert total.replace("-", " ") in str(caught.value)


def test_only_the_capped_parser_follows_references() -> None:
    """Any other reader of a ``setup.cfg`` turns interpolation off."""
    package = Path(setup_cfg_length.__file__).parents[1]
    made = {
        call
        for path in package.rglob("*.py")
        for call in re.findall(
            r"\bConfigParser\([^)]*\)", path.read_text(encoding="utf-8")
        )
    }
    assert made == {"ConfigParser(interpolation=None)"}
