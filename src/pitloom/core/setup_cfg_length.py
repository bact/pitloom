# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read a ``setup.cfg`` whose ``%(name)s`` references are followed only so far.

:class:`configparser.BasicInterpolation` puts the value of the key named in
the place of each reference, up to ten levels deep, so a short file can stand
for a text no memory holds. :class:`SetupCfgParser` follows them as it does,
with its errors, and stops at a cap: that value is not known
(:class:`OverlongValueError`), and no other value depends on what became of it.

Before any reader parses the text, :func:`long_space_cap` bounds its long runs
of white space: the time Python 3.10's ``configparser`` takes on a line grows
with the square of such a run.

See also: :mod:`pitloom.extract.project.setuptools_cfg` and
:mod:`pitloom.core._models_wheel_setuptools_clone` (the readers).
"""

from __future__ import annotations

import configparser
import logging
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Final, Literal

from pitloom.core.directive_files import cfg_files, refuse_large
from pitloom.core.discovery_limit import NOT_READ, FileListNotReadError
from pitloom.core.project_file import read_project_text, refuse_file_list
from pitloom.messages import CodedValueError
from pitloom.messages.files import DISCOVERY_USE, OVER_CAP, Cap, warn_over_cap

__all__ = [
    "FILE_CHARACTERS",
    "VALUE_CHARACTERS",
    "OverlongValueError",
    "SetupCfgParser",
    "Share",
    "check_value",
    "long_space_cap",
    "make_value",
    "refuse_overlong_values",
    "value_in_cap",
]

#: The most characters that references may put into one value.
VALUE_CHARACTERS: Final = 65_536
#: The most that they may put into the values of one :data:`Share` of a file:
#: thousands of its keys may each refer to one long value.
FILE_CHARACTERS: Final = 16 * VALUE_CHARACTERS


#: The squared lengths of a file's long runs of white space may add up to no
#: more than this, squared: the time to parse a line grows with the square of
#: such a run.
SPACE_CHARACTERS: Final = 16_384
#: A run that is long: shorter ones cost time in proportion to the file.
_LONG_RUN: Final = 64
#: A run of white space within a line.
_SPACES: Final = re.compile(r"[^\S\n]+")


#: What a value is read for: the options of ``[metadata]`` and ``[options]``,
#: the settings of ``[tool:pitloom]``, the keys of a section that takes any
#: (extras, patterns), or only to check its ``%``. Each may have as much, so the
#: keys of one take nothing from another.
Share = Literal["options", "settings", "any key", "check"]

#: The two caps as an ``over-cap`` line names them.
_VALUE_CAP: Final = Cap(VALUE_CHARACTERS, "character", "setup-cfg-interpolation")
_FILE_CAP: Final = Cap(FILE_CHARACTERS, "character", "setup-cfg-interpolation-total")


_SPACE_CAP: Final = Cap(SPACE_CHARACTERS, "character", "setup-cfg-white-space")


class OverlongValueError(Exception):
    """The references of a value put in more than *cap* allows."""

    cap: Cap = _VALUE_CAP


# It only holds what is made.
# pylint: disable-next=too-few-public-methods
class _Made:
    """What the names of one section stand for, each made once: ``(name,
    depth)`` -> its text, or for one that went over a cap the most that was left
    for it."""

    def __init__(self, section: Any) -> None:
        self.section = section
        self.texts: dict[tuple[str, int], str] = {}
        self.too_long: dict[tuple[str, int], int] = {}


# One call makes one text.
# pylint: disable-next=too-few-public-methods
class _Expansion:
    """The text of one value of *parser*, made of at most *left* characters put
    in for its references, which *defaults* holds the values of. *made* keeps
    what a name stands for, so no text is followed twice."""

    def __init__(
        self, parser: Any, defaults: Mapping[str, str], left: int, made: _Made
    ) -> None:
        self.parser = parser
        self.defaults = defaults
        self.left = left
        self.made = made
        #: The text ``configparser`` fails on, from where it does; ``""`` when it
        #: is that references nest too deep.
        self.bad: str | None = None

    def put_in(self, text: str, depth: int = 1) -> str | None:
        """*text*, its references followed, or ``None`` when ``configparser``
        fails on it.

        Raises:
            OverlongValueError: They put in more than is left.
        """
        parts: list[str] = []
        start = 0
        while (at := text.find("%", start)) >= 0:
            self._add(parts, text[start:at], depth)
            if text.startswith("%%", at):
                self._add(parts, "%", depth)
                start = at + 2
                continue
            end = text.find(")", at) if text.startswith("%(", at) else -1
            named = None
            if end >= 0 and text.startswith(")s", end):
                named = self._value_of(text[at + 2 : end], depth)
            if named is None:
                if self.bad is None:  # not of a value it refers to
                    self.bad = text[at:]
                return None
            parts.append(named)
            start = end + 2
        self._add(parts, text[start:], depth)
        return "".join(parts)

    def _add(self, parts: list[str], text: str, depth: int) -> None:
        """Add *text* to *parts*; it counts unless it is the value's own."""
        if depth > 1:
            self._spend(len(text))
        parts.append(text)

    def _spend(self, count: int) -> None:
        self.left -= count
        if self.left < 0:
            raise OverlongValueError

    def _value_of(self, name: str, depth: int) -> str | None:
        name = self.parser.optionxform(name)
        named = self.defaults.get(name)
        if named is None:
            return None
        place = (name, depth)
        text = self.made.texts.get(place) if "%" in named else named
        if text is not None:
            self._spend(len(text))
            return text
        if depth == configparser.MAX_INTERPOLATION_DEPTH:
            self.bad = ""
            return None
        left = self.left
        if left <= self.made.too_long.get(place, -1):
            raise OverlongValueError
        try:
            text = self.put_in(named, depth + 1)
        except OverlongValueError:
            self.made.too_long[place] = left
            raise
        if text is not None:
            self.made.texts[place] = text
        return text


class _CappedInterpolation(configparser.BasicInterpolation):
    """``BasicInterpolation`` in time linear in the values as written and what
    is put in, which is what it counts."""

    def __init__(self) -> None:
        super().__init__()
        self.left_in_file = FILE_CHARACTERS
        self._made = _Made(None)

    # The names and the order of the base class.
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def before_get(
        self,
        parser: Any,  # typeshed has a mapping here, which has no get(raw=...)
        section: Any,
        option: str,
        value: str,
        defaults: Mapping[str, str],
    ) -> str:
        if self._made.section != section:  # the names stand for others there
            self._made = _Made(section)
        allowed, cap = VALUE_CHARACTERS, _VALUE_CAP
        if self.left_in_file < allowed:
            allowed, cap = self.left_in_file, _FILE_CAP
        expansion = _Expansion(parser, defaults, allowed, self._made)
        try:
            made = expansion.put_in(value)
        except OverlongValueError as exc:
            exc.cap = cap
            raise
        finally:
            self.left_in_file -= allowed - max(expansion.left, 0)
        if made is not None:
            return made
        # It raises its own error at once: of what is wrong there, or of a name
        # that stands for itself, which nests too deep.
        bad = expansion.bad
        if not bad:
            bad, defaults = "%(x)s", {"x": "%(x)s"}
        return super().before_get(parser, section, option, bad, defaults)


def long_space_cap(text: str) -> Cap | None:
    """The cap that the white space of *text*, a ``setup.cfg``, is over, or
    ``None``: a reader parses it only then."""
    runs = (len(run) for run in _SPACES.findall(text))
    cost = sum(length * length for length in runs if length >= _LONG_RUN)
    return _SPACE_CAP if cost > SPACE_CHARACTERS**2 else None


class SetupCfgParser(configparser.ConfigParser):
    """A ``ConfigParser`` that raises :class:`OverlongValueError` for a value
    over a cap. With *raw* it follows no reference: each value is as written.

    :func:`value_in_cap` reads a value from it, and :func:`check_value` one that
    nothing uses."""

    def __init__(self, *, raw: bool = False) -> None:
        self.capped = _CappedInterpolation()
        super().__init__(interpolation=None if raw else self.capped)
        #: What is left of each share that a value was read for.
        self.left: dict[Share, int] = {}
        #: The values made, each once: a second reading spends none of the cap.
        self.made: dict[tuple[str, str], str] = {}
        #: Those that are over a cap, with that cap.
        self.too_long: dict[tuple[str, str], Cap] = {}
        #: Of these each that was asked for, in that order.
        self.overlong: dict[tuple[str, str], Cap] = {}


def _get(cfg: SetupCfgParser, section: str, key: str, share: Share) -> str:
    cfg.capped.left_in_file = cfg.left.get(share, FILE_CHARACTERS)
    try:
        return cfg.get(section, key)
    finally:
        cfg.left[share] = cfg.capped.left_in_file


def value_in_cap(
    cfg: SetupCfgParser, section: str, key: str, share: Share = "options"
) -> str | None:
    """The value of *key*, or ``None`` when it is over a cap: a loss, which *cfg*
    then keeps."""
    place = (section, key)
    make_value(cfg, section, key, share)
    if place in cfg.too_long:
        cfg.overlong[place] = cfg.too_long[place]
    return cfg.made.get(place)


def make_value(
    cfg: SetupCfgParser, section: str, key: str, share: Share = "options"
) -> None:
    """Make the value of *key* that :func:`value_in_cap` may ask for, so a bad
    ``%`` in it is found in its turn: once, whichever is called first."""
    place = (section, key)
    if place not in cfg.made and place not in cfg.too_long:
        try:
            cfg.made[place] = _get(cfg, section, key, share)
        except OverlongValueError as exc:
            cfg.too_long[place] = exc.cap


def check_value(cfg: SetupCfgParser, section: str, key: str) -> str | None:
    """Raise what ``configparser`` does on a bad ``%`` in *key*, whose value
    nothing uses; ``None`` for one over a cap, no loss, which *cfg* does not
    keep."""
    try:
        return _get(cfg, section, key, "check")
    except OverlongValueError:
        return None


def refuse_overlong_values(log: logging.Logger, path: Path) -> None:
    """Before setuptools reads the ``setup.cfg`` at *path*: it parses it, then
    makes the value of every option of every section, and holds them all.

    Raises:
        pitloom.core.discovery_limit.FileListNotReadError: The file, its
            text, a value or the files it reads values from
            (:func:`~pitloom.core.directive_files.refuse_large`) are over a cap,
            as an ``over-cap`` ``WARNING:`` said.
    """
    cfg = SetupCfgParser()
    cfg.optionxform = str  # type: ignore[assignment,method-assign]  # as it does
    try:
        text = read_project_text(path, use=DISCOVERY_USE)
    except (OSError, UnicodeDecodeError):
        return  # setuptools says it
    except CodedValueError:  # over its cap
        refuse_file_list(path)
    if (cap := long_space_cap(text)) is not None:
        warn_over_cap(log, cap, str(path), NOT_READ)
        raise FileListNotReadError(cap.note, pitloom_code=OVER_CAP.code)
    try:
        cfg.read_string(text, source=str(path))
        # In the order it reads them in.
        values = [cfg.get(one, key) for one in cfg.sections() for key in cfg[one]]
    except configparser.Error:
        return  # setuptools says it
    except OverlongValueError as exc:
        warn_over_cap(log, exc.cap, str(path), NOT_READ)
        raise FileListNotReadError(exc.cap.note, pitloom_code=OVER_CAP.code) from None
    refuse_large(log, path, (name for value in values for name in cfg_files(value)))
