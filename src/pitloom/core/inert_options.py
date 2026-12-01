# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which options a target cannot act on, and the one place that says so.

Every SBOM surface accepts more options than every target can use: the CLI
parent parser offers the same flags to each subcommand, and
:func:`pitloom.assemble.generate` accepts the union of its delegates'
parameters. An option given for a target that cannot use it gets one
``WARNING: Options: <subject>: <flag> has no effect <reason>``, never a
silent drop (AGENTS.md "no silent deviations").

:data:`INERT` is keyed by *target kind*, not by command, so ``loom wheel``,
``loom generate x.whl`` and ``generate("x.whl")`` share one row and one
wording. :func:`forward_options` enforces "exactly once" structurally: the
layer that drops a parameter warns about it, and a parameter its callee
accepts is left for the callee to settle.

No leading underscore: imported by :mod:`pitloom.assemble`,
:mod:`pitloom._embed_generate`, :mod:`pitloom.cli` and
:mod:`pitloom.extract.scanner`.

See also: :mod:`pitloom.core.no_effect` (the message shape) and
:mod:`pitloom.core.build_options` (the same idea for the build flags).
"""

from __future__ import annotations

import dataclasses
import inspect
import logging
import os
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pitloom.core.build_options import EXTERNAL_SBOM_REASON, NO_PROJECT_DIR_REASON
from pitloom.core.internal_error import InternalError
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.option_names import PARAM_TO_FLAG, option_name

if TYPE_CHECKING:
    from pitloom.core.config import PitloomConfig

# Target kinds. One kind per distinct set of options a target can act on.
PROJECT = "project"
SDIST = "sdist"
WHEEL = "wheel"
ENV = "env"
GIT = "git"
#: An AI model file at a Git URL (the file it names, or its folder's one).
GIT_MODEL = "git_model"
#: The wheel, or the sdist, of a release named by a PyPI URL.
PYPI_WHEEL = "pypi_wheel"
PYPI_SDIST = "pypi_sdist"
MODEL_FILE = "model_file"
HF = "hf"
ENRICH = "enrich"
ENRICH_STANDALONE = "enrich_standalone"
EMBED_PROJECT = "embed_project"
EMBED_STANDALONE = "embed_standalone"
EMBED_SBOM = "embed_sbom"
HOOK = "hook"

_NO_FILE_SCAN = (
    "for this target (file headers and content types are read from a "
    "project directory only)"
)
_SDIST_FILE_SCAN = (
    "for an sdist archive target (files come from the archive's own listing)"
)
_SDIST_NO_MODELS = (
    "for an sdist archive target (AI models are scanned in a project directory "
    "or a wheel only)"
)
_SDIST_NO_ENRICH = (
    "for an sdist archive target (AI models are enriched in a project directory only)"
)
_WHEEL_NO_ENRICH = (
    "for a wheel target (its AI models are not enriched: no README or "
    "model card is read from an archive)"
)
_ENV_NO_MODEL_SCAN = (
    "for an installed environment (AI model files are not scanned here yet)"
)
_MODEL_NO_USAGE = "for a model target (there are no Python files here to reference it)"
_FRAGMENT_NO_USAGE = (
    "for an enrichment fragment (scan usage when generating the base SBOM instead)"
)
_NO_MODELS = "for this target (it has no AI models to enrich)"
_NO_KIT = (
    "for this target (a provenance report applies to the AI models of a local "
    "project, a local model file or a Hugging Face model only)"
)
_HF_NO_SCAN = (
    "for a Hugging Face model (the Model Provenance Kit is run on a local "
    "model directory only)"
)
_GIT_NO_SCAN = (
    "for a Git URL target (the Model Provenance Kit would load the weights of "
    "an untrusted clone; run it on a local copy you trust)"
)
_NO_LOCKFILE = (
    "for this target (no lock-file concept applies to env/wheel/"
    "model-file/Hugging-Face targets)"
)
_SDIST_NO_LOCKFILE = "for an sdist archive target (an archive has no lock/pin cascade)"
_FRAGMENT_NO_LOCKFILE = (
    "without {enrich_project_dir} (no base document identity is computed)"
)
_NO_HARVEST = "for this target (it never writes ids back to a registry)"
_MODEL_NO_DEPENDENCIES = (
    "for a model file (no files or dependencies here for a content-type "
    "method to steer)"
)
#: Said only when neither enrichment nor a provenance scan is on: enrichment
#: looks the declared base models up on the Hub, the kit may ask it too.
_MODEL_NO_NETWORK = (
    "for a local model file without enrichment or a provenance scan (nothing "
    "else here uses the network)"
)
_HF_NO_REGISTRY = "for a Hugging Face model (its ids are not looked up in a registry)"
_FRAGMENT_NO_DESCRIBE = (
    "for an enrichment fragment (describe relationships when generating "
    "the base SBOM instead)"
)
_FRAGMENT_NO_SOURCE_METADATA = (
    "for an enrichment fragment (it carries no source-metadata annotation)"
)
_EMBED_CANONICAL = (
    "for a wheel-embedded SBOM (always written as RFC 8785 canonical JSON)"
)
_EMBED_NO_DESCRIBE = (
    "for a wheel-embedded SBOM (relationship descriptions are not embedded)"
)

_HOOK_NO_DESCRIBE = (
    "for the Hatchling build hook (relationship descriptions are not written)"
)
_HOOK_NO_HARVEST = (
    "for the Hatchling build hook (a build never writes ids back to the source tree)"
)

_NOT_A_WHEEL = "for this target (it reads AI model files from a built wheel only)"
_NO_READER_GATE = (
    "for this target (it lifts the reader gate of a built wheel or of a Git "
    "URL's clone only)"
)
_PROJECT_IS_DIR = (
    "for a project directory target (its files are keyed below that directory)"
)
_GIT_PROJECT_DIR = "for a remote repository (its checkout is the project directory)"
_PYPI_PROJECT_DIR = (
    "for a PyPI URL target (the file was not built from a directory here)"
)
_NOT_A_DOWNLOAD = (
    "for this target (only a PyPI URL, a Git URL or a Hugging Face target downloads)"
)
#: Said only when enrichment is off: with it on, the Hub cards of the
#: declared base models of the target's AI models are downloaded under it.
_NOT_A_DOWNLOAD_UNLESS_ENRICHED = (
    "for this target without enrichment (only a PyPI URL, a Git URL or a "
    "Hugging Face target downloads; enrichment downloads the Hugging Face "
    "cards of declared base models)"
)
_NOT_AN_ARCHIVE = (
    "for this target (it keys the files of an sdist or a wheel below their "
    "project directory only)"
)
_EMBED_PROJECT_MODELS = (
    "with {project_dir} (AI models are read from the project, not the wheel)"
)

_FILE_SCAN = ("extract_file_header", "content_type")
#: The options that steer only the scan of AI model files inside a wheel.
_WHEEL_MODEL_SCAN = ("trust_model_files", "max_model_extract_bytes")
_NO_EXTRACT_ROW = {"max_model_extract_bytes": _NOT_A_WHEEL}
_NO_GATE_ROW = {"trust_model_files": _NO_READER_GATE}
_NOT_A_WHEEL_ROW = {**_NO_GATE_ROW, **_NO_EXTRACT_ROW}
#: Options no wheel-embedded SBOM can use, however it is embedded
#: (``embed-wheel`` or ``wheel --embed``).
_EMBED_COMMON: dict[str, str] = {
    "pretty": _EMBED_CANONICAL,
    "describe_relationship": _EMBED_NO_DESCRIBE,
    "update_id_registry": _NO_HARVEST,
}
#: A model file read on its own, local or in a Git URL's clone (the gate of
#: the clone's file is lifted by ``trust_model_files``, so it is not here).
_MODEL_FILE_ROW: dict[str, str] = {
    **_NO_EXTRACT_ROW,
    **dict.fromkeys(_FILE_SCAN, _NO_FILE_SCAN),
    "content_type_method": _MODEL_NO_DEPENDENCIES,
    "scan_model_usage": _MODEL_NO_USAGE,
    "update_id_registry": _NO_HARVEST,
}

_ENRICH_ROW: dict[str, str] = {
    **_NOT_A_WHEEL_ROW,
    **dict.fromkeys(_FILE_SCAN, _NO_FILE_SCAN),
    "describe_relationship": _FRAGMENT_NO_DESCRIBE,
    "content_type_method": _MODEL_NO_DEPENDENCIES,
    "max_source_metadata_bytes": _FRAGMENT_NO_SOURCE_METADATA,
    "scan_model_usage": _FRAGMENT_NO_USAGE,
    "update_id_registry": _NO_HARVEST,
}

_SDIST_ROW: dict[str, str] = {
    **_NOT_A_WHEEL_ROW,
    **dict.fromkeys(_FILE_SCAN, _SDIST_FILE_SCAN),
    "enrich": _SDIST_NO_ENRICH,
    "provenance_report": _SDIST_NO_ENRICH,
    "provenance_scan": _SDIST_NO_ENRICH,
    "scan_model_usage": _SDIST_NO_MODELS,
    "use_lockfile": _SDIST_NO_LOCKFILE,
}
_WHEEL_ROW: dict[str, str] = {
    **dict.fromkeys(_FILE_SCAN, _NO_FILE_SCAN),
    "enrich": _WHEEL_NO_ENRICH,
    "provenance_report": _NO_KIT,
    "provenance_scan": _NO_KIT,
    "use_lockfile": _NO_LOCKFILE,
}

#: :data:`INERT` but the download cap's entries.
_ROWS: dict[str, dict[str, str]] = {
    PROJECT: {**_NOT_A_WHEEL_ROW, "project_dir": _PROJECT_IS_DIR},
    GIT: {
        **_NO_EXTRACT_ROW,
        "project_dir": _GIT_PROJECT_DIR,
        "provenance_report": _NO_KIT,
        "provenance_scan": _GIT_NO_SCAN,
    },
    SDIST: _SDIST_ROW,
    WHEEL: _WHEEL_ROW,
    # A downloaded file is read as the local one; only the cap is its own.
    PYPI_WHEEL: {**_WHEEL_ROW, "project_dir": _PYPI_PROJECT_DIR},
    PYPI_SDIST: {**_SDIST_ROW, "project_dir": _PYPI_PROJECT_DIR},
    ENV: {
        **_NOT_A_WHEEL_ROW,
        **dict.fromkeys(_FILE_SCAN, _NO_FILE_SCAN),
        "enrich": _NO_MODELS,
        "provenance_report": _NO_MODELS,
        "provenance_scan": _NO_MODELS,
        "scan_model_usage": _ENV_NO_MODEL_SCAN,
        "use_lockfile": _NO_LOCKFILE,
        "project_dir": _NOT_AN_ARCHIVE,
    },
    MODEL_FILE: {
        **_MODEL_FILE_ROW,
        **_NO_GATE_ROW,
        "offline": _MODEL_NO_NETWORK,
        "use_lockfile": _NO_LOCKFILE,
        "project_dir": _NOT_AN_ARCHIVE,
    },
    # The fetch consumes offline; the folder is no project of its own.
    GIT_MODEL: {
        **_MODEL_FILE_ROW,
        "provenance_scan": _GIT_NO_SCAN,
        "use_lockfile": _NO_LOCKFILE,
        "project_dir": _NOT_AN_ARCHIVE,
    },
    HF: {
        **_MODEL_FILE_ROW,
        **_NO_GATE_ROW,
        "id_registry": _HF_NO_REGISTRY,
        "provenance_scan": _HF_NO_SCAN,
        "use_lockfile": _NO_LOCKFILE,
        "project_dir": _NOT_AN_ARCHIVE,
    },
    ENRICH: _ENRICH_ROW,
    ENRICH_STANDALONE: {**_ENRICH_ROW, "use_lockfile": _FRAGMENT_NO_LOCKFILE},
    HOOK: {
        "describe_relationship": _HOOK_NO_DESCRIBE,
        "update_id_registry": _HOOK_NO_HARVEST,
    },
    EMBED_PROJECT: {
        **_EMBED_COMMON,
        "trust_model_files": _EMBED_PROJECT_MODELS,
        "max_model_extract_bytes": _EMBED_PROJECT_MODELS,
    },
    EMBED_STANDALONE: {
        **_EMBED_COMMON,
        **dict.fromkeys(
            (*_FILE_SCAN, "enrich", "provenance_report", "provenance_scan"),
            NO_PROJECT_DIR_REASON,
        ),
    },
    EMBED_SBOM: {
        **dict.fromkeys(
            (
                *_FILE_SCAN,
                "enrich",
                "provenance_report",
                "provenance_scan",
                "scan_model_usage",
                *_WHEEL_MODEL_SCAN,
                "content_type_method",
                "max_source_metadata_bytes",
                "offline",
                "id_registry",
                "creation_metadata",
                "pitloom_config",
                "project_dir",
            ),
            EXTERNAL_SBOM_REASON,
        ),
        # The given file is embedded as is: nothing -- not even formatting
        # -- is regenerated, so the embed-only reasons would be wrong.
        **dict.fromkeys(_EMBED_COMMON, EXTERNAL_SBOM_REASON),
    },
}


#: The target kinds a fetch caps (``max_download_bytes``): a PyPI URL's
#: download, a Git URL's checkout, a Hugging Face repository's files.
_DOWNLOADS = (PYPI_WHEEL, PYPI_SDIST, GIT, GIT_MODEL, HF)
#: The local target kinds whose AI models may be enriched, so whose fetch
#: options act with enrichment on: the caller settles them only with it off
#: (:func:`~pitloom.core.config_cascade.enrichment_requested`).
_ENRICHED_LOCALLY = (PROJECT, MODEL_FILE, EMBED_PROJECT)
#: The kinds that always enrich (``loom enrich``): the cap always acts.
_ALWAYS_ENRICHED = (ENRICH, ENRICH_STANDALONE)


def _download_reason(kind: str) -> str:
    """Why ``max_download_bytes`` has no effect for *kind*."""
    if kind in _ENRICHED_LOCALLY:
        return _NOT_A_DOWNLOAD_UNLESS_ENRICHED
    return _NOT_A_DOWNLOAD


#: Target kind -> {parameter: reason it has no effect there}. Only a PyPI
#: URL, a Git URL or a Hugging Face target downloads: the download cap is
#: inert for every other but the hook, which has no flag and settles only
#: :func:`configured_options` (no cap among them), an enrichment fragment
#: (:data:`_ALWAYS_ENRICHED`: its base model cards are downloaded), and a
#: local target whose AI models are enriched (:data:`_ENRICHED_LOCALLY`:
#: the caller does not give it to :func:`settle_inert` then).
INERT: dict[str, dict[str, str]] = {
    kind: (
        row
        if kind in (*_DOWNLOADS, *_ALWAYS_ENRICHED, HOOK)
        else {**row, "max_download_bytes": _download_reason(kind)}
    )
    for kind, row in _ROWS.items()
}

#: The parameters of :data:`_EMBED_COMMON`, for a caller that embeds by
#: another route than :func:`pitloom.embed.embed_wheel_sbom`.
EMBEDDED_SBOM_PARAMS = tuple(_EMBED_COMMON)


def project_target_kind(target: Path) -> str:
    """:data:`SDIST` for an archive *target* of the project generator, else
    :data:`PROJECT` (a directory, or nothing: the caller says it is
    missing). ``os.path.isfile``, which never raises (a name too long
    raises from ``Path.is_file`` on Python 3.10-3.13)."""
    return SDIST if os.path.isfile(target) else PROJECT


def settle_inert(
    kind: str,
    subject: object,
    given: Mapping[str, object],
    *,
    configured: bool = False,
) -> frozenset[str]:
    """Warn once per parameter in *given* that *kind* cannot act on, and
    return their names so the caller drops them, each named as the surface
    that runs spells it (:func:`~pitloom.core.option_names.option_name`).
    *configured*: *given* holds ``[tool.pitloom]`` keys
    (:func:`configured_options`), said at ``INFO`` and named by their TOML key,
    not options the caller gave (a ``WARNING``).

    A value of ``None`` means "not given" and is skipped; ``False`` and
    ``0`` are explicit choices and count (AGENTS.md's ``None``/absent vs
    ``[]``/``{}`` rule). Within one call, warnings follow :data:`PARAM_TO_FLAG`
    order, so the output does not depend on the caller's mapping order; options
    settled by different layers (see :func:`forward_options`) warn in
    layer order.

    Raises:
        KeyError: *kind* is not a key of :data:`INERT`.
    """
    row = INERT[kind]
    inert = [
        param
        for param in PARAM_TO_FLAG
        if param in row and given.get(param) is not None
    ]
    for param in inert:
        warn_no_effect(
            subject,
            (option_name(param, configured=configured),),
            row[param],
            level=logging.INFO if configured else logging.WARNING,
        )
    return frozenset(inert)


def configured_options(config: PitloomConfig) -> dict[str, object]:
    """The options *config* (``[tool.pitloom]``) sets to ``true`` that a
    surface cannot act on, for :func:`settle_inert` with ``configured``.
    Only a value the surface contradicts counts: ``false`` agrees with what
    it does, and an unset key (or the ``update-id-registry`` default) was
    never a choice."""
    explicit: dict[str, object] = {
        "describe_relationship": config.describe_relationship,
        "update_id_registry": (
            config.update_id_registry
            if "update-id-registry" in config.table_keys
            else None
        ),
    }
    return {name: True for name, value in explicit.items() if value is True}


def overridden_by_flags(config: PitloomConfig, names: Iterable[str]) -> PitloomConfig:
    """*config* without the :func:`configured_options` keys in *names*: a
    command-line flag that wins over the file, and that the caller already
    warned about, so the file's key is not noted again."""
    flagged = set(names)
    return dataclasses.replace(
        config,
        describe_relationship=(
            None if "describe_relationship" in flagged else config.describe_relationship
        ),
        table_keys=(
            config.table_keys - {"update-id-registry"}
            if "update_id_registry" in flagged
            else config.table_keys
        ),
    )


def forward_options(
    kind: str,
    subject: object,
    callee: Callable[..., Any],
    options: Mapping[str, Any],
) -> dict[str, Any]:
    """Split *options* into what *callee* accepts, returned for forwarding,
    and what it does not, settled here with :func:`settle_inert`.

    Which parameters *callee* accepts is read from its signature, so the
    layer that drops an option is always the one that warns about it, and
    one the callee accepts is left for the callee's own settling: every
    ignored option is reported exactly once however many layers it
    crosses.

    Raises:
        pitloom.core.internal_error.InternalError: *callee* does not
            accept a given option that
            :data:`INERT` does not declare inert for *kind* -- it would be
            dropped without a word, so this is a wiring bug, not user
            error. An option left ``None`` was not given and is dropped
            silently.
    """
    parameters = inspect.signature(callee).parameters
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        return dict(options)
    forwarded = {name: value for name, value in options.items() if name in parameters}
    dropped = {name: value for name, value in options.items() if name not in parameters}
    undeclared = sorted(
        name
        for name, value in dropped.items()
        if value is not None and name not in INERT[kind]
    )
    if undeclared:
        raise InternalError(
            f"{getattr(callee, '__name__', callee)}() does not accept "
            f"{', '.join(undeclared)}, which INERT[{kind!r}] does not declare"
        )
    settle_inert(kind, subject, dropped)
    return forwarded


__all__ = [
    "EMBED_PROJECT",
    "EMBED_SBOM",
    "EMBED_STANDALONE",
    "EMBEDDED_SBOM_PARAMS",
    "ENRICH",
    "ENRICH_STANDALONE",
    "ENV",
    "GIT",
    "GIT_MODEL",
    "HF",
    "HOOK",
    "INERT",
    "MODEL_FILE",
    "PARAM_TO_FLAG",
    "PROJECT",
    "PYPI_SDIST",
    "PYPI_WHEEL",
    "SDIST",
    "WHEEL",
    "configured_options",
    "forward_options",
    "overridden_by_flags",
    "project_target_kind",
    "settle_inert",
]
