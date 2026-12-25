# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generate the SBOM JSON a wheel embed writes: the early registry
resolve, the per-batch option settling, and the standalone (wheel-only)
or project-backed SBOM.

See also: :mod:`pitloom.embed` (the public embed API, which calls
:func:`_resolve_embed_registry` and :func:`_generate_embed_sbom_json`)
and :mod:`pitloom._embed_build_sbom` (the project-backed Build SBOM and
:class:`~pitloom._embed_build_sbom.EmbedFileCache`).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._embed_build_sbom import (
    EmbedFileCache,
    build_sbom_from_project_and_wheel,
)
from pitloom._sbom_format import read_given_sbom
from pitloom.assemble.spdx3.document import build as assemble_spdx3
from pitloom.core.build_options import (
    EXTERNAL_SBOM_REASON,
    NO_PROJECT_DIR_REASON,
    BuildOptions,
    target_settle_plan,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import (
    ConfigOverrides,
    apply_overrides,
    overrides_without,
    require_download_override,
    require_model_extract_override,
    resolve_standalone_config,
)
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.current_dir import absolute_path
from pitloom.core.document import DocumentModel
from pitloom.core.inert_options import (
    EMBED_PROJECT,
    EMBED_SBOM,
    EMBED_STANDALONE,
    INERT,
    configured_options,
    settle_configured,
    settle_inert,
)
from pitloom.core.models import merkle_root_of_files
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import option_name
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import require_max_source_metadata_bytes
from pitloom.core.run_route import run_settings_of
from pitloom.core.run_settings import model_readers_in_force
from pitloom.core.walk_rules import without_registry_copies
from pitloom.export._spdx3_credentials import check_graph_credentials
from pitloom.extract.authors import (
    AuthorSplit,
    warn_author_splits,
)
from pitloom.extract.binary import find_phantom_dependencies
from pitloom.extract.project import read_project
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.extract.wheel import wheel_document_identity
from pitloom.id_registry import (
    IdRegistry,
    registry_base_dir,
    registry_copy,
    resolve_registry,
)
from pitloom.messages import emit, overrides_route
from pitloom.messages.files import AGAIN_EMBED
from pitloom.messages.text import JSON_MALFORMED_BOM

log = logging.getLogger(__name__)

#: Why ``allow_mismatch`` does nothing for a generated SBOM.
_MISMATCH_NO_SBOM = "without {sbom} (a generated SBOM states the wheel's own identity)"


def _read_external_sbom(
    sbom_path: Path | str,
    credentials: CredentialPolicy,
    file_cache: EmbedFileCache | None = None,
) -> str:
    """The SBOM at *sbom_path* as written
    (:func:`~pitloom._sbom_format.read_given_sbom`), so what is embedded, and
    what ``-o`` copies, is the file. A dropped UTF-8 byte order mark is said
    with one ``WARNING:``: the embedded bytes differ from the file's. Refused,
    never rewritten, when a URL field, or any other string of the document
    read as a whole URL value (it was not written by Pitloom, so its keys
    need not be the compact names), holds a credential *credentials* does not accept
    (:func:`~pitloom.export._spdx3_credentials.check_graph_credentials`):
    warned of, or refused in its ``refuse`` mode.

    Raises:
        pitloom.messages.CodedValueError: ``credentials-unsafe/refused``
            (the ``refuse`` mode).
        pitloom.messages.CodedFileNotFoundError, ValueError: as
            :func:`~pitloom._sbom_format.read_given_sbom`.
    """
    given = read_given_sbom(sbom_path, again=AGAIN_EMBED)
    document = given.document
    graph = document.get("@graph", [document])
    # Beside the elements, what else the document holds (its @context, a
    # property next to @graph): embedded as written too.
    rest = {key: value for key, value in document.items() if key != "@graph"}
    if "@graph" in document and rest:
        graph = [*graph, rest]
    check_graph_credentials(graph, credentials, every_string=True)
    if given.dropped_bom and (
        file_cache is None or file_cache.first_use(("sbom-bom", str(sbom_path)))
    ):
        emit(log, JSON_MALFORMED_BOM, logging.WARNING, file=sbom_path)
    return given.text


def _resolve_embed_registry(
    project_dir: Path | str | None,
    pitloom_config: PitloomConfig | None,
    id_registry: str | Path | IdRegistry | None,
    credentials: CredentialPolicy | None = None,
) -> IdRegistry | None:
    """Resolve (and thereby validate) the registry
    :func:`~pitloom.embed.embed_wheel_sbom` would use, without needing
    ``wheel_metadata`` -- so a declared-but-bad registry can be caught
    before the wheel is read at all. Mirrors the two branches
    :func:`_generate_embed_sbom_json` resolves the registry in (standalone
    vs. project-backed). Raises :class:`ValueError` on a bad registry, as
    :func:`~pitloom.id_registry.resolve_registry` does.

    An explicit *id_registry* always wins, so the project's own config is
    never read for it (skips the peek entirely); it is loaded in the mode
    *credentials* (the run's flags) and *pitloom_config* give, and turned to
    the ``refuse`` mode later if the project's own config refuses
    (:func:`~pitloom.id_registry.resolve_registry`). Returns the resolved
    :class:`IdRegistry` (or ``None``) so the caller can feed it back in,
    short-circuiting :func:`_generate_embed_sbom_json`'s own resolve
    instead of loading the file a second time.
    """
    project = None if project_dir is None else absolute_path(project_dir).resolve()
    base_dir = None if project is None else registry_base_dir(project)
    flags = credentials or CredentialPolicy()
    if id_registry is not None:
        policy = (pitloom_config or PitloomConfig()).credential_policy.union(flags)
        return resolve_registry(
            id_registry, None, base_dir, refuse_credentials=policy.refuse
        )
    if pitloom_config is not None:
        cfg = pitloom_config
    elif project is None:
        cfg = PitloomConfig()
    else:
        # quiet=True: a discarded peek (only cfg.id_registry is used); the
        # project's metadata warnings come from the read that adopts its
        # authors (_adopt_project_authors).
        _, cfg, _ = read_project(
            project,
            include_locked_dependencies=False,
            include_installed_metadata=False,
            include_license_files=False,
            quiet=True,
            require_name=False,
        )
    return resolve_registry(
        None,
        cfg.id_registry,
        base_dir,
        refuse_credentials=cfg.credential_policy.union(flags).refuse,
    )


def _settle_build_options(
    build_options: BuildOptions,
    file_cache: EmbedFileCache | None,
    subject: object,
    reason: str | None = None,
) -> BuildOptions:
    """Settle *build_options* for one wheel: once per batch through
    *file_cache* when given (see :meth:`EmbedFileCache.settle`), else
    right here."""
    if file_cache is not None:
        return file_cache.settle(build_options, subject, reason)
    if reason is None:
        return build_options.settle(subject)
    return build_options.settle_not_applicable(subject, reason)


def warn_mismatch_flag(subject: object, file_cache: EmbedFileCache | None) -> None:
    """The one ``WARNING:`` that ``allow_mismatch`` has no effect without a
    given SBOM (only that one is checked against the wheel), once per batch
    through *file_cache* when given."""
    if file_cache is None or file_cache.first_use(("allow-mismatch", "no-sbom")):
        warn_no_effect(subject, (option_name("allow_mismatch"),), _MISMATCH_NO_SBOM)


#: The byte caps of :class:`ConfigOverrides` and their validators: an
#: invalid one is an error even where the target cannot use it.
_BYTE_CAPS: tuple[tuple[str, Callable[[object], int]], ...] = (
    ("max_source_metadata_bytes", require_max_source_metadata_bytes),
    ("max_model_extract_bytes", require_model_extract_override),
    ("max_download_bytes", require_download_override),
)


def _settle_embed_options(
    kind: str,
    subject: object,
    given: dict[str, object],
    overrides: ConfigOverrides,
    file_cache: EmbedFileCache | None,
) -> ConfigOverrides:
    """Warn about every option in *given* that *kind* cannot use,
    once per batch through *file_cache* when given, as
    :meth:`EmbedFileCache.settle` does for the build flags; before that,
    validate the byte caps (:data:`_BYTE_CAPS`). Returns
    *overrides* with the caps validated and every option *kind* cannot use
    cleared, so the per-wheel :func:`apply_overrides` finds nothing left to
    warn about and none is taken for a setting in force."""
    given_names = frozenset(name for name, value in given.items() if value is not None)

    def settle() -> None:
        settle_inert(kind, subject, given)

    def normalise(name: str, check: Callable[[object], int]) -> int | None:
        value = getattr(overrides, name)
        if value is None:
            return None
        return check(value)  # even if inert

    # The caps are checked first: an invalid one is an error, not an inert
    # warning. For each wheel, as the check says no line, and never keyed on
    # in *file_cache*: a value not checked yet may have no hash.
    caps = {name: normalise(name, check) for name, check in _BYTE_CAPS}
    if file_cache is None:
        settle()
    else:
        file_cache.once(("inert", kind, given_names), settle)
    return overrides_without(
        dataclasses.replace(
            overrides,
            max_source_metadata_bytes=caps["max_source_metadata_bytes"],
            max_model_extract_bytes=caps["max_model_extract_bytes"],
        ),
        INERT[kind],
    )


def _note_inert_config(
    kind: str,
    subject: object,
    cfg: PitloomConfig,
    given: dict[str, object],
    file_cache: EmbedFileCache | None,
) -> None:
    """One ``INFO:`` per ``[tool.pitloom]`` key of *cfg* set to ``true``
    that an embed cannot act on, unless the same option is *given*
    (that one has its own ``WARNING:``), once per batch through *file_cache*
    when given."""
    flagged = frozenset(name for name, value in given.items() if value is not None)
    # Not the subject: the wheel's name, of the first wheel of a batch.
    key = (str(given["project_dir"]), frozenset(configured_options(cfg)), flagged)
    if file_cache is None or file_cache.first_use(("inert-config", kind, *key)):
        settle_configured(kind, subject, cfg, flagged)


def _settle_project_build_options(
    build_options: BuildOptions, file_cache: EmbedFileCache | None, proj_root: Path
) -> BuildOptions:
    """*build_options* settled for *proj_root* when its target plan says to
    (:func:`~pitloom.core.build_options.target_settle_plan`), else as given."""
    settle, reason = target_settle_plan(proj_root)
    if not settle:
        return build_options
    return _settle_build_options(build_options, file_cache, proj_root, reason)


@overrides_route()
# pylint: disable-next=too-many-arguments
def _generate_embed_sbom_json(
    wheel_metadata: ProjectMetadata,
    *,
    wheel_path: Path,
    project_dir: Path | str | None,
    pitloom_config: PitloomConfig | None,
    sbom_path: Path | str | None,
    sbom_basename: str | None,
    creation_metadata: CreationMetadata | None,
    id_registry: str | Path | IdRegistry | None,
    overrides: ConfigOverrides,
    file_cache: EmbedFileCache | None = None,
    author_splits: list[AuthorSplit] | None = None,
) -> tuple[str, str | None]:
    """Resolve the SBOM JSON to embed and its effective basename.

    *author_splits*: the wheel ``Author``/``Author-email`` strings split
    into several entries, warned about only on a branch that uses the
    wheel's authors.

    *file_cache*: see :func:`~pitloom.embed.embed_wheel_sbom`'s own
    docstring -- passed through unchanged to
    :func:`build_sbom_from_project_and_wheel`, the only branch below that
    reaches file discovery at all.

    Runs on :func:`~pitloom.messages.overrides_route`: in the library, a
    line's action names a ``ConfigOverrides`` field, as
    :func:`~pitloom.embed.embed_wheel_sbom` takes its settings.
    """
    given = {
        **{
            field.name: getattr(overrides, field.name)
            for field in dataclasses.fields(ConfigOverrides)
        },
        "id_registry": id_registry,
        "creation_metadata": creation_metadata,
        "pitloom_config": pitloom_config,
        "project_dir": project_dir,
    }
    if sbom_path is not None:
        _settle_build_options(
            overrides.build_options,
            file_cache,
            wheel_metadata.name,
            EXTERNAL_SBOM_REASON,
        )
        _settle_embed_options(
            EMBED_SBOM, wheel_metadata.name, given, overrides, file_cache
        )
        # Only the run's own flags: ``pitloom_config`` and the project's
        # config have no effect on a given SBOM.
        credentials = overrides.credentials or CredentialPolicy()
        return _read_external_sbom(sbom_path, credentials, file_cache), sbom_basename

    if project_dir is None:
        _settle_build_options(
            overrides.build_options,
            file_cache,
            wheel_metadata.name,
            NO_PROJECT_DIR_REASON,
        )
        overrides = _settle_embed_options(
            EMBED_STANDALONE, wheel_metadata.name, given, overrides, file_cache
        )
        if pitloom_config is not None:
            _note_inert_config(
                EMBED_STANDALONE,
                wheel_metadata.name,
                pitloom_config,
                given,
                file_cache,
            )
        cfg = resolve_standalone_config(pitloom_config, overrides)
        warn_author_splits(author_splits or [])
        sbom_json = _build_sbom_standalone_wheel(
            wheel_path,
            wheel_metadata,
            cfg,
            creation_metadata or cfg.creation_metadata,
            resolve_registry(
                id_registry,
                cfg.id_registry,
                None,
                refuse_credentials=cfg.credential_policy.refuse,
            ),
            (file_cache, overrides.trust_model_files is True),
        )
        return sbom_json, sbom_basename or cfg.used_sbom_basename()

    proj_root = absolute_path(project_dir).resolve()
    # This is the one branch that reaches file discovery, so settle a
    # stray no_isolation/timeout (and warn about it) before the
    # project-config read below, so a direct embed_wheel_sbom() caller
    # gets that warning ahead of any config-parse WARNING:. The quiet
    # peek in _resolve_embed_registry never warns.
    settled_build_options = _settle_project_build_options(
        overrides.build_options, file_cache, proj_root
    )
    if pitloom_config is None:
        # Only [tool.pitloom] config is used here -- skip the lock/pin
        # cascade (embed-wheel is build-stage; a source-stage lock file's
        # resolved dependencies must never leak into an embedded SBOM) and
        # skip in-tree installed-metadata resolution (same build-stage
        # rationale, and this caller discards the metadata anyway). Quiet:
        # the metadata is discarded, so its warnings come from the read
        # that adopts the authors (_adopt_project_authors).
        _, cfg, _ = read_project(
            proj_root,
            include_locked_dependencies=False,
            include_installed_metadata=False,
            include_license_files=False,
            quiet=True,
            require_name=False,
        )
    else:
        cfg = pitloom_config

    overrides = _settle_embed_options(
        EMBED_PROJECT, proj_root, given, overrides, file_cache
    )
    _note_inert_config(EMBED_PROJECT, proj_root, cfg, given, file_cache)
    cfg = apply_overrides(cfg, overrides)
    sbom_json = build_sbom_from_project_and_wheel(
        proj_root,
        wheel_metadata,
        cfg,
        resolve_registry(
            id_registry,
            cfg.id_registry,
            registry_base_dir(proj_root),
            refuse_credentials=cfg.credential_policy.refuse,
        ),
        creation_metadata or cfg.creation_metadata,
        wheel_path=wheel_path,
        build_options=settled_build_options,
        file_cache=file_cache,
        author_splits=author_splits,
    )
    return sbom_json, sbom_basename or cfg.used_sbom_basename()


def _build_sbom_standalone_wheel(
    wheel_path: Path,
    wheel_metadata: ProjectMetadata,
    cfg: PitloomConfig,
    creation_metadata: CreationMetadata,
    registry: IdRegistry | None,
    batch: tuple[EmbedFileCache | None, bool],
) -> str:
    """Build the SBOM for a wheel embedded with no source project directory.

    *batch*: the :class:`~pitloom.embed.EmbedFileCache` (``None`` outside a
    batch) and whether the wheel's models are read with every reader
    (``--trust-model-files``).

    *cfg* holds only explicit settings (an explicitly named config and the
    per-run overrides); nothing is borrowed from the current directory. The
    AI models are the ones inside the wheel. A batch (the cache in *batch*)
    hints at ``--scan-model-usage`` once, from the first wheel that has
    models, and likewise says once per format that a gated model was listed
    without metadata.
    """
    file_cache, trust = batch
    files = without_registry_copies(
        wheel_metadata.files,
        registry_copy(registry),
        warn=lambda: file_cache is None or file_cache.registry_warning_due(),
    )
    ai_models = scan_wheel_for_ai_models(
        wheel_path,
        scan_usage=cfg.scan_model_usage is True,
        usage_hint=lambda: (
            cfg.scan_model_usage is None
            and (
                file_cache is None
                or file_cache.first_use(("scan-usage-hint", "standalone"))
            )
        ),
        max_bytes=cfg.max_model_extract_bytes,
        trust=trust,
        gate_hint=lambda fmt: (
            file_cache is None or file_cache.first_use(("gate-hint", str(fmt)))
        ),
    )
    doc = DocumentModel(
        project=wheel_metadata.replace_with_fresh_containers(files=files),
        creation_metadata=creation_metadata,
        ai_models=ai_models,
        phantom_dependencies=find_phantom_dependencies(files),
        **wheel_document_identity(wheel_metadata, wheel_path),
    )
    exporter = assemble_spdx3(
        doc,
        merkle_root=merkle_root_of_files(files),
        sbom_type=spdx3.software_SbomType.analyzed,
        registry=registry,
        identity_info_due=(
            file_cache.identity_info_due if file_cache is not None else None
        ),
        **cfg.assemble_options,
        run_settings=run_settings_of(
            cfg,
            EMBED_STANDALONE,
            has_registry=registry is not None,
            build_options=None,
            model_readers=model_readers_in_force(trust),
        ),
    )
    return exporter.to_json(pretty=False, credentials=cfg.credential_policy)
