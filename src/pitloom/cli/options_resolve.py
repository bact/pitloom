# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Config-cascade resolution helpers shared by the CLI command handlers.

Resolves effective settings (creation metadata, ``pretty``/
``describe_relationship``, output paths, project paths) from the
CLI-flag > ``[tool.pitloom]`` > default precedence, after argparse has
produced *args*.

See also: :mod:`pitloom.cli.options`, which defines the flags and re-exports
this module's helpers.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pitloom.cli.constants import (
    _PROJECT_CONFIG_FILES,
    _PROJECT_PYPROJECT_SOURCE,
    _PROJECT_SETUP_CFG_SOURCE,
    _PROJECT_SETUP_PY_SOURCE,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import load_config_file
from pitloom.core.creation import (
    CreationMetadata,
    Creator,
    Tool,
)
from pitloom.core.current_dir import current_dir
from pitloom.core.document import document_name
from pitloom.core.file_names import default_sbom_basename, sbom_file_name
from pitloom.core.internal_error import reraise_internal
from pitloom.core.project import ProjectMetadata, is_sdist_archive
from pitloom.core.project_file import read_project_toml
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.extract.project import (
    resolve_project_with_lockfile,
    sdist_config_source,
)
from pitloom.extract.project._readable import refuse_unreadable_project
from pitloom.logging_config import print_error
from pitloom.messages.targets import (
    PROJECT_NOT_FOUND,
    PROJECT_NOT_FOUND_LINE,
    input_exists,
    say_input_not_found,
)


@dataclass(frozen=True)
class _ResolvedValue:
    """A resolved option value paired with its source label."""

    value: str | None
    source: str


@dataclass(frozen=True)
class _ResolvedCreators:
    """Resolved creator list paired with its source label."""

    value: list[Creator]
    source: str


@dataclass(frozen=True)
class _ResolvedTools:
    """Resolved tool list paired with its source label."""

    value: list[Tool] | None
    source: str


@dataclass(frozen=True)
class _ResolvedCreationMetadata:
    """Resolved creation metadata values and their source labels."""

    creators: _ResolvedCreators
    tools: _ResolvedTools
    creation_datetime: _ResolvedValue
    creation_comment: _ResolvedValue

    def to_creation_metadata(self) -> CreationMetadata:
        """Convert resolved values to :class:`CreationMetadata`."""
        return CreationMetadata(
            creators=self.creators.value,
            tools=self.tools.value,
            creation_datetime=self.creation_datetime.value,
            creation_comment=self.creation_comment.value,
        )


def _resolve_project_paths(args: argparse.Namespace) -> tuple[Path | None, Path | None]:
    """Resolve and validate project directory or sdist archive path."""
    # Probed before resolve(): Python 3.10's Windows resolve() lets an
    # invalid name (WinError 123, a name too long) escape.
    if not input_exists(args.project_dir):
        # A URL Pitloom does not read (user information in a Hugging Face
        # one) reaches here as a path: the line masks it.
        # "project path", as generate_project_sbom() and read_project()
        # name it: the target may be an sdist archive as well as a directory.
        say_input_not_found("project path", args.project_dir)
        return None, None
    project_dir = args.project_dir.resolve()
    # Named as typed: the read below names the resolved path.
    refuse_unreadable_project(project_dir, shown=args.project_dir)

    if project_dir.is_file():
        return project_dir, project_dir

    for candidate in _PROJECT_CONFIG_FILES:
        config_path = project_dir / candidate
        if config_path.exists():
            return project_dir, config_path

    print_error(
        PROJECT_NOT_FOUND_LINE.render({"path": project_dir}),
        code=PROJECT_NOT_FOUND.code,
    )
    return None, None


def _resolve_creation_field(
    cli_value: str | None,
    config_value: str | None,
    default_value: str | None,
    config_source: str,
) -> _ResolvedValue:
    """Resolve a creation field with precedence CLI > config > default."""
    if cli_value is not None:
        return _ResolvedValue(value=cli_value, source="command-line")
    if config_value is not None:
        return _ResolvedValue(value=config_value, source=config_source)
    return _ResolvedValue(value=default_value, source="default")


def _resolve_creators(
    args: argparse.Namespace,
    config_creators: list[Creator],
    config_source: str,
) -> _ResolvedCreators:
    """Resolve the creator list with precedence CLI > config > default."""
    cli_creators: list[Creator] | None = args.creators
    if cli_creators:
        return _ResolvedCreators(value=cli_creators, source="command-line")
    if config_creators:
        return _ResolvedCreators(value=config_creators, source=config_source)
    return _ResolvedCreators(value=[], source="default")


def _resolve_tools(
    args: argparse.Namespace,
    config: PitloomConfig,
    config_source: str,
) -> _ResolvedTools:
    """Resolve the tool list, *config*'s only when no flag decides
    (:meth:`~pitloom.core.config.PitloomConfig.used_tools`)."""
    if args.no_creation_tool:
        return _ResolvedTools(value=[], source="command-line")
    cli_tools: list[str] | None = args.creation_tools
    if cli_tools:
        return _ResolvedTools(
            value=[Tool(name=name) for name in cli_tools],
            source="command-line",
        )
    config_tools = config.used_tools()
    if config_tools is not None:
        return _ResolvedTools(value=config_tools, source=config_source)
    return _ResolvedTools(value=None, source="default")


def _resolve_creation_metadata(
    args: argparse.Namespace,
    pitloom_config: PitloomConfig,
    config_source: str = _PROJECT_PYPROJECT_SOURCE,
) -> _ResolvedCreationMetadata:
    """Resolve creation metadata; *config_source* labels a value taken
    from *pitloom_config* for ``--verbose``."""
    default_creation = CreationMetadata()
    return _ResolvedCreationMetadata(
        creators=_resolve_creators(args, pitloom_config.creators, config_source),
        tools=_resolve_tools(args, pitloom_config, config_source),
        creation_datetime=_resolve_creation_field(
            args.creation_datetime,
            pitloom_config.creation_datetime,
            default_creation.creation_datetime,
            config_source,
        ),
        creation_comment=_resolve_creation_field(
            args.creation_comment,
            pitloom_config.creation_comment,
            "Generated via Pitloom CLI",
            config_source,
        ),
    )


def load_explicit_config(args: argparse.Namespace) -> PitloomConfig | None:
    """Load ``--config FILE``, or ``None`` when it was not given.

    Raises:
        FileNotFoundError, ValueError, OSError: the named file is missing,
            invalid or unreadable -- fatal, since the user asked for it
            (see :func:`~pitloom.core.config_cascade.load_config_file`).
    """
    path: Path | None = getattr(args, "config", None)
    if path is None:
        return None
    return load_config_file(path)


def _resolve_bool_cascade(cli_value: bool | None, config_value: bool | None) -> bool:
    """The CLI-flag > ``[tool.pitloom]`` > default rule for a boolean option,
    shared by the value-only cascade and the ``--verbose`` source reporting
    so both pick the same value. Returns ``bool``: *config_value* may be
    ``None`` (an unset ``describe_relationship``), which counts as ``False``.
    """
    return bool(config_value if cli_value is None else cli_value)


def _resolve_project_generation_settings(
    args: argparse.Namespace, project_dir: Path, *, ignore_project_config: bool = False
) -> tuple[ProjectMetadata, PitloomConfig, Path | None, _ResolvedCreationMetadata]:
    """Resolve *project_dir*'s metadata, the config that applies to it and
    its creation metadata in one call -- the sequence every
    project-target SBOM command needs (``loom project`` and ``loom
    generate`` on a project directory or sdist), kept in one place.

    ``--config FILE`` replaces the project's own ``[tool.pitloom]``, and the
    returned config path is then that file, so ``--verbose`` names the
    config that actually applied. Its ``use-lockfile`` decides the lock-file
    cascade when ``--use-lockfile`` is not given. With *ignore_project_config*
    (a project fetched from a remote repository, which is untrusted) the
    project's own ``[tool.pitloom]`` never applies: only ``--config`` does,
    else the defaults.
    """
    explicit = load_explicit_config(args)
    if explicit is None and ignore_project_config:
        explicit = PitloomConfig()
    project_metadata, pitloom_config, config_path = resolve_project_with_lockfile(
        project_dir, args.use_lockfile, explicit, allow_build=args.allow_build
    )
    if explicit is not None:
        config_path = getattr(args, "config", None)
    creation = _resolve_creation_metadata(
        args, pitloom_config, config_source_label(config_path)
    )
    return project_metadata, pitloom_config, config_path, creation


def config_file_display(config_path: Path | None) -> str:
    """The ``--verbose`` "Config file" value: the path, or for an sdist
    archive member ``<archive path>:<member>`` (the member is not a file)."""
    if config_path is None:
        return "(none)"
    if is_sdist_archive(config_path.parent):
        return f"{config_path.parent}:{config_path.name}"
    return str(config_path)


def config_source_label(config_path: Path | None) -> str:
    """The ``--verbose`` label for a value taken from the config at
    *config_path* -- the project's own, a ``--config`` file, or a member of
    an sdist archive (``<archive>/<member>``, labelled ``x.tar.gz:member``)."""
    if config_path is None:
        return _PROJECT_PYPROJECT_SOURCE
    if is_sdist_archive(config_path.parent):
        return f"{config_path.parent.name}:{config_path.name}"
    return config_path.name


def _load_pitloom_tool_section(config_path: Path | None) -> dict[str, Any]:
    """Load ``[tool.pitloom]`` keys for verbose source reporting, from a
    project's ``pyproject.toml``, a ``--config`` file of any name, or an sdist
    archive's own ``pyproject.toml`` member."""
    if (
        config_path is None
        or config_path.name in (_PROJECT_SETUP_CFG_SOURCE, _PROJECT_SETUP_PY_SOURCE)
        or is_sdist_archive(config_path)
    ):
        return {}
    if is_sdist_archive(config_path.parent):
        return dict(sdist_config_source(config_path.parent)[1])

    try:
        raw_toml = read_project_toml(config_path)
        tool_section = raw_toml.get("tool")
        if not isinstance(tool_section, dict):
            return {}
        pitloom_tool = tool_section.get("pitloom")
        if not isinstance(pitloom_tool, dict):
            return {}
        return {str(key): value for key, value in pitloom_tool.items()}
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return {}


def _resolve_output_source(
    args: argparse.Namespace, pitloom_config: PitloomConfig, config_path: Path | None
) -> str:
    if args.output is not None:
        return "command-line"
    if pitloom_config.sbom_basename:
        return config_source_label(config_path)
    return "default"


def _resolve_pretty(
    args: argparse.Namespace,
    pitloom_config: PitloomConfig,
    pitloom_tool: dict[str, Any],
    config_source: str = "pyproject.toml",
) -> tuple[bool, str]:
    value = _resolve_bool_cascade(args.pretty, pitloom_config.pretty)
    if args.pretty is not None:
        return value, "command-line"
    if "pretty" in pitloom_tool:
        return value, config_source
    return value, "default"


def _resolve_describe_relationship(
    args: argparse.Namespace,
    pitloom_config: PitloomConfig,
    pitloom_tool: dict[str, Any],
    config_source: str = "pyproject.toml",
) -> tuple[bool, str]:
    value = _resolve_bool_cascade(
        args.describe_relationship, pitloom_config.describe_relationship
    )
    if args.describe_relationship is not None:
        return value, "command-line"
    if (
        "describe_relationship" in pitloom_tool
        or "describe-relationship" in pitloom_tool
    ):
        return value, config_source
    return value, "default"


def _quote_optional(value: str | None) -> str:
    if value is None:
        return "None"
    return f"'{value}'"


def _resolve_output_path(
    explicit: Path | None, metadata: ProjectMetadata, pitloom_config: PitloomConfig
) -> Path:
    if explicit is not None:
        return explicit
    if used := pitloom_config.used_sbom_basename():
        return Path(sbom_file_name(used))
    base = default_sbom_basename(document_name(metadata.name), metadata.version)
    return Path(base + SPDX3_JSONLD_EXTENSION)


def _resolve_model_output_path(explicit: Path | None, model_path: Path) -> Path:
    if explicit is not None:
        return explicit
    return current_dir() / (model_path.name + SPDX3_JSONLD_EXTENSION)


def _resolve_hf_output_path(explicit: Path | None, model_id: str) -> Path:
    """``-o`` (*explicit*), else the last part of the Hub model id
    *model_id* as given, plus ``.spdx3.json``, in the current directory:
    known before the Hub is asked, so it never depends on the Hub's answer
    (which may spell the id in another letter case)."""
    if explicit is not None:
        return explicit
    stem = model_id.split("/")[-1]
    return current_dir() / (stem + SPDX3_JSONLD_EXTENSION)
