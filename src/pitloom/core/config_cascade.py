# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one configuration cascade every SBOM-producing surface resolves through.

Pitloom is invoked from several surfaces (CLI subcommands, the library API,
the Hatchling build hook, the GitHub Action). A surface resolving
``[tool.pitloom]`` and its per-run overrides itself is what lets a setting
reach the assembler only where a call site remembers to pass it. The shared
pieces live here so that no surface has to:

- :func:`load_config_file` -- read an explicitly named config file.
- :func:`apply_overrides` -- layer one run's explicit choices on top.

The precedence is: per-run override > an explicitly named config
(``--config``/``pitloom_config=``) > the target project's own
``[tool.pitloom]`` > hardcoded default. Only a *project* target (a project
directory, an sdist, ``embed-wheel --project-dir``, the Hatchling hook) has a
config of its own; a wheel, an installed environment or a model file never
borrows one from the current directory or from its own location, since
either may belong to an unrelated project. Adding a setting means one
:class:`~pitloom.core.config.PitloomConfig` field, one
:class:`ConfigOverrides` field and one line in :func:`apply_overrides`.

:mod:`pitloom.plugins.hatch` reads its project's config itself and passes
``PitloomConfig.assemble_options`` to the assembler; it has no per-run
overrides to layer.

No leading underscore: imported from outside ``pitloom.core`` (see AGENTS.md
"Naming"). This module must never import from ``pitloom.assemble`` or
``pitloom.embed`` -- the dependency runs one way, and a cycle here would be
imported by every surface at once.

See also: :attr:`~pitloom.core.config.PitloomConfig.assemble_options`, the
matching hand-off from a resolved config into the assemblers.
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from pitloom.core._config_types import _require_valid_content_type_detector
from pitloom.core._project_toml import load_project_toml
from pitloom.core.bool_arguments import check_bool_fields
from pitloom.core.build_options import BuildOptions
from pitloom.core.config import PitloomConfig, parse_pitloom_config
from pitloom.core.credential_policy import MODE_REFUSE, MODE_WARN, CredentialPolicy
from pitloom.core.fetch_policy import RemoteFetchPolicy
from pitloom.core.given_path import GivenPath
from pitloom.core.internal_error import InternalError
from pitloom.core.licence_settings import require_license_variant
from pitloom.core.model_extract_limit import (
    require_max_download_bytes,
    require_positive_ceiling,
)
from pitloom.core.provenance import ProvenanceConfig, require_max_source_metadata_bytes
from pitloom.core.provenance_scan_options import (
    ScanArgument,
    provenance_scan_argument,
)
from pitloom.core.quote_source import quote_source
from pitloom.messages import code_of, emit
from pitloom.messages.config import Parameter
from pitloom.messages.files import CONFIG_USE
from pitloom.messages.options import CONFIG_NO_TABLE_LINE, OPTION_NO_EFFECT

log = logging.getLogger(__name__)

__all__ = [
    "ConfigOverrides",
    "apply_overrides",
    "load_config_file",
    "overrides_without",
    "require_download_override",
    "require_model_extract_override",
    "resolve_fetch_policy",
    "resolve_standalone_config",
    "with_fetch_policy",
]


@dataclasses.dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class ConfigOverrides:
    """Per-run overrides layered onto a project's ``[tool.pitloom]`` config.

    Every field defaults to ``None``, meaning "not given, defer to the
    config"; any other value wins, including one equal to the built-in
    default. Each maps to the ``PitloomConfig`` field of the same name,
    except ``enrich`` -> ``enrich_local`` and ``content_type`` ->
    ``content_type_enabled``.

    Attributes:
        provenance: Replaces the config's whole provenance settings, not
            field by field: a field left at its default resets the
            config's value.
        max_source_metadata_bytes: Overrides that one provenance field and
            leaves the others as the config (or ``provenance``) set them.
            Applied after ``provenance``, so it wins over that object's own
            value. Checked by
            :func:`~pitloom.core.provenance.require_max_source_metadata_bytes`:
            ``0`` or at least 8, else ``ValueError`` (``TypeError`` for a
            value that is not an integer).
        max_model_extract_bytes: ``--max-model-extract-bytes``: the
            per-model ceiling of a wheel's AI model scan (the wheel's budget
            is four times it). Only a standalone wheel embed reads it; any
            other embed warns. Checked by
            :func:`require_model_extract_override` even there: at least 1,
            else ``ValueError`` (``TypeError`` for a value that is not an
            integer).
        max_download_bytes: ``--max-download-bytes``: the most bytes a
            PyPI URL target or each file of a Hugging Face repository
            downloads, or a Git URL target's checkout takes on disk. Only
            those targets read it (:func:`resolve_fetch_policy`); any other
            warns. Checked by
            :func:`require_download_override`: at least 1, else
            ``ValueError`` (``TypeError`` for a value that is not an
            integer).
        pretty: The embed path (``embed_wheel_sbom(overrides=...)``)
            always writes JCS-canonical JSON and warns that a given value
            has no effect, as it does for ``describe_relationship`` and
            ``update_id_registry`` (see
            :data:`pitloom.core.inert_options.INERT`).
        trust_model_files: ``--trust-model-files``: read a wheel's AI model
            files with every format reader, including those gated in a
            wheel. Like ``build_options``, no ``[tool.pitloom]`` cascade (a config must
            not opt in) and :func:`apply_overrides` never touches it; only a
            standalone wheel embed reads it, and any other embed warns.
        provenance_scan: ``--provenance-scan``: run the Model Provenance
            Kit on each local AI model folder (``True``, or a
            :class:`~pitloom.core.provenance_scan_options.ProvenanceScanOptions`);
            ``False`` or ``None`` runs it not. Like ``trust_model_files``,
            no ``[tool.pitloom]`` key sets it (a config must not opt in):
            :func:`apply_overrides` copies it to
            :attr:`~pitloom.core.config.PitloomConfig.provenance_scan`,
            which no configuration file sets.
        credentials: ``--accept-url-credential`` and
            ``--refuse-url-credentials``. Unlike every other field it adds to
            the config rather than replacing it: :func:`apply_overrides`
            unites its fingerprints with the config's
            ``accept-url-credentials``, and its ``refuse`` sets
            ``url_credentials`` to ``"refuse"`` (a policy without it leaves
            the config's mode), so a flag never drops a fingerprint the
            project accepts nor turns its refusal off.
        build_options: ``--allow-build`` and its companion flags (see
            :class:`~pitloom.core.build_options.BuildOptions`). No
            ``[tool.pitloom]`` cascade, and read by ``embed-wheel`` alone:
            :func:`apply_overrides` never touches it, and
            ``generate_project_sbom()`` takes its own ``build_options``
            parameter. It reaches the project-directory rescan of
            ``build_sbom_from_project_and_wheel()``, which only layers
            content-type and file-header extras onto the wheel's own file
            list, so enabling it on a project without a static discovery
            module runs a real PEP 517 build for those extras alone.
    """

    provenance: ProvenanceConfig | None = None
    enrich: bool | None = None
    extract_file_header: bool | None = None
    scan_model_usage: bool | None = None
    content_type: bool | None = None
    content_type_detector: str | None = None
    license_variant: str | None = None
    read_dependency_license_files: bool | None = None
    offline: bool | None = None
    pretty: bool | None = None
    describe_relationship: bool | None = None
    update_id_registry: bool | None = None
    max_source_metadata_bytes: int | None = None
    max_model_extract_bytes: int | None = None
    max_download_bytes: int | None = None
    trust_model_files: bool | None = None
    credentials: CredentialPolicy | None = None
    provenance_scan: ScanArgument = None
    build_options: BuildOptions = BuildOptions()

    def __post_init__(self) -> None:
        """Refuse a ``bool`` field given another type
        (``ConfigOverrides.pretty: must be True or False``): ``"false"`` is
        never read as either value.

        Raises:
            pitloom.messages.CodedTypeError: ``option-invalid``, also for a
                ``provenance_scan`` of another type than it takes.
        """
        check_bool_fields(self)
        provenance_scan_argument(self.provenance_scan)


def require_model_extract_override(value: object) -> int:
    """A ``max_model_extract_bytes`` keyword or override, checked by
    :func:`~pitloom.core.model_extract_limit.require_positive_ceiling`.

    Raises:
        TypeError: *value* is not an integer.
        ValueError: *value* is an integer below 1.
    """
    return require_positive_ceiling(value, Parameter("max_model_extract_bytes"))


def require_download_override(value: object) -> int:
    """A ``max_download_bytes`` keyword or override, checked by
    :func:`~pitloom.core.model_extract_limit.require_positive_ceiling`.

    Raises:
        TypeError: *value* is not an integer.
        ValueError: *value* is an integer below 1.
    """
    return require_positive_ceiling(value, Parameter("max_download_bytes"))


def load_config_file(path: Path, *, source: str = "--config") -> PitloomConfig:
    """Read ``[tool.pitloom]`` from an explicitly named config file.

    Unlike a target project's own config, a file the user named is a source
    that claimed to carry settings, so every failure raises instead of
    degrading to defaults. A relative ``id-registry`` or fragment path
    resolves against the file's own directory, so the config means the same
    thing whatever directory Pitloom runs from (as a project's own
    ``pyproject.toml`` already does).

    A file with no ``[tool.pitloom]`` table gives the defaults and one
    ``WARNING:``, since a wrong path would otherwise pass unnoticed. A
    relative ``id-registry`` resolves against the directory *path* names, not
    that of a symbolic link's target. *source* names the caller's option in
    that warning (``--config``, or ``pitloom_config`` for loom).

    Raises:
        FileNotFoundError: *path* is not a regular file (missing, or a
            directory). ``os.path.isfile`` never raises, on any Python
            version (see AGENTS.md on ``Path.exists()``).
        ValueError: the file is not UTF-8 (``file-unreadable/not-utf8``),
            not valid TOML (``config-malformed``), cannot be read
            (``file-unreadable``), or its settings are invalid
            (``config-invalid``): a
            :class:`~pitloom.messages.CodedValueError` naming *path*.
    """
    data = load_project_toml(path, kind="config file", use=CONFIG_USE)
    try:
        cfg = parse_pitloom_config(data, source=str(path), path=path)
    except InternalError:
        raise  # already named: not re-wrapped (an InternalError is a ValueError)
    except ValueError as exc:
        if code_of(exc) is None:
            # Every [tool.pitloom] key times a wrong type, NUL, huge integer
            # and empty value raises a coded error; only the type is named,
            # a value may hold a credential.
            raise InternalError(
                f"config file {quote_source(path)}: parse_pitloom_config "
                f"raised an uncoded {type(exc).__name__}"
            ) from None
        raise  # names the file already
    tool = data.get("tool")
    if not isinstance(tool, dict) or not isinstance(tool.get("pitloom"), dict):
        emit(
            log,
            OPTION_NO_EFFECT,
            logging.WARNING,
            line=CONFIG_NO_TABLE_LINE,
            file=path,
            option=source,
        )
    # Every relative path in the file means the same thing wherever
    # Pitloom runs: it resolves against the file's own directory.
    config_dir = Path(path).absolute().parent
    if cfg.id_registry is not None and not Path(cfg.id_registry).is_absolute():
        cfg = dataclasses.replace(
            cfg, id_registry=GivenPath(config_dir / cfg.id_registry, cfg.id_registry)
        )
    return dataclasses.replace(
        cfg,
        fragments=[
            dataclasses.replace(fragment, base_dir=str(config_dir))
            for fragment in cfg.fragments
        ],
    )


#: The :class:`ConfigOverrides` fields copied as given, each to its
#: :class:`~pitloom.core.config.PitloomConfig` field.
_PLAIN_OVERRIDES = {
    "enrich": "enrich_local",
    "extract_file_header": "extract_file_header",
    "scan_model_usage": "scan_model_usage",
    "content_type": "content_type_enabled",
    "content_type_detector": "content_type_detector",
    "license_variant": "license_variant",
    "read_dependency_license_files": "read_dependency_license_files",
    "offline": "offline",
    "pretty": "pretty",
    "describe_relationship": "describe_relationship",
    "update_id_registry": "update_id_registry",
}


def apply_overrides(cfg: PitloomConfig, overrides: ConfigOverrides) -> PitloomConfig:
    """Layer one run's explicit overrides onto *cfg*.

    A field left ``None`` defers to *cfg*; anything else wins, including a
    value that happens to equal the built-in default (``0``/``False`` are
    explicit choices, not absences -- see AGENTS.md's ``None``/absent vs
    ``[]``/``{}`` rule).

    Raises:
        ValueError: if the *resulting* content-type detector is not one of
            :data:`~pitloom.core.config.VALID_CONTENT_TYPE_DETECTORS`, or its
            licence variant not one of
            :data:`~pitloom.core.licence_settings.LICENSE_VARIANTS`. The
            effective value is what gets checked, not just the override, so
            a hand-built :class:`~pitloom.core.config.PitloomConfig` cannot
            smuggle an invalid one past a caller that overrode nothing.
    """
    changes: dict[str, Any] = {}
    if overrides.provenance is not None:
        # Every ProvenanceConfig field maps to PitloomConfig.provenance_<name>;
        # a field without one fails in dataclasses.replace() below, never
        # silently. Fields are read from the class, so a subclass's extras
        # are ignored.
        for prov_field in dataclasses.fields(ProvenanceConfig):
            changes[f"provenance_{prov_field.name}"] = getattr(
                overrides.provenance, prov_field.name
            )
    for name, config_name in _PLAIN_OVERRIDES.items():
        value = getattr(overrides, name)
        if value is not None:
            changes[config_name] = value
    if overrides.max_source_metadata_bytes is not None:
        changes["provenance_max_source_metadata_bytes"] = (
            require_max_source_metadata_bytes(overrides.max_source_metadata_bytes)
        )
    if overrides.max_model_extract_bytes is not None:
        changes["max_model_extract_bytes"] = require_model_extract_override(
            overrides.max_model_extract_bytes
        )
    if overrides.max_download_bytes is not None:
        changes["max_download_bytes"] = require_download_override(
            overrides.max_download_bytes
        )
    if overrides.credentials is not None:
        changes.update(_united_credentials(cfg, overrides.credentials))
    if overrides.provenance_scan is not None:
        changes["provenance_scan"] = provenance_scan_argument(overrides.provenance_scan)
    merged = dataclasses.replace(cfg, **changes)
    _require_valid_content_type_detector(merged.content_type_detector)
    require_license_variant(merged.license_variant)
    return merged


def _united_credentials(
    cfg: PitloomConfig, credentials: CredentialPolicy
) -> dict[str, Any]:
    """The credential fields of *cfg* with *credentials* added: the union of
    the fingerprints (sorted, each once), and the ``refuse`` mode when
    either refuses."""
    united = cfg.credential_policy.union(credentials)
    return {
        "accept_url_credentials": tuple(sorted(united.accepted)),
        "url_credentials": MODE_REFUSE if united.refuse else MODE_WARN,
    }


def resolve_standalone_config(
    pitloom_config: PitloomConfig | None, overrides: ConfigOverrides
) -> PitloomConfig:
    """The config for a target with no project of its own (a wheel, an
    installed environment, a model file, a wheel embedded without a project
    directory).

    Only explicit sources apply: *overrides*, then *pitloom_config* (an
    explicitly named config), then the built-in defaults. Nothing is read
    from the current directory or from beside the target -- either may
    belong to an unrelated project.
    """
    return apply_overrides(pitloom_config or PitloomConfig(), overrides)


def resolve_fetch_policy(
    pitloom_config: PitloomConfig | None,
    *,
    offline: bool | None = None,
    max_download_bytes: int | None = None,
    check_url: Callable[[str], None] | None = None,
) -> RemoteFetchPolicy:
    """The :class:`~pitloom.core.fetch_policy.RemoteFetchPolicy` of one
    fetch from a Git URL, a PyPI URL or a Hugging Face repository, made here
    alone so that every surface (each CLI command, each library call)
    resolves the same one for the same inputs.

    *offline* (``--offline``) and *max_download_bytes*
    (``--max-download-bytes``) win; else *pitloom_config*'s ``offline`` and
    ``max-download-bytes`` (an explicitly named config: a fetched project's
    own is never read); else not offline, and
    :data:`~pitloom.core.model_extract_limit.DEFAULT_MAX_DOWNLOAD_BYTES`.
    *check_url* is the caller's address policy (no config sets one).

    Raises:
        TypeError: *max_download_bytes* is not an integer.
        ValueError: *max_download_bytes* is an integer below 1, or the
            config's value is not an integer of at least 1.
    """
    cfg = resolve_standalone_config(
        pitloom_config,
        ConfigOverrides(offline=offline, max_download_bytes=max_download_bytes),
    )
    return RemoteFetchPolicy(
        max_bytes=require_max_download_bytes(
            cfg.max_download_bytes, Parameter("PitloomConfig.max_download_bytes")
        ),
        offline=cfg.offline,
        check_url=check_url,
    )


def overrides_without(
    overrides: ConfigOverrides, inert: Iterable[str]
) -> ConfigOverrides:
    """*overrides* with each option named in *inert* cleared: the ones
    :func:`pitloom.core.inert_options.settle_inert` said have no effect on
    the target (a name that is no field of it is left out). What was
    dropped is then not taken for a setting in force, as in the run record.

    An override checked by :func:`apply_overrides` alone is no longer
    checked once cleared: a caller that refuses an invalid value of an
    inert option checks it first."""
    names = {field.name for field in dataclasses.fields(overrides)}
    cleared: dict[str, Any] = dict.fromkeys(names.intersection(inert))
    return dataclasses.replace(overrides, **cleared)


def with_fetch_policy(
    pitloom_config: PitloomConfig | None, policy: RemoteFetchPolicy
) -> PitloomConfig:
    """*pitloom_config* (default: the built-in defaults) with the download
    cap *policy* fetched under: what the generator that reads the fetched
    files is given, so that its run record holds the cap in force."""
    return dataclasses.replace(
        pitloom_config or PitloomConfig(), max_download_bytes=policy.max_bytes
    )
