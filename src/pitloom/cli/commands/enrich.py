# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``enrich`` subcommand: an enrichment fragment for a local AI model file."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Any

from pitloom.assemble import enrich_model
from pitloom.cli._path_args import non_empty_path
from pitloom.cli.commands.utils import (
    _print_sbom_output_path,
    cli_error_handler,
    existing_model_path,
)
from pitloom.cli.kv_output import log_verbose
from pitloom.cli.options import add_offline_argument, add_use_lockfile_argument
from pitloom.cli.options_config import explicit_config_and_options
from pitloom.core.current_dir import absolute_path, current_dir
from pitloom.core.given_path import TypedPath
from pitloom.core.inert_options import ENRICH, forward_options
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.extract.remote import refuse_hub_enrich_source
from pitloom.messages import say_summary
from pitloom.messages.fragments import ENRICH_REGISTER_HINT
from pitloom.messages.targets import MODEL_FILE_KIND, say_input_not_found

log = logging.getLogger(__name__)


@cli_error_handler
def _run_enrich_command(args: argparse.Namespace) -> int:
    """Run enrichment only for a local AI model file; write a fragment."""
    target: str = args.target
    # The path as given goes to the generator, so its log lines name the
    # file as the user wrote it.
    refuse_hub_enrich_source(target)  # as enrich_model() refuses it
    given_path = TypedPath(target)
    model_path: Path = absolute_path(given_path).resolve()
    opened_path = existing_model_path(given_path)
    if opened_path is None:
        say_input_not_found(MODEL_FILE_KIND, target)
        return 1

    # Only an explicitly named config applies: a pyproject.toml near the
    # model or in the current directory may belong to an unrelated project.
    pitloom_config, options = explicit_config_and_options(args)

    output_path = args.output or (
        current_dir() / f"{model_path.name}.enrich{SPDX3_JSONLD_EXTENSION}"
    )

    if args.verbose:
        project_dir = {"PROJECT_DIR": args.project_dir} if args.project_dir else {}
        log_verbose(MODEL_FILE=model_path, OUTPUT_PATH=output_path, **project_dir)

    enrich_model(
        opened_path,
        output_path=output_path,
        project_target=args.project_dir,
        # enrich_model settles use_lockfile itself (it depends on the
        # project target); forward_options warns only for the rest.
        **forward_options(
            ENRICH,
            str(opened_path),
            enrich_model,
            {**options, "pitloom_config": pitloom_config},
        ),
        # The project's own keys of these names are not noted again.
        settled_options=[n for n, value in options.items() if value is not None],
    )
    _print_sbom_output_path(output_path)
    say_summary(log, ENRICH_REGISTER_HINT)
    return 0


def add_parser(subparsers: Any, parent_parser: argparse.ArgumentParser) -> None:
    """Add the ``enrich`` subcommand."""
    # Enrichment only: loom enrich <SOURCE>
    enrich_parser = subparsers.add_parser(
        "enrich",
        parents=[parent_parser],
        help=(
            "Run enrichment only for a local AI model file; write a "
            "standalone fragment for merging into a base SBOM."
        ),
    )
    enrich_parser.add_argument(
        "target",
        type=str,
        help="Path to a local AI model file.",
    )
    enrich_parser.add_argument(
        "--project-dir",
        type=non_empty_path,
        default=None,
        metavar="DIR",
        help=(
            "Project root the model belongs to, when the fragment will "
            "merge into a 'loom project'/'loom generate <dir>'-generated "
            "base document rather than a 'loom model'-generated one. "
            "Required for a correct merge in that case -- project-level "
            "and single-model documents assign the model's ai_AIPackage "
            "a different id."
        ),
    )
    add_use_lockfile_argument(
        enrich_parser,
        " when computing the base document's identity for --project-dir "
        "matching -- must match whatever setting produced that base SBOM, "
        "or omit to auto-match its [tool.pitloom] config.",
    )
    add_offline_argument(
        enrich_parser,
        " for the Model Provenance Kit's runs (--provenance-scan); "
        "nothing else here uses the network.",
    )
    enrich_parser.set_defaults(func=_run_enrich_command)
