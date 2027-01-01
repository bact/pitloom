# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``generate`` subcommand: one entry point that picks the generator from
the target."""

from __future__ import annotations

import argparse
from typing import Any

from pitloom.assemble import (
    generate,
    licence_folder_of,
    model_file_of,
    refuse_malformed_hf_target,
    target_is_environment_or_wheel,
    target_is_git_url,
    target_is_pypi_url,
    target_resolves_to_project,
)
from pitloom.cli.commands._remote import run_remote
from pitloom.cli.commands._remote_pypi import run_pypi
from pitloom.cli.commands.model import generate_model_from_args
from pitloom.cli.commands.project import generate_project_from_args
from pitloom.cli.commands.utils import (
    _print_sbom_output_path,
    cli_error_handler,
    refuse_non_wheel,
)
from pitloom.cli.kv_output import log_verbose
from pitloom.cli.options import (
    add_allow_build_argument,
    add_build_timeout_argument,
    add_no_build_isolation_argument,
    add_offline_argument,
    add_use_lockfile_argument,
    build_options_from_args,
)
from pitloom.cli.options_config import (
    add_archive_project_dir_argument,
    explicit_config_and_options,
)
from pitloom.core.build_options import NON_PROJECT_TARGET_REASON
from pitloom.core.current_dir import absolute_path
from pitloom.core.inert_options import MODEL_FILE
from pitloom.core.invocation import TARGET_ARGUMENT
from pitloom.core.wheel_dist_info import looks_like_wheel_path
from pitloom.extract.model_target import AUTO
from pitloom.extract.project._readable import refuse_unreadable_project
from pitloom.extract.remote import is_huggingface_source, require_hf_model_id
from pitloom.extract.remote.pypi import WHEEL as WHEEL_FILE
from pitloom.logging_config import print_error
from pitloom.messages.options import (
    OPTION_MISSING,
    OUTPUT_REQUIRED_LINE,
)
from pitloom.messages.targets import input_exists, say_input_not_found


def _run_project_target(args: argparse.Namespace) -> int:
    """A project directory or sdist archive: what `loom project` does, so
    the two cannot drift. Settled once the target exists (`loom
    project` settles before its check), so the build-flag WARNING: precedes
    any metadata WARNING:. A missing target is named as typed (read_project
    would name the resolved path)."""
    target_path = absolute_path(args.target).resolve()
    if not input_exists(target_path, shown=args.target):
        say_input_not_found("target", args.target)
        return 1
    refuse_unreadable_project(target_path, shown=args.target)
    build_options = build_options_from_args(args).settle_target(target_path)
    generate_project_from_args(args, target_path, build_options)
    _print_sbom_output_path(args.output)
    return 0


def _refused_before_dispatch(args: argparse.Namespace) -> bool:
    """Say why ``generate`` cannot start, if it cannot: an empty target
    (``input-not-found``, before a missing ``-o``, which is moot then) or no
    ``-o``."""
    if args.target == "":
        say_input_not_found("target", args.target)
        return True
    if args.output is None:
        print_error(OUTPUT_REQUIRED_LINE.render({}), code=OPTION_MISSING.code)
        return True
    return False


@cli_error_handler
def _run_generate_command(args: argparse.Namespace) -> int:
    """Smart generate mode.

    ``-o``/``--output`` is required here (unlike ``project``/``wheel``/
    ``model``/``env``/``enrich``, which each know their target type and
    so have an obvious default filename): ``generate`` dispatches across
    project/wheel/model/env targets, each with a different natural
    default name, so guessing one would be arbitrary. Failing fast is
    more transparent than picking a name the user didn't ask for.

    An empty target is refused first, as :func:`generate` refuses it
    (``input-not-found``): it names nothing to read, so a missing ``-o`` is
    moot.
    """
    if _refused_before_dispatch(args):
        return 1

    if target_is_pypi_url(args.target):
        # A PyPI URL: its wheel, as `loom wheel <url>` reads it, then one
        # INFO: naming `loom project <url>` for the sdist.
        return run_pypi(args, str(args.target).strip(), WHEEL_FILE, hint=True)

    if looks_like_wheel_path(args.target) and refuse_non_wheel(args.target):
        return 1

    if target_is_git_url(args.target):
        # A Git URL: its project, or the model file it names or its folder
        # holds, as `loom project <url>` and `loom model <url>` read them.
        return run_remote(
            args, str(args.target).strip(), AUTO, build_options_from_args(args)
        )

    if target_resolves_to_project(args.target):
        return _run_project_target(args)

    # env / wheel / model file / HF: no project of its own, so only an
    # explicitly named config applies, and generate() settles every option
    # the target cannot use.
    target = str(args.target).strip()
    # A Hub target that names no model is refused before any option warns.
    refuse_malformed_hf_target(target)
    build_options = build_options_from_args(args).settle_not_applicable(
        target, NON_PROJECT_TARGET_REASON
    )
    installed = target_is_environment_or_wheel(target)
    if installed or is_huggingface_source(target):
        if args.verbose and not installed:
            model_id = require_hf_model_id(target)
            log_verbose(HF_MODEL=model_id, OUTPUT_PATH=args.output)
        pitloom_config, options = explicit_config_and_options(args)
        generate(
            args.target,
            output_path=args.output,
            build_options=build_options,
            pitloom_config=pitloom_config,
            **options,
        )
    else:
        # A model file, or the one of a folder: as `loom model` reads it.
        model_path = model_file_of(target)
        generate_model_from_args(
            args,
            model_path,
            kind=MODEL_FILE,
            subject=target,
            licence_folder=licence_folder_of(target),
        )
    _print_sbom_output_path(args.output)
    return 0


def add_parser(subparsers: Any, parent_parser: argparse.ArgumentParser) -> None:
    """Add the ``generate`` subcommand."""
    # Smart entry point: loom generate [TARGET]
    gen_parser = subparsers.add_parser(
        "generate",
        parents=[parent_parser],
        help="Generate an SBOM with automatic target detection.",
    )
    gen_parser.add_argument(
        TARGET_ARGUMENT,
        type=str,
        nargs="?",
        default=".",
        help="Target path, sdist archive, .whl, model file, a folder holding "
        "one model file, HF URL, Git URL (of a project, or of a model file "
        "or folder), PyPI project or release URL (its wheel), or 'env'.",
    )
    add_offline_argument(
        gen_parser,
        "; effect depends on the resolved target -- "
        "HF URL/ID, Git URL or PyPI URL: error, no fetch attempted (no local fallback "
        "exists). "
        "project dir / .whl: skip PyPI lookup, no error (local metadata "
        "already covers what it can). "
        "local model file: only keeps the Model Provenance Kit's runs "
        "(--provenance-scan) off the network, else no-op.",
    )
    add_use_lockfile_argument(
        gen_parser,
        "; effect depends on the resolved target -- "
        "project dir: fall back to direct dependencies + environment "
        "introspection only. "
        "sdist archive / wheel / model file / HF URL / env: no-op (no "
        "lock-file concept applies).",
    )
    add_archive_project_dir_argument(gen_parser)
    add_allow_build_argument(gen_parser)
    add_no_build_isolation_argument(gen_parser)
    add_build_timeout_argument(gen_parser)
    gen_parser.set_defaults(func=_run_generate_command)
