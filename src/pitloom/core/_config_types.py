# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Type definitions and data structures for Pitloom configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple, TypedDict

from pitloom.core.bool_arguments import check_bool_fields
from pitloom.core.content_type_config import ContentTypeConfig, ContentTypeOverride
from pitloom.core.creation import CreationMetadata, Creator, Tool
from pitloom.core.credential_policy import (
    MODE_REFUSE,
    MODE_WARN,
    CredentialPolicy,
    require_mode,
)
from pitloom.core.enrich_config import EnrichConfig
from pitloom.core.file_names import (
    bare_sbom_base,
    checked_sbom_base,
    is_plain_file_name,
    warn_not_bare,
)
from pitloom.core.licence_settings import (
    DEFAULT_LICENSE_VARIANT,
    DEFAULT_READ_DEPENDENCY_FILES,
    LicenceSettings,
    require_license_variant,
)
from pitloom.core.model_extract_limit import (
    DEFAULT_MAX_DATASET_HASH_BYTES,
    DEFAULT_MAX_DOWNLOAD_BYTES,
    DEFAULT_MAX_MODEL_EXTRACT_BYTES,
    require_max_dataset_hash_bytes,
    require_max_download_bytes,
    require_max_model_extract_bytes,
)
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.provenance import (
    DEFAULT_PROVENANCE_SCHEMA,
    ProvenanceConfig,
    require_max_source_metadata_bytes,
    require_provenance_choices,
)
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.messages.config import (
    ConfigPlace,
    Parameter,
    invalid_type,
    invalid_value,
    require_path_argument,
)
from pitloom.messages.targets import is_empty_input

_DEFAULT_PROVENANCE_SCHEMA = DEFAULT_PROVENANCE_SCHEMA
VALID_CONTENT_TYPE_DETECTORS: frozenset[str] = frozenset(
    {"auto", "magika", "extension"}
)

#: Every boolean ``[tool.pitloom]`` key, by sub-table (``""`` is
#: ``[tool.pitloom]`` itself), in both spellings. A ``setup.cfg`` value is a
#: string; these tell its reader which keys to coerce as TOML would type them.
BOOL_KEYS: dict[str, frozenset[str]] = {
    "": frozenset(
        {
            "describe-relationship",
            "describe_relationship",
            "enrich",
            "extract-file-header",
            "offline",
            "pretty",
            "read-dependency-license-files",
            "scan-model-usage",
            "update-id-registry",
            "use-lockfile",
        }
    ),
    "content-type": frozenset({"enabled"}),
    "creation": frozenset({"no-creation-tool", "no_creation_tool"}),
}
#: Every integer ``[tool.pitloom]`` key, as :data:`BOOL_KEYS`.
INT_KEYS: dict[str, frozenset[str]] = {
    "": frozenset(
        {"max-dataset-hash-bytes", "max-download-bytes", "max-model-extract-bytes"}
    ),
    "provenance": frozenset({"max-source-metadata-bytes", "max_source_metadata_bytes"}),
}


def _require_valid_content_type_detector(value: str) -> None:
    """Refuse *value* unless it is a valid content-type detector.

    The one spelling of this check for every caller that takes a detector as
    a parameter rather than reading it from a ``[tool.pitloom]`` table;
    a table read reports the offending key's own path instead (see
    ``pitloom.core._config_read._require_choice``). Only a library caller
    reaches it: the TOML reader and the CLI's ``choices=`` refuse first.

    Raises:
        pitloom.messages.CodedTypeError: ``option-invalid``, *value* is
            not a string.
        pitloom.messages.CodedValueError: ``option-invalid``, a string
            that names no detector.
    """
    where = Parameter("content_type_detector")
    if not isinstance(value, str):
        raise invalid_type(where, "one-of-detector", value)
    if value not in VALID_CONTENT_TYPE_DETECTORS:
        raise invalid_value(where, "one-of-detector", got=value)


class ConfigSource(NamedTuple):
    """The configuration a value was read from."""

    #: As a line names it (the file; ``[tool.pitloom]`` for a mapping).
    shown: str
    #: What tells it from another of the same *shown* name (the hook names
    #: each project's ``pyproject.toml`` so): its real path on disk, else
    #: *shown*.
    key: str

    @classmethod
    def of(cls, shown: str, path: Path | None) -> ConfigSource:
        """The source *shown*, the file at *path* when it is one on disk."""
        return cls(shown, shown if path is None else os.path.realpath(path))


#: What loses to ``no-creation-tool = true``, and why it does nothing.
_CREATION_TOOL = "tool.pitloom.creation-tool"
_NO_TOOL_WINS = (
    "with tool.pitloom.creation.no-creation-tool = true, which wins: no "
    "creation tool is recorded"
)


class AssembleOptions(TypedDict):
    """The config-resolved settings ``build()`` takes as keyword arguments.

    See :attr:`PitloomConfig.assemble_options`.
    """

    provenance: ProvenanceConfig
    offline: bool
    content_type_detector: str
    licence_settings: LicenceSettings


@dataclass
class FragmentConfig:
    """Configuration for a single SBOM fragment source, from one entry in
    ``[tool.pitloom.fragment] files``.

    Attributes:
        path: Path to the fragment file, relative to the project directory
            (or to *base_dir*).
        describes: Optional, free-form label for what *part* this fragment's
            root element(s) play in a pipeline/system -- input for a
            *future* decision about which relationship type to emit
            between this fragment and the rest of the graph, when the
            merged elements' own types don't already make that obvious.
            Not validated against a fixed vocabulary (this list is
            examples, not a closed set) and not currently read by the
            merge itself -- purely descriptive until that later work
            lands. Recognised (but not enforced) values, grouped for
            clarity (both groups are the same axis -- "what part does
            this play" -- deliberately excluding a physical-format axis
            like "binary": an AI model file is usually also a binary
            artifact, so that would collide with ``"ai_model"``; and
            excluding provenance facts like "what environment built
            this", a different, still-deferred concern):

            Pipeline artifacts: ``"input_dataset"``, ``"output_dataset"``,
            ``"ai_model"`` (covers a training run's model output too --
            use ``description`` for that detail, no separate value
            needed), ``"software_package"``, ``"source"``.

            Pipeline processes: ``"training_script"``,
            ``"data_cleaning_script"``, ``"post_processing_script"``,
            ``"guardrail_safety_function"``.

            Not the ``relationship_type`` of
            ``pitloom.core.dataset_metadata.DatasetReference``, an SPDX
            ``RelationshipType`` name such as ``"trainedOn"``, and not a
            provenance term: a different taxonomy.
        description: Human-readable description of what the fragment covers.
        required: If True, a missing or unreadable fragment raises
            ``FragmentMergeError`` instead of the default warn-and-skip.
            Defaults to False.
        sha256: Optional expected SHA-256 hex digest of the fragment file,
            checked only by ``loom fragment list``, for display; not
            enforced during merge (roadmap: ``loom fragment sign``).
        link_to_main: Reserved for a future SPDX relationship type between
            the fragment's root element and the project's main package.
            Stored but not yet acted on anywhere.
        base_dir: The directory a relative *path* resolves against: that
            of the ``--config`` file it came from. ``None`` (a project's
            own config) means the project directory. *path* itself is
            kept as written, since it is recorded in the SBOM.
    """

    path: str
    describes: str | None = None
    description: str | None = None
    required: bool = False
    sha256: str | None = None
    link_to_main: str | None = None
    base_dir: str | None = None

    def __post_init__(self) -> None:
        """Refuse a ``bool`` field given another type.

        Raises:
            pitloom.messages.CodedTypeError: ``option-invalid``.
        """
        check_bool_fields(self)


@dataclass
# pylint: disable-next=too-many-instance-attributes
class PitloomConfig:
    """Settings from the ``[tool.pitloom]`` section of ``pyproject.toml``.

    All fields have safe defaults so that a project without a ``[tool.pitloom]``
    section works out of the box.  Adding new ``[tool.pitloom]`` options in
    future versions only requires adding a new field here with a default value.
    """

    fragments: list[FragmentConfig] = field(default_factory=list)
    pretty: bool = False
    describe_relationship: bool | None = None
    sbom_basename: str | None = None
    #: ``sbom-basename`` as given, and where, when Pitloom trims it: said only
    #: by the run that names a file with it (:meth:`used_sbom_basename`).
    sbom_basename_given: tuple[str, ConfigPlace | Parameter] | None = field(
        default=None, compare=False, repr=False
    )
    creators: list[Creator] = field(default_factory=list)
    tools: list[Tool] | None = None
    #: The configuration whose ``no-creation-tool = true`` won over its own
    #: ``creation-tool``: said only by the run that writes no creation tool
    #: for it (:meth:`used_tools`).
    tools_unused: ConfigSource | None = field(default=None, compare=False, repr=False)
    creation_datetime: str | None = None
    creation_comment: str | None = None
    id_registry: str | None = None
    update_id_registry: bool = True
    #: The keys the ``[tool.pitloom]`` table itself holds, as written, and
    #: not part of a config's equality: what tells a choice from a default
    #: (``update_id_registry`` is ``True`` either way), for a surface that
    #: ignores a key (:func:`pitloom.core.inert_options.configured_options`).
    table_keys: frozenset[str] = field(default=frozenset(), compare=False, repr=False)
    provenance_format: str = "both"
    provenance_schema: str = _DEFAULT_PROVENANCE_SCHEMA
    provenance_detail: str = "minimal"
    provenance_preserve_source_metadata: str = "auto"
    provenance_max_source_metadata_bytes: int = 0
    enrich_local: bool = False
    extract_file_header: bool = True
    #: ``None`` = never given (treated as off, but the scan hints at the flag).
    scan_model_usage: bool | None = None
    #: Ceiling on one AI model file copied out of a wheel to be read.
    max_model_extract_bytes: int = DEFAULT_MAX_MODEL_EXTRACT_BYTES
    #: Ceiling on the bytes one loom dataset hash reads (``loom.Run`` only).
    max_dataset_hash_bytes: int = DEFAULT_MAX_DATASET_HASH_BYTES
    #: Ceiling on a release file downloaded from PyPI (a PyPI URL target).
    max_download_bytes: int = DEFAULT_MAX_DOWNLOAD_BYTES
    content_type_enabled: bool = False
    content_type_detector: str = "auto"
    content_type_overrides: tuple[ContentTypeOverride, ...] = ()
    #: ``license-variant``: what is concluded where no variant is stated.
    license_variant: str = DEFAULT_LICENSE_VARIANT
    read_dependency_license_files: bool = DEFAULT_READ_DEPENDENCY_FILES
    offline: bool = False
    use_lockfile: bool = True
    #: ``accept-url-credentials``: fingerprints of URL field values let into
    #: the SBOM with their credential (:mod:`pitloom.core.credential_policy`).
    accept_url_credentials: tuple[str, ...] = ()
    #: ``url-credentials``: ``"warn"`` (write a credential found, with a
    #: ``WARNING:``) or ``"refuse"`` (write no SBOM while one is not accepted).
    url_credentials: str = MODE_WARN
    #: ``--provenance-scan``: run the Model Provenance Kit on each local AI
    #: model folder. No ``[tool.pitloom]`` key sets it, on purpose (a
    #: project's own config must not opt in to running a program that loads
    #: its weights): only :class:`~pitloom.core.config_cascade.ConfigOverrides`
    #: (the CLI flag, the library argument) does.
    provenance_scan: ProvenanceScanOptions | None = None

    def __post_init__(self) -> None:
        """Refuse a bad ``bool`` field, ``accept_url_credentials`` entry,
        ``url_credentials``, size, ``id_registry`` or ``sbom_basename`` when
        the config is built, as ``loom.Run`` refuses one, not at its first use.
        A ``sbom_basename`` with white space or a trailing ``.spdx3.json``
        keeps its base (:meth:`used_sbom_basename` says so); ``None`` is no
        name (the default), an empty one is refused.

        Raises:
            pitloom.messages.CodedTypeError: a ``bool`` field holds another
                type (``"false"`` is never read as either value), the mode
                is not a string, a size (``max_dataset_hash_bytes``,
                ``max_model_extract_bytes``, ``max_download_bytes``,
                ``provenance_max_source_metadata_bytes``) is not an integer,
                ``id_registry`` is not a path or ``sbom_basename`` not a
                string (``option-invalid``).
            ValueError: an entry is not a fingerprint, the mode is neither
                warn nor refuse, a size is one its option does not take,
                ``id_registry`` is given as empty (which :class:`pathlib.Path`
                would read as the current directory),
                or ``sbom_basename`` is empty or not a plain file name
                (``option-invalid``).
        """
        check_bool_fields(self)
        _ = self.credential_policy
        self._check_sizes()
        if self.id_registry is not None:
            require_path_argument(self.id_registry, "PitloomConfig.id_registry")
        if self.id_registry is not None and is_empty_input(self.id_registry):
            raise invalid_value(
                Parameter("PitloomConfig.id_registry"), "non-empty", got=""
            )
        base = self.sbom_basename
        if base is None:
            return
        where = Parameter("PitloomConfig.sbom_basename")
        if not isinstance(base, str):
            raise invalid_type(where, "file-name", base)
        if not base:
            raise invalid_value(where, "non-empty", got=base)
        if not is_plain_file_name(base):
            raise invalid_value(where, "file-name", got=base)
        self.sbom_basename = checked_sbom_base(base, where)
        if self.sbom_basename != base:
            self.sbom_basename_given = (base, where)

    def used_sbom_basename(self) -> str | None:
        """``sbom_basename``, for the run that names a file with it: a value
        trimmed when the config was read is said here
        (``sbom-name-invalid``), once per value, so a run that writes no file
        of this name (``-o``, ``loom id generate``) says nothing."""
        given = self.sbom_basename_given
        if given is not None and bare_sbom_base(given[0]) == self.sbom_basename:
            warn_not_bare(given[1], given[0])
        return self.sbom_basename

    def used_tools(self) -> list[Tool] | None:
        """``tools``, for the run that records them: a ``creation-tool`` that
        ``no-creation-tool = true`` won over is said here
        (``option-no-effect``), once per configuration, so a run whose
        ``--creation-tool`` or ``--no-creation-tool`` decides, or that writes
        no SBOM (``loom id generate``), says nothing."""
        lost = self.tools_unused
        if lost is not None and self.tools == []:
            warn_no_effect(lost.shown, (_CREATION_TOOL,), _NO_TOOL_WINS, once=lost.key)
        return self.tools

    def _check_sizes(self) -> None:
        """Refuse a size its option does not take; keep it as an ``int``."""
        for name, check in (
            ("max_model_extract_bytes", require_max_model_extract_bytes),
            ("max_dataset_hash_bytes", require_max_dataset_hash_bytes),
            ("max_download_bytes", require_max_download_bytes),
            ("provenance_max_source_metadata_bytes", require_max_source_metadata_bytes),
        ):
            size = check(getattr(self, name), Parameter(f"PitloomConfig.{name}"))
            setattr(self, name, size)

    @property
    def credential_policy(self) -> CredentialPolicy:
        """Return the CredentialPolicy of these settings.

        Raises:
            ValueError: an ``accept_url_credentials`` entry is not a
                fingerprint, or ``url_credentials`` is not ``"warn"`` or
                ``"refuse"`` (a config built in code is never parsed).
        """
        mode = require_mode(self.url_credentials, table=None)
        return CredentialPolicy(
            accepted=frozenset(self.accept_url_credentials),
            refuse=mode == MODE_REFUSE,
        )

    @property
    def provenance(self) -> ProvenanceConfig:
        """Return ProvenanceConfig constructed from current config settings.

        Raises:
            ValueError: ``provenance_format``, ``provenance_schema``,
                ``provenance_detail`` or
                ``provenance_preserve_source_metadata`` is not one the
                setting takes, or
                ``provenance_max_source_metadata_bytes`` is not ``0`` or a
                valid budget (``option-invalid``: a config built in code is
                never parsed).
        """
        require_provenance_choices(
            self.provenance_format,
            self.provenance_schema,
            self.provenance_detail,
            self.provenance_preserve_source_metadata,
            owner="PitloomConfig.provenance_",
        )
        require_max_source_metadata_bytes(
            self.provenance_max_source_metadata_bytes,
            Parameter("PitloomConfig.provenance_max_source_metadata_bytes"),
        )
        return ProvenanceConfig(
            format=self.provenance_format,
            schema=self.provenance_schema,
            detail=self.provenance_detail,
            preserve_source_metadata=self.provenance_preserve_source_metadata,
            max_source_metadata_bytes=self.provenance_max_source_metadata_bytes,
        )

    @property
    def content_type(self) -> ContentTypeConfig:
        """Return ContentTypeConfig constructed from current config settings."""
        return ContentTypeConfig(
            enabled=self.content_type_enabled,
            detector=self.content_type_detector,
            overrides=self.content_type_overrides,
        )

    @property
    def licence_settings(self) -> LicenceSettings:
        """Return LicenceSettings constructed from current config settings.

        Raises:
            pitloom.messages.CodedValueError: ``license_variant`` is not one
                the setting takes (``option-invalid``: a config built in
                code is never parsed; a :class:`TypeError` for no string).
        """
        return LicenceSettings(
            variant=require_license_variant(self.license_variant),
            read_dependency_files=self.read_dependency_license_files,
        )

    @property
    def assemble_options(self) -> AssembleOptions:
        """Return the settings a build-stage caller hands to
        :func:`pitloom.assemble.spdx3.document.build` as ``**kwargs``.

        One place to add a setting ``build()`` starts consuming, so a
        surface that already has a resolved config (the Hatchling hook,
        ``embed-wheel --project-dir``) cannot forget it. The run's own
        settings, for its run record, are made per route
        (:func:`pitloom.core.run_route.run_settings_of`).
        """
        return AssembleOptions(
            provenance=self.provenance,
            offline=self.offline,
            content_type_detector=self.content_type_detector,
            licence_settings=self.licence_settings,
        )

    @property
    def enrich(self) -> EnrichConfig:
        """Return EnrichConfig constructed from current config settings."""
        return EnrichConfig(
            local=self.enrich_local,
            provenance_scan=self.provenance_scan,
            offline=self.offline,
        )

    def used_creation_metadata(self) -> CreationMetadata:
        """The CreationMetadata of the current config settings, for the run
        that writes it (:meth:`used_tools`)."""
        return CreationMetadata(
            creators=self.creators,
            tools=self.used_tools(),
            creation_datetime=self.creation_datetime,
            creation_comment=self.creation_comment,
        )
