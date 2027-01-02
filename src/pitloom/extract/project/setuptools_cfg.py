# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Extractor for Python project metadata and Pitloom config from setup.cfg.

See also: :mod:`pitloom.extract.project.setuptools_py` (AST parsing for setup.py),
:mod:`pitloom.extract.project._setup_cfg_keys` (which key states an option),
:mod:`pitloom.extract.project._setup_cfg_options` (their values),
:mod:`pitloom.extract.project._setup_cfg_directives` (``file:``/``attr:``),
:mod:`pitloom.extract.project._requirements_files` (``file:`` requirements)
and :mod:`pitloom.extract.project.setuptools` (facade).
"""

from __future__ import annotations

import configparser
from collections.abc import Collection
from pathlib import Path
from typing import Any

from pitloom.core.config import (
    _MOVED_CREATION_KEYS,
    KNOWN_KEYS,
    PitloomConfig,
    parse_pitloom_config,
)
from pitloom.core.credential_policy import ACCEPT_KEY
from pitloom.core.project import ProjectMetadata
from pitloom.core.project_file import read_project_text
from pitloom.core.setup_cfg_length import (
    SetupCfgParser,
    check_value,
    long_space_cap,
    make_value,
    value_in_cap,
)
from pitloom.extract.project._setup_cfg_keys import (
    cfg_section_options,
    interpolated_keys,
)
from pitloom.extract.project._setup_cfg_options import section_options
from pitloom.extract.project._setup_cfg_requirements import extras_option
from pitloom.extract.project._setup_cfg_values import (
    coerce_cfg_value,
    parse_sub_section,
    split_cfg_list,
)
from pitloom.extract.project._setuptools_build import build_setuptools_metadata
from pitloom.extract.project._setuptools_options import (
    SetupOptions,
    option_value,
    overlong_mark,
    overlong_options,
)
from pitloom.extract.project.setup_cfg_interpolation import (
    interpolation_problem,
    say_overlong,
    section_declares_key,
)
from pitloom.messages import CodedValueError
from pitloom.messages.config import (
    CONFIG_MALFORMED,
    INI_FILE_LINE,
    INI_LINE,
    INTERPOLATION_FILE_LINE,
    INTERPOLATION_LINE,
)
from pitloom.messages.files import (
    NAME_LINE,
    OVER_CAP,
    SOURCE_LINE,
    file_unreadable_error,
)
from pitloom.messages.metadata import (
    METADATA_USE,
    PROJECT_NAME_MISSING,
    SETUP_CFG_NAME_LINE,
)
from pitloom.messages.targets import input_not_found, is_input_file


class _NoProjectNameError(CodedValueError):
    """``setup.cfg`` has no project name, read alone
    (``project-name-missing``)."""


def _keys(cfg: SetupCfgParser, section: str) -> list[str]:
    """The keys of *section*, if there is one, those of ``[DEFAULT]`` first."""
    if not cfg.has_section(section):
        return []
    return [key for key, _ in cfg.items(section, raw=True)]


#: ``setup.cfg`` spellings of Pitloom keys, folded into others on reading,
#: by the section that reads them.
_CREATION_CFG_KEYS = frozenset(
    {"tool"}
    | {f"creator{sep}{part}" for sep in "-_" for part in ("name", "type", "email")}
)
_CFG_ONLY_KEYS: dict[str, frozenset[str]] = {
    "": _CREATION_CFG_KEYS | {"fragments"},
    "creation": _CREATION_CFG_KEYS,
}
#: Those that a section reads only when it declares them itself.
_NO_TOOL_KEYS = ("no-creation-tool", "no_creation_tool")
_OWN_CFG_KEYS: dict[str, frozenset[str]] = {
    "": frozenset(_NO_TOOL_KEYS),
    "creation": frozenset({"creation-tool", "creation_tool"}),
}


def _pitloom_section(cfg: SetupCfgParser, section: str) -> dict[str, str]:
    """A ``[tool:pitloom...]`` section's items. A ``[DEFAULT]`` key (merged
    in by ``configparser``, e.g. for ``%(here)s``) is kept only when the
    section reads it, so it never warns as unknown."""
    table = section.removeprefix("tool:pitloom").removeprefix(":")
    takes = KNOWN_KEYS.get(table, frozenset()) | _CFG_ONLY_KEYS.get(table, frozenset())
    own = _own_keys(cfg, section)
    read = takes | (own & _OWN_CFG_KEYS.get(table, frozenset()))
    values: dict[str, str] = {}
    for key in _keys(cfg, section):
        if key in read:
            value = value_in_cap(cfg, section, key, "settings")
        else:
            value = check_value(cfg, section, key)
            # It is named as unknown, or as moved, whatever its value.
            value = (value or "") if key in own else None
        if value is not None:
            values[key] = value
    return values


def _own_keys(cfg: SetupCfgParser, section: str) -> frozenset[str]:
    """The keys that *section*, if there is one, declares itself."""
    keys = _keys(cfg, section)
    return frozenset(key for key in keys if section_declares_key(cfg, section, key))


def _own_items(cfg: SetupCfgParser, section: str) -> dict[str, str]:
    """The items that *section*, whose keys are any, declares itself, less one
    whose value is over a cap."""
    values: dict[str, str] = {}
    own = _own_keys(cfg, section)
    for key in _keys(cfg, section):
        if key not in own:
            check_value(cfg, section, key)
        elif (value := value_in_cap(cfg, section, key, "any key")) is not None:
            values[key] = value
    return values


def _make_values(
    cfg: SetupCfgParser, section: str, wanted: Collection[str] | None
) -> None:
    """Make every value of ``[metadata]`` or ``[options]``, *section*, in order:
    a bad ``%`` in any fails, as in setuptools."""
    used = interpolated_keys(cfg, section, wanted)
    for key in _keys(cfg, section):
        (make_value if key in used else check_value)(cfg, section, key)


def read_setup_cfg_options(
    project_dir: Path,
    *,
    read_config: bool = True,
    raw: bool = False,
    wanted: Collection[str] | None = None,
) -> tuple[SetupOptions, PitloomConfig]:
    """The setuptools options ``setup.cfg``'s ``[metadata]`` and
    ``[options]`` state, ``name`` not required, and its ``[tool:pitloom]``
    settings -- parsed only when ``[metadata]`` names the project and
    *read_config* is set, else the defaults, so an unused or replaced one
    cannot fail the read.

    Only the options *wanted*, when given. An option in an older spelling
    (``author-email``, ``home-page``), and with *raw* each one, is read as
    written: not one with a ``%``
    (:mod:`pitloom.extract.project._setup_cfg_keys`).

    A value inherited from ``[DEFAULT]`` is an option, as in setuptools,
    but not declared (:func:`section_declares_key`).

    Raises:
        FileNotFoundError: no ``setup.cfg`` file (a directory is none, as
            for setuptools).
        ValueError: ``setup.cfg`` cannot be read (``file-unreadable``), is
            over its cap (``over-cap``) or cannot be
            parsed (``config-malformed``; a value's bad ``%``, as setuptools
            fails on it, names the section, key and the ``%%`` escape), or its
            ``[tool:pitloom]`` settings are invalid: a
            :class:`~pitloom.messages.CodedValueError`.
    """
    setup_cfg_path = project_dir / "setup.cfg"
    if not is_input_file(setup_cfg_path):
        raise input_not_found("setup.cfg", setup_cfg_path)
    cfg = SetupCfgParser(raw=raw)
    try:
        # not cfg.read(), which skips a file it cannot open
        text = read_project_text(setup_cfg_path)
        _refuse_long_spaces(text, setup_cfg_path)
        # Not the path as the source: a failure's text would name it twice.
        cfg.read_string(text, source="setup.cfg")
        for section in ("metadata", "options"):
            _make_values(cfg, section, wanted)
        sections = {
            section: cfg_section_options(
                cfg, section, setup_cfg_path, raw=raw, wanted=wanted
            )
            for section in ("metadata", "options")
        }
        extras = (
            extras_option(cfg, text, project_dir)
            if wanted is None or "extras_require" in wanted
            else None
        )
    except configparser.InterpolationError as exc:
        raise _interpolation_error(cfg, setup_cfg_path, exc) from None
    except FileNotFoundError:  # gone since the check
        raise input_not_found("setup.cfg", setup_cfg_path) from None
    except (OSError, UnicodeDecodeError) as exc:
        raise file_unreadable_error(
            exc, file=setup_cfg_path, use=METADATA_USE
        ) from None
    except configparser.Error as exc:
        raise CodedValueError(
            CONFIG_MALFORMED, line=INI_FILE_LINE, file=setup_cfg_path, failure=exc
        ) from exc
    options = section_options(cfg, sections, project_dir)
    if extras is not None:
        options["extras_require"] = extras
    overlong = {k: cap for (s, k), cap in cfg.overlong.items() if s == "metadata"}
    options.update(overlong_mark(overlong))
    named = "name" in overlong or bool(option_value(options, "name"))
    try:
        config = _config_if_read(cfg, read_config and named, setup_cfg_path)
    except configparser.InterpolationError as exc:  # a bad % in [tool:pitloom]
        raise _interpolation_error(cfg, setup_cfg_path, exc) from None
    say_overlong(cfg, str(setup_cfg_path))
    return options, config


def _refuse_long_spaces(text: str, file: Path | str) -> None:
    """Refuse *text*, the ``setup.cfg`` *file*, before it is parsed when its
    white space is over its cap (``over-cap``)."""
    if (cap := long_space_cap(text)) is not None:
        raise CodedValueError(
            OVER_CAP,
            line=SOURCE_LINE,
            file=file,
            use=METADATA_USE,
            **cap.reason_values(),
        )


def _interpolation_error(
    cfg: SetupCfgParser, path: Path, exc: configparser.InterpolationError
) -> CodedValueError:
    """The ``config-malformed`` error for a bad ``%`` in a value of *cfg*,
    read from *path*. Raised from ``None``: *exc* quotes the value, which may
    hold a password."""
    return CodedValueError(
        CONFIG_MALFORMED,
        line=INTERPOLATION_FILE_LINE,
        file=path,
        error=interpolation_problem(cfg, exc),
    )


def read_setup_cfg(
    project_dir: Path, *, read_config: bool = True
) -> tuple[ProjectMetadata, PitloomConfig]:
    """Read project metadata from ``setup.cfg`` alone, by
    :func:`read_setup_cfg_options`. Pitloom settings can be placed under a
    ``[tool:pitloom]`` section (note the colon separator used by
    ``setup.cfg`` convention). Without *read_config* that section is not
    parsed and the defaults are returned -- for a caller whose explicit
    config replaces it, so a fault in it cannot fail the read.

    Raises:
        FileNotFoundError: no ``setup.cfg``.
        ValueError: as :func:`read_setup_cfg_options`.
        _NoProjectNameError: ``[metadata]`` has no ``name``
            (``project-name-missing``); one over a cap is ``over-cap``.
    """
    options, config = read_setup_cfg_options(project_dir, read_config=read_config)
    metadata = build_setuptools_metadata(options, {})
    if not metadata.name:
        if (cap := overlong_options(options).get("name")) is not None:
            raise CodedValueError(
                OVER_CAP,
                line=NAME_LINE,
                file=project_dir / "setup.cfg",
                **cap.reason_values(),
            )
        raise _NoProjectNameError(
            PROJECT_NAME_MISSING,
            line=SETUP_CFG_NAME_LINE,
            file=project_dir / "setup.cfg",
        )
    return metadata, config


def _config_if_read(cfg: SetupCfgParser, read: bool, path: Path) -> PitloomConfig:
    """``[tool:pitloom]`` from *cfg* (the file *path*), or the defaults
    without parsing it."""
    if not read:
        return PitloomConfig()
    return _read_pitloom_config_from_cfg(cfg, str(path), path)


def setup_cfg_has_config(project_dir: Path) -> bool:
    """Whether the ``setup.cfg`` of *project_dir*, a file that was parsed, has a
    ``[tool:pitloom]`` section or one below it; ``False`` for no file."""
    path = project_dir / "setup.cfg"
    if not is_input_file(path):
        return False
    cfg = SetupCfgParser(raw=True)
    cfg.read_string(read_project_text(path), source="setup.cfg")
    return _has_config(cfg)


def _has_config(cfg: SetupCfgParser) -> bool:
    """Whether *cfg* has a section ``tool:pitloom`` or ``tool:pitloom:...``."""
    return any(f"{name}:".startswith("tool:pitloom:") for name in cfg.sections())


def setup_cfg_pitloom_config(text: str, source: str | None = None) -> PitloomConfig:
    """``[tool:pitloom]`` from ``setup.cfg`` *text* (e.g. an sdist member),
    taken as :func:`read_setup_cfg` takes it for a directory: only when
    ``[metadata]`` names the project, else the defaults.

    *source* names the file in an unknown-key ``WARNING:``.

    Only ``[tool:pitloom]`` is interpolated: a ``%`` elsewhere (e.g. in a
    ``[metadata]`` description) is not this function's concern.

    Raises:
        ValueError: the text is not valid INI (``configparser.Error``,
            ``config-malformed``), a ``[tool:pitloom]`` value has a bad ``%``
            (``config-malformed``, naming its section, key and the ``%%``
            escape) or the settings are invalid (``config-invalid``): a
            :class:`~pitloom.messages.CodedValueError`, one line.
    """
    _refuse_long_spaces(text, source or "setup.cfg")
    cfg = SetupCfgParser()
    try:
        cfg.read_string(text, source="setup.cfg")
        if not cfg.get("metadata", "name", raw=True, fallback="").strip():
            return PitloomConfig()
        config = _read_pitloom_config_from_cfg(cfg, source)
    except configparser.InterpolationError as exc:
        problem = interpolation_problem(cfg, exc)
        if source is None:
            raise CodedValueError(
                CONFIG_MALFORMED, line=INTERPOLATION_LINE, error=problem
            ) from None
        raise CodedValueError(
            CONFIG_MALFORMED, line=INTERPOLATION_FILE_LINE, file=source, error=problem
        ) from None
    except configparser.Error as exc:
        if source is None:
            raise CodedValueError(
                CONFIG_MALFORMED, line=INI_LINE, failure=exc
            ) from None
        raise CodedValueError(
            CONFIG_MALFORMED, line=INI_FILE_LINE, file=source, failure=exc
        ) from None
    say_overlong(cfg, source or "setup.cfg")
    return config


def _pick_cfg_str(
    raw: dict[str, str], creation_raw: dict[str, str], *keys: str
) -> str | None:
    """Pick the first non-empty value matching any of the candidate keys,
    ``[tool:pitloom:creation]`` first whatever the spelling, as ``_pick_str``
    does for the TOML tables."""
    for src in (creation_raw, raw):
        for key in keys:
            val = src.get(key, "").strip()
            if val:
                return val
    return None


def _parse_creator_from_cfg(
    raw: dict[str, str], creation_raw: dict[str, str]
) -> list[dict[str, Any]] | None:
    """Extract creator dictionary from raw and creation tables."""
    creator_name = _pick_cfg_str(raw, creation_raw, "creator-name", "creator_name")
    if not creator_name:
        return None
    creator_dict: dict[str, Any] = {"name": creator_name}
    creator_type = _pick_cfg_str(raw, creation_raw, "creator-type", "creator_type")
    if creator_type:
        creator_dict["type"] = creator_type
    cemail = _pick_cfg_str(raw, creation_raw, "creator-email", "creator_email")
    if cemail:
        creator_dict["email"] = cemail
    return [creator_dict]


def _clean_creation_keys(tool_pitloom: dict[str, Any]) -> None:
    """Strip legacy and moved creation keys from dictionaries."""
    # "tool" is the single-tool spelling of ``creation-tool``, read apart.
    for key in (*_MOVED_CREATION_KEYS, "tool"):
        tool_pitloom.pop(key, None)
        if "creation" in tool_pitloom:
            tool_pitloom["creation"].pop(key, None)

    for key in _NO_TOOL_KEYS:
        tool_pitloom.pop(key, None)


def _populate_sub_sections_from_cfg(
    cfg: SetupCfgParser, tool_pitloom: dict[str, Any]
) -> None:
    """Populate creation, provenance, content-type, and fragment sub-tables."""
    creation_raw = _pitloom_section(cfg, "tool:pitloom:creation")
    if creation_raw:
        tool_pitloom["creation"] = parse_sub_section("creation", creation_raw)

    provenance_raw = _pitloom_section(cfg, "tool:pitloom:provenance")
    if provenance_raw:
        tool_pitloom["provenance"] = parse_sub_section("provenance", provenance_raw)

    content_type_raw = _pitloom_section(cfg, "tool:pitloom:content-type")
    if content_type_raw:
        ct = parse_sub_section("content-type", content_type_raw)
        # Every key is a pattern: none comes from [DEFAULT].
        override_raw = _own_items(cfg, "tool:pitloom:content-type:override")
        if override_raw:
            ct["override"] = [
                {"pattern": pat, "content-type": ctype}
                for pat, ctype in override_raw.items()
            ]
        tool_pitloom["content-type"] = ct

    fragment_raw = _pitloom_section(cfg, "tool:pitloom:fragment")
    if fragment_raw:
        tool_pitloom["fragment"] = parse_sub_section("fragment", fragment_raw)


def _read_pitloom_config_from_cfg(
    cfg: SetupCfgParser,
    source: str | None = None,
    path: Path | None = None,
) -> PitloomConfig:
    """Read ``[tool:pitloom]`` settings from a parsed ``setup.cfg``, named
    *source* in an unknown-key ``WARNING:``; *path* is that file on disk,
    ``None`` for an archive's member."""
    if not _has_config(cfg):
        return PitloomConfig()

    raw = _pitloom_section(cfg, "tool:pitloom")
    creation_raw = _pitloom_section(cfg, "tool:pitloom:creation")

    tool_pitloom: dict[str, Any] = {}
    data = {"tool": {"pitloom": tool_pitloom}}

    for k, v in raw.items():
        if k == "fragments":
            tool_pitloom["fragment"] = {
                "files": [f.strip() for f in v.splitlines() if f.strip()]
            }
        elif k == ACCEPT_KEY:
            tool_pitloom[k] = split_cfg_list(v)
        else:
            tool_pitloom[k] = coerce_cfg_value("", k, v)

    _populate_sub_sections_from_cfg(cfg, tool_pitloom)

    creator = _parse_creator_from_cfg(raw, creation_raw)
    if creator:
        tool_pitloom["creator"] = creator

    # no-creation-tool, unless [tool:pitloom:creation] has either spelling
    if not any(k in creation_raw for k in _NO_TOOL_KEYS):
        for key in _NO_TOOL_KEYS:
            if key in raw:
                tool_pitloom.setdefault("creation", {})[key] = coerce_cfg_value(
                    "creation", key, raw[key]
                )

    _clean_creation_keys(tool_pitloom)
    # After the clean-up, which drops every single-valued spelling of it.
    tool_name = _pick_cfg_str(
        raw, creation_raw, "creation-tool", "creation_tool", "tool"
    )
    if tool_name:
        tool_pitloom["creation-tool"] = [{"name": tool_name}]
    return parse_pitloom_config(data, is_setup_cfg=True, source=source, path=path)
