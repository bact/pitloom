# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Per-batch state for ``embed-wheel``: resolving ``--project-dir``, settling
the options every wheel in the batch shares, and embedding one wheel.

See also: ``pitloom.cli.commands.embed_wheel``, which owns the subcommand
entry point and builds :class:`EmbedBatchContext` once per invocation
before looping over the wheel files with :func:`try_embed_one_wheel`.
"""

from __future__ import annotations

import argparse
import dataclasses
import logging
from pathlib import Path
from typing import Any

from pitloom._embed_given_sbom import read_embedded_sbom
from pitloom._sbom_io import is_stdout
from pitloom.assemble import ConfigOverrides, embed_wheel_sbom
from pitloom.cli.commands.utils import report_error_line, report_wheel_failure
from pitloom.cli.kv_output import log_kv, print_kv
from pitloom.cli.options_config import (
    creation_flags_given,
    load_explicit_config,
    run_options,
    warn_verbose_no_effect,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import apply_overrides
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.current_dir import absolute_path
from pitloom.core.inert_options import (
    EMBED_PROJECT,
    EMBED_SBOM,
    EMBED_STANDALONE,
    INERT,
    overridden_by_flags,
    settle_configured,
    settle_inert,
)
from pitloom.core.internal_error import InternalError
from pitloom.embed import RECORD_SIGNATURES, EmbedFileCache
from pitloom.extract.project import read_project
from pitloom.extract.project._readable import (
    refuse_other_file,
    refuse_unreadable_project,
)
from pitloom.id_registry import IdRegistry, registry_base_dir, resolve_registry
from pitloom.messages.targets import input_exists, say_input_not_found
from pitloom.messages.wheel_sboms import (
    REMOVED_LINE,
    say_entry_date_floored,
    say_held_sbom,
)
from pitloom.messages.wheels import say_signature_removed

log = logging.getLogger(__name__)

#: What a line about a batch with no project and no SBOM names.
EMBED_SUBJECT = "embed-wheel"


def report_embed_result(
    arcname: str,
    wheel_name: str,
    removed: tuple[str, ...],
    timestamp_floored: bool = False,
    output_path: Path | str | None = None,
) -> None:
    """Print the embed's ``WHEEL=<wheel name> SBOM=<arcname>`` data line,
    plus one ``INFO:`` line per notable side effect. For ``-o -`` the
    record is an ``INFO:`` line instead: stdout is then the SBOM alone.

    Shared by ``wheel --embed``
    (``pitloom.cli.commands.wheel._run_wheel_command``) and ``embed-wheel``
    (:func:`try_embed_one_wheel`), so both report alike.
    """
    report = log_kv if is_stdout(output_path) else print_kv
    report(WHEEL=wheel_name, SBOM=arcname)
    for stale_arcname in removed:
        if stale_arcname.endswith(RECORD_SIGNATURES):
            say_signature_removed(log, wheel_name, stale_arcname)
            continue
        say_held_sbom(log, wheel_name, stale_arcname, REMOVED_LINE)
    if timestamp_floored:
        say_entry_date_floored(log, wheel_name)


def resolve_project_dir_and_config(
    project_dir: Path | None, *, read_config: bool = True
) -> tuple[Path | None, PitloomConfig | None] | None:
    """Resolve ``--project-dir`` into ``(project_dir, its PitloomConfig)``,
    or ``(None, None)`` when it was not given: the current directory is never
    assumed to be the wheel's project, since it may be an unrelated one.
    Returns ``None``, after printing one ``ERROR:``, when nothing is there or
    the directory holds no ``pyproject.toml``/``setup.cfg``/``setup.py``.

    Only ``[tool.pitloom]`` is used: the read skips the lock/pin cascade and
    the in-tree installed metadata (``embed-wheel`` is build-stage, and
    source-stage dependencies must not reach a wheel-embedded SBOM) and is
    quiet, since the metadata is discarded and its warnings come from the
    embed's own read of the authors.

    Without *read_config* (a ``--config`` replaces it) the project's own
    config is not read, and the config returned is ``None``, so a fault in it
    cannot fail the embed.
    """
    if project_dir is None:
        return None, None

    proj_path = absolute_path(project_dir).resolve()
    if not input_exists(proj_path, shown=project_dir):
        say_input_not_found("project directory", project_dir)
        return None
    refuse_other_file(proj_path, shown=project_dir)
    if not read_config:
        return proj_path, None
    # Named as typed: the read below names the resolved path.
    refuse_unreadable_project(proj_path, shown=project_dir)
    try:
        _, pitloom_config, _ = read_project(
            proj_path,
            include_locked_dependencies=False,
            include_installed_metadata=False,
            include_license_files=False,
            quiet=True,
            version_used=False,
            require_name=False,
        )
    except FileNotFoundError as exc:
        # read_project()'s own message already names the specific reason
        # (no config file at all, vs. a config file present but resolving
        # to no usable metadata) -- relay it instead of a fixed guess.
        report_error_line(exc)
        return None
    return proj_path, pitloom_config


def settle_batch_options(
    args: argparse.Namespace,
    project_dir: Path | None,
    options: dict[str, Any],
) -> frozenset[str]:
    """Warn once for the whole batch about every option this embed cannot
    use, and clear every option it cannot use in place -- given or not --
    so no per-wheel call warns again. Creation metadata counts as given
    only when a creator/creation flag was, since *options* always carries
    a resolved value. Returns the names of the options that were given."""
    if args.sbom is not None:
        kind, subject = EMBED_SBOM, args.sbom
    elif project_dir is not None:
        kind, subject = EMBED_PROJECT, project_dir
    else:
        kind, subject = EMBED_STANDALONE, EMBED_SUBJECT
    if kind == EMBED_SBOM:
        warn_verbose_no_effect(args, subject, "with --sbom (no licence file is read)")
    given = dict(options)
    if not creation_flags_given(args):
        given["creation_metadata"] = None
    settled = settle_inert(kind, subject, given)
    for name in INERT[kind]:
        options[name] = None
    return settled


def batch_options(
    args: argparse.Namespace,
    project_dir: Path | None,
    project_config: PitloomConfig | None,
) -> tuple[dict[str, Any], PitloomConfig | None]:
    """The batch's settled options and the config its wheels embed with.

    ``--config`` replaces the project's own ``[tool.pitloom]``, and is the
    only config a wheel embedded without a project gets. An ``--sbom`` is
    embedded as is: it uses neither, so a given ``--config`` or
    ``--project-dir`` is not read (not even checked to exist), only warned
    about by the batch settle."""
    if args.sbom is not None:
        options = run_options(args, PitloomConfig())
        # Given, not read: the batch settle warns about both.
        options["pitloom_config"] = args.config
        options["project_dir"] = args.project_dir
        settle_batch_options(args, project_dir, options)
        return options, None
    explicit_config = load_explicit_config(args)
    options = run_options(args, explicit_config or project_config or PitloomConfig())
    options["pitloom_config"] = explicit_config
    settled = settle_batch_options(args, project_dir, options)
    config = explicit_config or project_config
    if config is not None:
        # A flag that was warned about wins over the file's key: no INFO too.
        if project_dir is None:
            # A key holds for every wheel: against the command, as the flags
            # are, not the first wheel.
            config = settle_configured(EMBED_STANDALONE, EMBED_SUBJECT, config, settled)
        else:
            config = overridden_by_flags(config, settled)
    return options, config


def resolve_batch_id_registry(
    args: argparse.Namespace,
    options: dict[str, Any],
    pitloom_config: PitloomConfig | None,
    project_dir: Path | None,
) -> IdRegistry | None:
    """Resolve the registry once for the whole embed-wheel batch (not
    once per wheel): :func:`~pitloom.embed.embed_wheel_sbom` accepts an
    already-loaded ``IdRegistry`` and passes it straight through its own
    ``resolve_registry()`` call, which returns it unchanged (see
    ``resolve_registry()``'s isinstance check) instead of reloading the
    file per wheel. Skipped entirely for an ``--sbom`` batch
    (``INERT[EMBED_SBOM]``): that path embeds the given SBOM as is and
    never resolves a registry."""
    if args.sbom is not None:
        return None
    # pitloom_config is the explicit --config or the project's own config,
    # so its url-credentials sets the registry's mode with the flags.
    policy = (pitloom_config or PitloomConfig()).credential_policy.union(
        options["credentials"] or CredentialPolicy()
    )
    return resolve_registry(
        options["id_registry"],
        pitloom_config.id_registry if pitloom_config is not None else None,
        registry_base_dir(project_dir) if project_dir is not None else None,
        refuse_credentials=policy.refuse,
    )


@dataclasses.dataclass(frozen=True)
class EmbedBatchContext:
    """The per-run values every wheel in a batch embeds with, resolved once
    in ``_run_embed_wheel_command`` and passed to :func:`try_embed_one_wheel`.

    ``file_cache`` is a mutable :class:`~pitloom.embed.EmbedFileCache`,
    not a value like the other fields: it memoizes ``project_dir``'s
    file-discovery result across every wheel in the batch (see its own
    docstring). ``_run_embed_wheel_command`` holds its ``with`` block
    around the whole batch, not per wheel.
    """

    project_dir: Path | None
    pitloom_config: PitloomConfig | None
    creation_metadata: CreationMetadata | None
    id_registry: IdRegistry | None
    overrides: ConfigOverrides
    file_cache: EmbedFileCache


def look_for_batch_kit(batch: EmbedBatchContext) -> None:
    """Look for the Model Provenance Kit once for the batch, before its first
    wheel, when it asks for a scan (``--provenance-scan`` with
    ``--project-dir``): the batch's runner
    (:meth:`~pitloom.embed.EmbedFileCache.kit_runner`, the one every wheel's
    embed then shares). Raised here, not per wheel, so a kit that is not
    there stops the batch with one ``ERROR:`` and no wheel embedded.

    Raises:
        pitloom.messages.CodedFileNotFoundError: As
            :func:`~pitloom.enrich.kit_runner`.
        pitloom.messages.CodedValueError: As
            :func:`~pitloom.enrich.kit_runner`.
        pitloom.messages.CodedRuntimeError: As
            :func:`~pitloom.enrich.kit_runner`.
    """
    if batch.project_dir is None or batch.overrides.provenance_scan is None:
        return
    config = apply_overrides(batch.pitloom_config or PitloomConfig(), batch.overrides)
    batch.file_cache.kit_runner(config.enrich)


def check_batch_sbom(batch: EmbedBatchContext, sbom: Path | None) -> None:
    """Read the ``--sbom`` *sbom* of a batch of several wheels, if any,
    before its first wheel, as each wheel's embed reads it
    (:func:`~pitloom._embed_given_sbom.read_embedded_sbom`): one it would
    refuse for every wheel stops the batch with one ``ERROR:`` and no wheel
    embedded, and what it warns of is said once.

    Raises:
        pitloom.messages.CodedFileNotFoundError, ValueError: as
            :func:`~pitloom._embed_given_sbom.read_embedded_sbom`.
    """
    if sbom is not None:
        credentials = batch.overrides.credentials or CredentialPolicy()
        read_embedded_sbom(sbom, credentials, batch.file_cache)


def try_embed_one_wheel(
    wheel_path: Path,
    output_path: Path | None,
    batch: EmbedBatchContext,
    args: argparse.Namespace,
) -> tuple[Path, str] | None:
    """Embed into *wheel_path*, report the result via
    :func:`report_embed_result`, and return ``(embedded_wheel_path,
    arcname)`` -- or ``None`` on a per-wheel failure that's already been
    reported as an ``ERROR:``.

    ValueError/OSError here mean *this* wheel failed (bad archive, bad
    ``--sbom-basename``, or a ``--sbom`` name/version mismatch that
    wasn't ``--allow-mismatch``'d) -- the same per-wheel-failure contract
    `find_embedded_sbom()`/`open_wheel_zip()` already document. Caught
    here (not left to the outer `cli_error_handler`) so one bad wheel in
    a multi-wheel batch doesn't abort the others, matching how a failing
    `--verify`/`--validate` on one wheel already doesn't stop the loop
    in ``_run_embed_wheel_command``.

    :class:`~pitloom.core.internal_error.InternalError` (a ``ValueError``
    subclass) is a bug in Pitloom, not a bad wheel: it propagates and
    aborts the batch.
    """
    try:
        embedded_wheel_path, arcname, _, removed, floored = embed_wheel_sbom(
            wheel_path,
            project_dir=batch.project_dir,
            pitloom_config=batch.pitloom_config,
            sbom_path=args.sbom,
            output_path=output_path,
            sbom_basename=args.sbom_basename,
            creation_metadata=batch.creation_metadata,
            id_registry=batch.id_registry,
            overrides=batch.overrides,
            allow_mismatch=args.allow_mismatch,
            allow_signed_wheel=args.allow_signed_wheel,
            file_cache=batch.file_cache,
        )
    except InternalError:
        raise
    except (ValueError, OSError) as exc:
        report_wheel_failure(exc, wheel_path)
        return None
    report_embed_result(arcname, wheel_path.name, removed, floored, output_path)
    return embedded_wheel_path, arcname
