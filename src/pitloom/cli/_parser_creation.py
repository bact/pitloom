# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shared flags of the SBOM's creation metadata: its creators, tools, time
and comment.

``--creation-tool`` and ``--no-creation-tool`` refuse each other themselves: a
mutually exclusive group inside the titled group of a parent parser loses the
title from ``--help`` before Python 3.13.

See also: :mod:`pitloom.cli.parser` (the parent parser they join).
"""

from __future__ import annotations

import argparse
from typing import Any, Final

from pitloom.cli.options import creation_datetime
from pitloom.core.creation import VALID_CREATOR_TYPES, Creator
from pitloom.messages.config import must_be
from pitloom.messages.options import not_with

__all__ = ["add_creation_arguments"]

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


class _CreationToolAction(argparse.Action):
    """``--creation-tool`` adds a tool name; not with ``--no-creation-tool``."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        if namespace.no_creation_tool:
            raise argparse.ArgumentError(self, not_with("--no-creation-tool"))
        names: list[str] = getattr(namespace, self.dest) or []
        setattr(namespace, self.dest, [*names, values])


class _NoCreationToolAction(argparse.Action):
    """``--no-creation-tool``; not with ``--creation-tool``."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        if namespace.creation_tools:
            raise argparse.ArgumentError(self, not_with("--creation-tool"))
        setattr(namespace, self.dest, True)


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


def add_creation_arguments(parent: argparse.ArgumentParser) -> None:
    """Add the "Creator metadata" group."""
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
        action=_CreationToolAction,
        type=_non_blank,
        dest="creation_tools",
        default=None,
        metavar="NAME",
        help="Tool name used to create SBOM.",
    )
    creator_group.add_argument(
        "--no-creation-tool",
        action=_NoCreationToolAction,
        nargs=0,
        default=False,
        help="Omit createdUsing tool list. Not with --creation-tool.",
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
