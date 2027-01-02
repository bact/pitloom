# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Embed SPDX 3 SBOMs into built Python wheels (PEP 770).

See also: :mod:`pitloom._embed_wheel` for ZIP archive manipulation;
:mod:`pitloom._embed_wheel_checks` for the refusals before an embed;
:mod:`pitloom._embed_wheel_record` for RECORD updating;
:mod:`pitloom._embed_build_sbom` for the Build SBOM made from a project
directory's rescan and the wheel's own files;
:mod:`pitloom._embed_generate` for generating the SBOM JSON to embed,
:mod:`pitloom._embed_given_sbom` for reading one given to embed.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom._embed_build_sbom import EmbedFileCache
from pitloom._embed_generate import (
    _generate_embed_sbom_json,
    _resolve_embed_registry,
)
from pitloom._embed_given_sbom import warn_mismatch_flag
from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom._embed_wheel_checks import RECORD_SIGNATURES, refuse_unembeddable_wheel
from pitloom._sbom_document import embedded_extension, one_sbom_check
from pitloom._sbom_file_hashes import files_with_other_hashes
from pitloom._sbom_format import (
    RECOMMENDED_EXTENSIONS,
    VALIDATED_FORMATS,
    check_spdx3_name_version,
    detect_sbom_format,
)
from pitloom._sbom_io import (
    refuse_empty_output,
    refuse_empty_path,
    write_sbom_output,
)
from pitloom._wheel_sbom_location import (
    EmbeddedSbomLocation,
    find_embedded_sbom,
    read_wheel_name_version_from_path,
)
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.core.creation import CreationMetadata
from pitloom.core.discovery_limit import Run, one_run, renew_run
from pitloom.core.file_names import is_plain_file_name, sbom_base_name, sbom_file_name
from pitloom.core.invocation import run_within
from pitloom.core.option_names import option_name
from pitloom.core.sbom_extension import SPDX3_JSONLD_EXTENSION
from pitloom.core.wheel_dist_info import require_wheel_file
from pitloom.extract.authors import AuthorSplit
from pitloom.extract.wheel import read_wheel, wheel_identity
from pitloom.id_registry import IdRegistry
from pitloom.logging_config import configure_logging
from pitloom.messages.config import (
    Parameter,
    invalid_type,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.wheel_sboms import (
    embed_kept_on_failure,
    identity_mismatch_error,
    say_identity_mismatches,
    warn_cross_check_gaps,
    warn_other_hashes,
)

log = logging.getLogger(__name__)

__all__ = [
    "ConfigOverrides",
    "EmbedFileCache",
    "EmbeddedSbomLocation",
    "RECOMMENDED_EXTENSIONS",
    "RECORD_SIGNATURES",
    "VALIDATED_FORMATS",
    "detect_sbom_format",
    "checked_embed_basename",
    "embed_filename",
    "embed_sbom_in_wheel",
    "embed_wheel_sbom",
    "find_embedded_sbom",
    "refuse_unembeddable_wheel",
]


def embed_filename(
    sbom_basename: str | None, extension: str = SPDX3_JSONLD_EXTENSION
) -> str | None:
    """The file name an SBOM is embedded under for *sbom_basename*
    (``--sbom-basename``/``[tool.pitloom] sbom-basename``, checked by
    :func:`pitloom.core.file_names.sbom_file_name`), or ``None`` for the
    default name. Shared by ``embed-wheel`` and ``wheel --embed``. *extension*
    is that of the SBOM's format
    (:func:`~pitloom._sbom_document.embedded_extension`); a base name that ends
    in it already does not get it twice."""
    if not sbom_basename:
        return None
    name = sbom_file_name(sbom_basename)
    if extension == SPDX3_JSONLD_EXTENSION:
        return name
    base = name.removesuffix(SPDX3_JSONLD_EXTENSION)
    return base if base.lower().endswith(extension) else f"{base}{extension}"


def checked_embed_basename(sbom_basename: str | None) -> str | None:
    """*sbom_basename*, named as the surface that runs spells it
    (``--sbom-basename`` on the command line, ``sbom_basename`` in the
    library: :func:`~pitloom.core.option_names.option_name`), as
    :func:`~pitloom.core.file_names.sbom_base_name` leaves it (``None``,
    no name, as given), once the embedded SBOM's file name it makes
    (``<base>.spdx3.json``) is known to be a plain file name. Called before
    anything is generated, so a name that is a path (``../x``) fails before
    the SBOM is made or a build runs, not at the last step.

    Raises:
        pitloom.messages.CodedTypeError: *sbom_basename* is not a string
            (``option-invalid``).
        pitloom.messages.CodedValueError: *sbom_basename* is empty or not a
            plain file name (``option-invalid``).
    """
    if sbom_basename is None:
        return None
    where = Parameter(option_name("sbom_basename"))
    if not isinstance(sbom_basename, str):
        raise invalid_type(where, "file-name", sbom_basename)
    if not sbom_basename:
        raise invalid_value(where, "non-empty", got=sbom_basename)
    base = sbom_base_name(sbom_basename, where)
    if not is_plain_file_name(f"{base}{SPDX3_JSONLD_EXTENSION}"):
        raise invalid_value(where, "file-name", got=sbom_basename)
    return base


def _enforce_sbom_name_version(
    wheel_filename: str,
    identity: tuple[str | None, str | None] | None,
    sbom_json: str,
    *,
    allow_mismatch: bool,
) -> None:
    """Cross-check an externally-supplied ``--sbom``'s declared subject
    name/version against *identity*, the target wheel's own METADATA, *before*
    anything is written to the wheel. ``None``, a wheel whose METADATA could not
    be read (said by its reader), compares nothing.

    Raises ``wheel-sbom-conflict`` (a
    :class:`~pitloom.messages.CodedValueError`, so a ``ValueError``) on a
    genuine mismatch unless *allow_mismatch*: each part of the identity that
    differs but the last is said as an ``ERROR:`` first, the last is the
    error. The embed is refused outright rather than writing a known-wrong
    SBOM and relying on a later `verify-wheel`/`--verify` to catch it, since
    nothing is on disk yet to roll back. *allow_mismatch* downgrades each
    part to a `WARNING:` and lets the embed proceed (for CI/automation that
    wants best-effort embedding). Extraction failures (unsupported format,
    unexpected graph shape) are always a non-fatal `WARNING:`, regardless of
    *allow_mismatch* -- "couldn't check" is never escalated to "refused."

    Fatal-by-default here, unlike `verify-wheel`'s own WARNING-by-default
    (:func:`pitloom.cli.commands.verify_wheel._check_name_version`) --
    intentional, not an inconsistency: this runs *before* a wheel is
    written, so refusing is cheap (nothing to roll back), whereas
    verify-wheel inspects an already-built wheel after the fact.
    """
    if identity is None:
        return
    sbom_data = sbom_json.encode("utf-8")
    sbom_format = detect_sbom_format(sbom_data)
    mismatches, gaps = check_spdx3_name_version(*identity, sbom_data, sbom_format)
    warn_cross_check_gaps(log, wheel_filename, gaps)

    if not mismatches:
        return

    if allow_mismatch:
        say_identity_mismatches(log, wheel_filename, mismatches)
        return
    raise identity_mismatch_error(log, wheel_filename, mismatches)


@checked_bools
@run_within(one_sbom_check)
# pylint: disable-next=too-many-arguments,too-many-locals
def embed_wheel_sbom(
    wheel_path: Path | str,
    *,
    project_dir: Path | str | None = None,
    pitloom_config: PitloomConfig | None = None,
    sbom_path: Path | str | None = None,
    output_path: Path | str | None = None,
    sbom_basename: str | None = None,
    creation_metadata: CreationMetadata | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    overrides: ConfigOverrides | None = None,
    allow_mismatch: bool = False,
    allow_signed_wheel: bool = False,
    file_cache: EmbedFileCache | None = None,
) -> tuple[Path, str, str, tuple[str, ...], bool]:
    """Generate and embed a PEP 770 SBOM into a built Python wheel.

    When *sbom_path* supplies an externally-generated SBOM, its declared subject
    name/version is cross-checked against the wheel's own ``.dist-info/METADATA`` before
    anything is written -- see :func:`_enforce_sbom_name_version`. A genuine mismatch
    raises ``ValueError`` unless *allow_mismatch*. A file it lists with another hash
    than the wheel's is one ``WARNING:`` and the SBOM is embedded, as is the wheel's own
    SHA-256, which the embed changes; an SBOM in CycloneDX
    or SPDX 2 JSON keeps that format's extension. A signed wheel
    (``RECORD.jws``/``RECORD.p7s``) raises ``ValueError`` unless *allow_signed_wheel*,
    which removes the signature the embed would invalidate. A Pitloom-generated SBOM
    (*sbom_path* unset) is never checked: it is built from the wheel's own metadata.

    With *project_dir* (the project the wheel was built from) the SBOM is a
    Build SBOM from that directory's rescan and the wheel's own files;
    without it, an Analyzed SBOM of the wheel alone. *pitloom_config*
    replaces the project's own ``[tool.pitloom]``; *overrides* are the
    per-run settings (:class:`~pitloom.core.config_cascade.ConfigOverrides`);
    *sbom_basename*, *creation_metadata* and *id_registry* are as for
    :func:`~pitloom.assemble.generate`. *output_path* also receives a copy of
    the SBOM JSON.

    *file_cache*: advanced/batch use only -- share one
    :class:`EmbedFileCache` across several calls that target the same
    *project_dir*/*pitloom_config*/``overrides.build_options`` (e.g. one
    wheel per call, in a loop) to resolve *project_dir*'s file list (and
    run any ``--allow-build`` real PEP 517 build) once for the whole
    batch instead of once per call. A batch logs each ineffective-option
    warning, the model-usage ``INFO:`` hint and each gated-format ``INFO:``
    once. Left ``None`` (the default), this
    call resolves and cleans up its own file list. When given, *this*
    call does NOT clean up -- make every call of the batch inside one
    ``with EmbedFileCache() as file_cache:`` block, whose exit does; a
    cache used outside its block raises
    :class:`~pitloom.core.internal_error.InternalError`.

    Returns:
        ``(wheel path, SBOM arcname in the wheel, SBOM JSON, arcnames removed,
        floored)``, as :func:`~pitloom._embed_wheel.embed_sbom_in_wheel`
        returns them, with the SBOM JSON third.

    Raises:
        pitloom.messages.CodedTypeError: An argument is of the wrong type
            (a path that is no ``str`` or ``os.PathLike``, a ``bool``
            that is not one): ``option-invalid``, before anything is read.
        ValueError: The wheel is refused as a whole
            (:class:`~pitloom.core.wheel_dist_info.WheelRefused`: not a ZIP
            archive, a member cannot be read, two members have one name or
            one holds a NUL, a member of its own ``.dist-info`` has a
            non-conforming name, or it has no ``RECORD``, one over its cap or
            not CSV, or is signed and not *allow_signed_wheel*),
            it has no single own ``.dist-info``, or the SBOM's name/version
            mismatches (see above). The wheel is left as it was.
        FileNotFoundError: Nothing is at *wheel_path*, or not a regular
            file (``input-not-found``, carrying the code).
        pitloom.messages.CodedValueError: *output_path*, *sbom_path*,
            *project_dir* or *sbom_basename* is ``""``, or *sbom_basename*
            is not a plain file name (``option-invalid``), refused first;
            *wheel_path* cannot be looked at
            (``file-unreadable``: a directory on its way refuses search), or
            a URL field of the SBOM holds a credential the run does not
            accept in the ``refuse`` mode (``credentials-unsafe/refused``;
            the SBOM at *sbom_path* is
            checked as given, by ``overrides.credentials``
            alone, and never rewritten). The wheel is left as it was.
        pitloom.messages.CodedOSError: The system refused a write
            (``file-unwritable``): the new wheel (named by its file name;
            the wheel is left as it was) or the ``-o`` copy at
            *output_path* (as given), written after the wheel, which then
            holds the SBOM; or a read of a member of the wheel
            (``file-unreadable``, an I/O error).
        OSError: The file itself cannot be opened (its own permissions, a
            transient I/O error).
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_path_argument(wheel_path, "wheel_path")
    # An empty option, as --sbom '' or --project-dir '' is: never read as ".".
    for name, value in (("sbom_path", sbom_path), ("project_dir", project_dir)):
        if value is not None:
            refuse_empty_path(value, name)
    sbom_basename = checked_embed_basename(sbom_basename)
    require_wheel_file(wheel_path)
    # Not resolved: a symlink's name is the one judged, and the one the
    # embed reports; ``embed_sbom_in_wheel`` resolves to write.
    wheel_obj = Path(wheel_path).absolute()
    eff_overrides = overrides if overrides is not None else ConfigOverrides()
    if allow_mismatch and sbom_path is None:
        warn_mismatch_flag(wheel_obj.name, file_cache)
    # The reads of the project are one run, and so are those for each wheel of a
    # batch: a loss is then the same for all, and said by the one that is not quiet.
    run = Run()
    if sbom_path is None:
        if file_cache is not None:
            run = file_cache.once(("one-run",), Run)
        # Fails on a declared-but-bad registry before the wheel is read. An
        # external SBOM never touches the registry, so only without
        # *sbom_path*. The resolved registry replaces *id_registry*, so
        # _generate_embed_sbom_json() does not load the file again.
        with one_run(run):
            renew_run()
            id_registry = _resolve_embed_registry(
                project_dir, pitloom_config, id_registry, eff_overrides.credentials
            )
    # Before the SBOM is generated: that may run a build.
    refuse_unembeddable_wheel(wheel_obj, allow_signed_wheel)
    # The wheel's split Author-email is warned about only where its authors
    # are used.
    author_splits: list[AuthorSplit] = []
    wheel_metadata, wheel_files = read_wheel(
        wheel_obj, author_splits=author_splits, describe=sbom_path is None
    )

    with one_run(run):
        sbom_json, eff_basename, creation_datetime = _generate_embed_sbom_json(
            wheel_metadata,
            wheel_path=wheel_obj,
            project_dir=project_dir,
            pitloom_config=pitloom_config,
            sbom_path=sbom_path,
            sbom_basename=sbom_basename,
            creation_metadata=creation_metadata,
            id_registry=id_registry,
            overrides=eff_overrides,
            file_cache=file_cache,
            author_splits=author_splits,
        )
    if sbom_path is not None:
        # The headers as verify-wheel reads them (read_wheel() keeps no
        # placeholder name), so both judge one METADATA alike; not reported
        # again.
        _enforce_sbom_name_version(
            wheel_obj.name,
            read_wheel_name_version_from_path(wheel_obj),
            sbom_json,
            allow_mismatch=allow_mismatch,
        )
        warn_other_hashes(
            log,
            wheel_obj.name,
            files_with_other_hashes(sbom_json.encode("utf-8"), wheel_files),
        )
    # The identity just read goes down, so the embed does not read (and warn
    # about) the same METADATA again.
    res_path, arcname, removed_arcnames, timestamp_floored = embed_sbom_in_wheel(
        wheel_obj,
        sbom_json,
        sbom_filename=embed_filename(
            eff_basename, embedded_extension(sbom_json.encode("utf-8"))
        ),
        identity=wheel_identity(wheel_metadata),
        allow_signed_wheel=allow_signed_wheel,
        creation_datetime=creation_datetime,
    )

    with embed_kept_on_failure(log, wheel_obj.name):
        write_sbom_output(sbom_json, output_path)

    return res_path, arcname, sbom_json, removed_arcnames, timestamp_floored
