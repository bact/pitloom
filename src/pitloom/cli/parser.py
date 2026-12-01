# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``loom`` argument parser: the options every SBOM subcommand shares, and
the subcommand registry."""

from __future__ import annotations

import argparse
import sys
from typing import Any, Final, NoReturn

from pitloom.__about__ import __version__
from pitloom.cli._parser_credentials import add_credential_arguments
from pitloom.cli._path_args import non_empty_path
from pitloom.cli.commands.embed_wheel import add_parser as add_embed_wheel
from pitloom.cli.commands.enrich import add_parser as add_enrich
from pitloom.cli.commands.env import add_parser as add_env
from pitloom.cli.commands.fragment import add_parser as add_fragment
from pitloom.cli.commands.generate import add_parser as add_generate
from pitloom.cli.commands.merge import add_parser as add_merge
from pitloom.cli.commands.model import add_parser as add_model
from pitloom.cli.commands.project import add_parser as add_project
from pitloom.cli.commands.validate_wheel import add_parser as add_validate_wheel
from pitloom.cli.commands.verify_wheel import add_parser as add_verify_wheel
from pitloom.cli.commands.wheel import add_parser as add_wheel
from pitloom.cli.id import add_parser as add_id
from pitloom.cli.options import (
    add_debug_argument,
    byte_budget,
    creation_datetime,
    positive_byte_ceiling,
    scan_timeout_seconds,
)
from pitloom.cli.options_config import add_config_argument
from pitloom.core.config import VALID_CONTENT_TYPE_METHODS
from pitloom.core.creation import (
    VALID_CREATOR_TYPES,
    Creator,
)
from pitloom.logging_config import print_error
from pitloom.messages import (
    COMMAND_FRAME,
    TOP_FRAME,
)
from pitloom.messages.config import must_be
from pitloom.messages.options import usage_code

#: Why a creator's type or email given before its name is refused; argparse
#: words the line (``argument --creator-type: ...``, ``option-invalid``).
_AFTER_CREATOR_NAME: Final = "must come after a --creator-name"


class _CreatorNameAction(argparse.Action):
    """``--creator-name`` starts a new :class:`Creator`, appended in order."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        creators: list[Creator] = getattr(namespace, self.dest) or []
        creators.append(Creator(name=values))
        setattr(namespace, self.dest, creators)


class _CreatorTypeAction(argparse.Action):
    """``--creator-type`` sets the type of the most recently named creator."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        creators: list[Creator] | None = getattr(namespace, self.dest)
        if creators is None or len(creators) == 0:
            raise argparse.ArgumentError(self, _AFTER_CREATOR_NAME)
        creators[-1] = Creator(
            name=creators[-1].name,
            type=values,
            email=creators[-1].email,
        )


class _CreatorEmailAction(argparse.Action):
    """``--creator-email`` sets the email of the most recently named creator."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        creators: list[Creator] | None = getattr(namespace, self.dest)
        if creators is None or len(creators) == 0:
            raise argparse.ArgumentError(self, _AFTER_CREATOR_NAME)
        creators[-1] = Creator(
            name=creators[-1].name,
            type=creators[-1].type,
            email=values,
        )


def _non_blank(text: str) -> str:
    """*text*, a creator's name or email or a tool's name, refused when
    empty or white space only: never dropped, never left for
    :class:`~pitloom.core.creation.Creator` to raise after parsing.

    Raises:
        argparse.ArgumentTypeError: *text* is blank (``must be a non-empty
            string, got ''``).
    """
    if not text.strip():
        raise argparse.ArgumentTypeError(must_be("non-empty", got=text))
    return text


#: The ``dest`` of each level of sub-parsers, outermost first.
COMMAND_DESTS: Final = ("command", "fragment_command", "id_command")


def command_frame(path: str) -> str:
    """The prefix of an ``ERROR:`` line of the command at *path* (``"id
    generate"``; ``""`` for none known): ``loom id generate: ``, or ``loom: ``."""
    if not path:
        return TOP_FRAME.render({})
    return COMMAND_FRAME.render({"subcommand": path})


def command_path(args: argparse.Namespace) -> str:
    """The command path the parsed *args* name (``"fragment validate"``),
    read from the sub-parsers' ``dest`` fields (what each sub-parser sets in
    its defaults differs by Python version); ``""`` when none is named."""
    parts = (getattr(args, dest, None) for dest in COMMAND_DESTS)
    return " ".join(part for part in parts if isinstance(part, str))


class _LoomParser(argparse.ArgumentParser):
    """``argparse`` with its error as one ``ERROR:`` line: the message may
    quote a command-line value, so it is escaped, and the tag lets the
    Action and every other reader find the reason. Sub-parsers are of this
    class too (``add_subparsers`` uses its parent's). The line carries the
    frame of the command whose parser refused (``loom generate: ``), also
    before a subcommand is chosen (``loom: ``), and the code of the refusal
    when its wording is catalogued (``option-invalid``, ``option-missing``;
    :func:`~pitloom.messages.options.usage_code`)."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        command = self.prog.removeprefix("loom").strip()
        # A URL typed where no argument takes it is named without its
        # credentials: print_error masks it.
        print_error(
            message,
            code=usage_code(message),
            frame=command_frame(command),
        )
        self.exit(2)


def _build_parent_parser() -> argparse.ArgumentParser:
    """Build shared parent parser with common options."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "-o",
        "--output",
        type=non_empty_path,
        metavar="FILE",
        help="Write JSON-LD SBOM to FILE.",
    )
    parent.add_argument(
        "--pretty",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Indent JSON output with 2 spaces.",
    )
    parent.add_argument(
        "--describe-relationship",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Include human-readable text on SPDX relationships.",
    )
    parent.add_argument(
        "--enrich",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Run local README/model-card enrichment for discovered AI "
            "models. Defers to [tool.pitloom] enrich (off by default) "
            "when omitted."
        ),
    )
    parent.add_argument(
        "--provenance-report",
        action="append",
        type=non_empty_path,
        default=None,
        metavar="FILE",
        help=(
            "Read a Model Provenance Kit report (provenancekit compare or "
            "scan --json output) and record its findings for the AI model "
            "it names (by folder or Hugging Face id); repeat for more. "
            "Needs no --enrich. Replaces [tool.pitloom] provenance-report "
            "when given."
        ),
    )
    parent.add_argument(
        "--provenance-scan",
        action="store_true",
        default=None,
        help=(
            "SECURITY: run Cisco's Model Provenance Kit (provenancekit, "
            "installed separately) on each local AI model folder holding "
            "config.json: one 'scan', and one 'compare' per declared base "
            "model's Hugging Face id (none with --offline), and record its "
            "findings as --provenance-report does. The kit loads the model's "
            "weights and may contact the Hugging Face Hub. Only for models "
            "you trust. Each run is bounded (--provenance-scan-timeout), in "
            "a private temporary directory, with a minimal environment; "
            "never --trust-remote-code. A kit that is not on PATH, is "
            "refused or cannot be started stops the run (exit 1); a run that "
            "fails is a WARNING:. Needs no --enrich. Deliberately has no "
            "[tool.pitloom] equivalent."
        ),
    )
    parent.add_argument(
        "--provenance-kit-command",
        type=non_empty_path,
        default=None,
        metavar="FILE",
        help=(
            "With --provenance-scan, the Model Provenance Kit executable to "
            "run (an existing, executable file, run without a shell) instead "
            "of provenancekit on PATH; one that is not is an error. No effect "
            "without --provenance-scan."
        ),
    )
    parent.add_argument(
        "--provenance-scan-timeout",
        type=scan_timeout_seconds,
        default=None,
        metavar="SECONDS",
        help=(
            "With --provenance-scan, stop one run of the kit after this many "
            "seconds (1 to 604800; default 600) and record nothing of it, "
            "with a WARNING: (the run goes on). No effect without "
            "--provenance-scan."
        ),
    )
    parent.add_argument(
        "--extract-file-header",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Scan each source file's leading comment header for SPDX-File* "
            "tags (FileCopyrightText, FileContributor, FileType) and a "
            "per-file SPDX-License-Identifier. Defers to "
            "[tool.pitloom] extract-file-header (on by default) when "
            "omitted."
        ),
    )
    parent.add_argument(
        "--scan-model-usage",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Also record which Python files reference each discovered AI "
            "model file (hasDataFile). Defers to [tool.pitloom] "
            "scan-model-usage when omitted. Off by default, since it reads "
            "every Python file."
        ),
    )
    parent.add_argument(
        "--trust-model-files",
        action="store_true",
        default=None,
        help=(
            "SECURITY: read AI model files in a built wheel or in a Git "
            "URL's repository with every format reader, including those that "
            "can crash or hang on a hostile file (fastText, GGUF, HDF5, ONNX, "
            "PyTorch .pt/.pth). Only for files you trust: a hostile model "
            "file can crash Pitloom, make it hang or use unbounded memory, "
            "and Ctrl-C cannot interrupt it. Without it, those models are "
            "listed without metadata. "
            "Deliberately has no [tool.pitloom] equivalent."
        ),
    )
    add_credential_arguments(parent)
    parent.add_argument(
        "--max-model-extract-bytes",
        type=positive_byte_ceiling,
        default=None,
        metavar="BYTES",
        help=(
            "Read an AI model file inside a wheel only up to this many bytes "
            "(four times it per wheel); a larger one is listed without "
            "metadata. A positive integer: 0 and negative values are errors. "
            "Wheel targets only. Defers to [tool.pitloom] "
            "max-model-extract-bytes (512 MiB by default) when omitted."
        ),
    )
    parent.add_argument(
        "--max-download-bytes",
        type=positive_byte_ceiling,
        default=None,
        metavar="BYTES",
        help=(
            "Download at most this many bytes of a file a PyPI URL names, "
            "of a Git URL's checkout, or of each metadata file of a Hugging "
            "Face model; a larger one is refused. A positive integer: 0 and "
            "negative values are errors. PyPI URL, Git URL and Hugging Face "
            "targets only. Defers to [tool.pitloom] max-download-bytes "
            "(512 MiB by default) when omitted."
        ),
    )
    parent.add_argument(
        "--content-type",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Detect each file's real content type via magika/mimetypes, "
            "independent of --extract-file-header. Defers to "
            "[tool.pitloom.content-type] enabled (off by default -- real "
            "per-file cost) when omitted."
        ),
    )
    parent.add_argument(
        "--content-type-method",
        choices=sorted(VALID_CONTENT_TYPE_METHODS),
        default=None,
        help=(
            "Which detector resolves --content-type's contentType values: "
            "'auto' (try magika, fall back to a filename-extension guess), "
            "'magika' (same, but error immediately if the magika package "
            "isn't installed), or 'extension' (skip magika entirely, "
            "stdlib-only). Defers to [tool.pitloom.content-type] method "
            "('auto' by default) when omitted."
        ),
    )
    parent.add_argument(
        "--max-source-metadata-bytes",
        type=byte_budget,
        default=None,
        metavar="BYTES",
        help=(
            "Cap the artifact-metadata preservation Annotation's serialized "
            "size to this many UTF-8 bytes; truncates the largest metadata "
            "entries first when exceeded. 0 disables the cap; 1 to 7 "
            "(too small to hold data) and negative values are errors. "
            "Defers to [tool.pitloom.provenance] max-source-metadata-bytes (0, "
            "unbounded, by default) when omitted."
        ),
    )
    add_config_argument(parent)
    parent.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print verbose execution and option details.",
    )
    parent.add_argument(
        "--id-registry",
        type=non_empty_path,
        default=None,
        metavar="FILE",
        help=(
            "Loom ID registry JSON file path. Used only when given here or "
            "via [tool.pitloom] id-registry -- never searched for."
        ),
    )
    parent.add_argument(
        "--update-id-registry",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "After generating, harvest newly-minted ids back into the "
            "resolved Loom ID registry and save it. Defers to "
            "[tool.pitloom] update-id-registry (on by default) when omitted; "
            "no effect when no registry is resolved. Only consulted by "
            "'project'/'wheel'/'env'/'generate' -- 'model'/'enrich'/"
            "'embed-wheel'/'wheel --embed' never update the registry and "
            "log a WARNING: if it is given."
        ),
    )

    creator_group = parent.add_argument_group("Creator metadata")
    creator_group.add_argument(
        "--creator-name",
        action=_CreatorNameAction,
        type=_non_blank,
        dest="creators",
        default=None,
        metavar="NAME",
        help="Name of creator.",
    )
    creator_group.add_argument(
        "--creator-type",
        action=_CreatorTypeAction,
        dest="creators",
        default=None,
        choices=sorted(VALID_CREATOR_TYPES),
        metavar="TYPE",
        help=(
            f"Type of creator ({', '.join(sorted(VALID_CREATOR_TYPES))}). "
            "A software-agent is the SBOM's author, never the package's supplier."
        ),
    )
    creator_group.add_argument(
        "--creator-email",
        action=_CreatorEmailAction,
        type=_non_blank,
        dest="creators",
        default=None,
        metavar="EMAIL",
        help="Email of creator.",
    )
    creator_group.add_argument(
        "--creation-tool",
        action="append",
        type=_non_blank,
        dest="creation_tools",
        default=None,
        metavar="NAME",
        help="Tool name used to create SBOM.",
    )
    creator_group.add_argument(
        "--no-creation-tool",
        action="store_true",
        help="Omit createdUsing tool list.",
    )
    creator_group.add_argument(
        "--creation-datetime",
        type=creation_datetime,
        default=None,
        metavar="ISO8601",
        help="Creation timestamp in UTC ISO 8601 format.",
    )
    creator_group.add_argument(
        "--creation-comment",
        default=None,
        metavar="TEXT",
        help="Comment string for CreationInfo.",
    )
    return parent


def _build_parser() -> argparse.ArgumentParser:
    """Build the main CLI ArgumentParser."""
    parent_parser = _build_parent_parser()

    parser = _LoomParser(
        prog="loom",
        description="Pitloom - Generate SPDX 3 SBOMs for Python projects and AI models",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"Pitloom {__version__}",
    )
    add_debug_argument(parser)

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_generate(subparsers, parent_parser)
    add_project(subparsers, parent_parser)
    add_wheel(subparsers, parent_parser)
    add_embed_wheel(subparsers, parent_parser)
    add_verify_wheel(subparsers, parent_parser)
    add_validate_wheel(subparsers, parent_parser)
    add_model(subparsers, parent_parser)
    add_enrich(subparsers, parent_parser)
    add_env(subparsers, parent_parser)
    add_merge(subparsers, parent_parser)
    add_fragment(subparsers, parent_parser)
    add_id(subparsers, parent_parser)

    return parser
