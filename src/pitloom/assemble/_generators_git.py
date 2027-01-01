# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SBOM generator for a project or an AI model file in a remote Git
repository.

See also:
- :mod:`pitloom.assemble._generators` and
  :mod:`pitloom.assemble._model_generator` for the local generators it
  delegates to.
- :mod:`pitloom.extract.remote.git` for how the repository is fetched, and
  :mod:`pitloom.extract.remote.git_target` for what its SBOM describes.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pitloom._sbom_io import refuse_empty_output
from pitloom.assemble._generators import generate_project_sbom
from pitloom.assemble._generators_shared import settle_registry_update
from pitloom.assemble._model_generator import generate_model_sbom
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.build_options import REMOTE_REPOSITORY_REASON, BuildOptions
from pitloom.core.config import PitloomConfig
from pitloom.core.config_cascade import resolve_fetch_policy, with_fetch_policy
from pitloom.core.creation import CreationMetadata
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.current_dir import absolute_path
from pitloom.core.discovery_limit import one_run
from pitloom.core.git_state import GitState
from pitloom.core.given_path import GivenPath, given_spelling
from pitloom.core.inert_options import GIT_MODEL, forward_options, settle_configured
from pitloom.core.invocation import run_within
from pitloom.core.no_effect import warn_no_effect
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import ProvenanceConfig
from pitloom.enrich import without_scan
from pitloom.extract.model_target import AUTO, MODEL, PROJECT, ModelFile
from pitloom.extract.remote import refuse_hub_model_target
from pitloom.extract.remote.git import fetch_git_project
from pitloom.extract.remote.git_target import resolve_git_target
from pitloom.id_registry import IdRegistry
from pitloom.logging_config import configure_logging
from pitloom.messages import GIT_FRAME, emit
from pitloom.messages.config import (
    CONFIG_UNSAFE,
    CONFIG_UNSAFE_REMOTE_LINE,
    require_choice_argument,
    require_text_argument,
)
from pitloom.messages.targets import (
    HUB_MODEL_NOT_GIT_LINE,
)

log = logging.getLogger(__name__)

#: What a Git URL's SBOM can describe (``sbom_kind``).
GIT_SBOM_KINDS = frozenset({AUTO, PROJECT, MODEL})


def _git_model_sbom(
    url: str,
    model: ModelFile,
    licence_folder: Path | None,
    state: GitState | None,
    options: dict[str, Any],
) -> str:
    """The SBOM of *model*, a file of the checkout of *url* which resolved
    to *state*, with the licence files of *licence_folder*; each of *options*
    the model cannot use said once against *url*."""
    project_metadata = options.pop("project_metadata")
    if project_metadata is not None:
        warn_no_effect(
            url,
            ("project_metadata",),
            "for an AI model file (it is not a Python project)",
        )
    forwarded = forward_options(GIT_MODEL, url, generate_model_sbom, options)
    # Against the URL here: the callee would name the clone's file.
    forwarded["pitloom_config"] = settle_configured(
        GIT_MODEL, url, forwarded["pitloom_config"]
    )
    return generate_model_sbom(
        model.path,
        shown=model.shown,
        licence_folder=licence_folder,
        git_state=state,
        **forwarded,
    )


@run_within(one_run)
@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def generate_git_sbom(
    url: str,
    *,
    sbom_kind: str = AUTO,
    check_url: Callable[[str], None] | None = None,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    describe_relationship: bool | None = None,
    pitloom_config: PitloomConfig | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrich: bool | None = None,
    extract_file_header: bool | None = None,
    scan_model_usage: bool | None = None,
    content_type: bool | None = None,
    content_type_detector: str | None = None,
    license_variant: str | None = None,
    read_dependency_license_files: bool | None = None,
    offline: bool | None = None,
    max_download_bytes: int | None = None,
    trust_model_files: bool | None = None,
    update_id_registry: bool | None = None,
    use_lockfile: bool | None = None,
    build_options: BuildOptions = BuildOptions(),
    max_source_metadata_bytes: int | None = None,
    project_metadata: ProjectMetadata | None = None,
    credentials: CredentialPolicy | None = None,
) -> str:
    """Generate an SPDX 3 SBOM for the project or the AI model file at a Git
    URL.

    *url* is fetched as :func:`generate_git_project_sbom` describes, every
    option meaning what it means there. *sbom_kind* says what the SBOM
    describes (:func:`~pitloom.extract.remote.git_target.resolve_git_target`):

    - ``"auto"``: a model file the URL names (whatever the folder holds),
      else the folder's Python project, else the folder's one AI model file;
    - ``"project"``: the folder's project only;
    - ``"model"``: the named model file, else the folder's one model file.

    A model file of a clone, and each model file in its project's build
    file list, is read as a local one, except that a format whose reader a
    hostile file could crash or hang (fastText, GGUF, HDF5, ONNX, PyTorch)
    is listed without its own metadata, said in one ``INFO:`` per SBOM, unless
    *trust_model_files* (see :func:`generate_git_project_sbom`). A model
    file's messages name it by its path in the repository; an option a
    model SBOM cannot use warns once. *credentials*
    (:class:`~pitloom.core.credential_policy.CredentialPolicy`) adds to the
    credentials *pitloom_config* accepts.

    Raises:
        pitloom.messages.CodedTypeError: *url* or *sbom_kind* is no string
            (``option-invalid``).
        TypeError: *max_download_bytes* is not an integer
            (``option-invalid``).
        ValueError: *max_download_bytes* is an integer below 1, or the
            config's is not an integer of at least 1.
        pitloom.extract.remote.errors.RemoteSourceError: the repository could
            not be fetched, the named file is not in it
            (``git.path-not-found``), or ``git.no-project``.
        pitloom.messages.CodedValueError: *url* is empty or white space
            only, or *sbom_kind* is none of the three (``option-invalid``); a
            Hugging Face model URL (``target-wrong-format``, naming
            :func:`~pitloom.assemble.generate_model_sbom`) or a malformed
            one (``hf-url-invalid``), before any request or option warning
            (:func:`~pitloom.extract.remote.refuse_hub_model_target`); no
            model file to read
            (``model-wrong-format``, ``project-or-model-not-found``), several
            (``model-ambiguous``), or a Git LFS pointer (``lfs-pointer``).
        FileNotFoundError: *sbom_kind* is ``"project"`` and neither the
            folder nor one below it is a project, nor may a file of it be
            a model (``project-not-found``); not with *project_metadata*.
    """
    configure_logging()
    refuse_empty_output(output_path)
    require_text_argument(url, "url")
    require_choice_argument(sbom_kind, "sbom_kind", GIT_SBOM_KINDS, "one-of-sbom-kind")
    # A Hub model is refused before any option warns; the fetch checks it
    # again for a direct fetch_git_project() call.
    refuse_hub_model_target(url, line=HUB_MODEL_NOT_GIT_LINE)
    policy = resolve_fetch_policy(
        pitloom_config,
        offline=offline,
        max_download_bytes=max_download_bytes,
        check_url=check_url,
    )
    build_options.settle_not_applicable(url, REMOTE_REPOSITORY_REASON)
    if pitloom_config is not None:
        # The checkout is untrusted: no Model Provenance Kit is looked for
        # or run on it, also when a library caller's own config asks.
        pitloom_config = without_scan(pitloom_config)
    if isinstance(id_registry, (str, Path)):
        # A relative path means the caller's directory, not the checkout's;
        # a message still names it as given.
        id_registry = GivenPath(absolute_path(id_registry), given_spelling(id_registry))
    with fetch_git_project(
        url, policy=policy, trust_model_files=trust_model_files is True
    ) as checkout:
        with checkout.reading():
            target = resolve_git_target(
                checkout,
                sbom_kind,
                url,
                metadata_given=project_metadata is not None,
            )
            if target.model is not None:
                # The fetch consumed offline: the model read uses no network.
                return _git_model_sbom(
                    url,
                    target.model,
                    target.licence_folder,
                    checkout.state,
                    {
                        "output_path": output_path,
                        "creation_metadata": creation_metadata,
                        "pretty": pretty,
                        "describe_relationship": describe_relationship,
                        "pitloom_config": with_fetch_policy(pitloom_config, policy),
                        "id_registry": id_registry,
                        "provenance": provenance,
                        "enrich": enrich,
                        "extract_file_header": extract_file_header,
                        "scan_model_usage": scan_model_usage,
                        "content_type": content_type,
                        "content_type_detector": content_type_detector,
                        "license_variant": license_variant,
                        "read_dependency_license_files": read_dependency_license_files,
                        "update_id_registry": update_id_registry,
                        "use_lockfile": use_lockfile,
                        "max_source_metadata_bytes": max_source_metadata_bytes,
                        "project_metadata": project_metadata,
                        "credentials": credentials,
                    },
                )
            if pitloom_config is None:
                emit(
                    log,
                    CONFIG_UNSAFE,
                    logging.INFO,
                    line=CONFIG_UNSAFE_REMOTE_LINE,
                    frame=GIT_FRAME,
                )
            update_id_registry = settle_registry_update(
                update_id_registry, id_registry, pitloom_config, url
            )
            return generate_project_sbom(
                checkout.folder,
                output_path=output_path,
                creation_metadata=creation_metadata,
                pretty=pretty,
                describe_relationship=describe_relationship,
                project_metadata=project_metadata,
                pitloom_config=with_fetch_policy(pitloom_config, policy),
                id_registry=id_registry,
                provenance=provenance,
                enrich=enrich,
                extract_file_header=extract_file_header,
                scan_model_usage=scan_model_usage,
                content_type=content_type,
                content_type_detector=content_type_detector,
                license_variant=license_variant,
                read_dependency_license_files=read_dependency_license_files,
                offline=offline,
                update_id_registry=update_id_registry,
                use_lockfile=use_lockfile,
                max_source_metadata_bytes=max_source_metadata_bytes,
                credentials=credentials,
                git_state=checkout.state,
            )


@run_within(one_run)
@checked_bools
# pylint: disable-next=too-many-arguments,too-many-locals
def generate_git_project_sbom(
    url: str,
    *,
    check_url: Callable[[str], None] | None = None,
    output_path: Path | None = None,
    creation_metadata: CreationMetadata | None = None,
    pretty: bool | None = None,
    describe_relationship: bool | None = None,
    pitloom_config: PitloomConfig | None = None,
    id_registry: str | Path | IdRegistry | None = None,
    provenance: ProvenanceConfig | None = None,
    enrich: bool | None = None,
    extract_file_header: bool | None = None,
    scan_model_usage: bool | None = None,
    content_type: bool | None = None,
    content_type_detector: str | None = None,
    license_variant: str | None = None,
    read_dependency_license_files: bool | None = None,
    offline: bool | None = None,
    max_download_bytes: int | None = None,
    trust_model_files: bool | None = None,
    update_id_registry: bool | None = None,
    use_lockfile: bool | None = None,
    build_options: BuildOptions = BuildOptions(),
    max_source_metadata_bytes: int | None = None,
    project_metadata: ProjectMetadata | None = None,
    credentials: CredentialPolicy | None = None,
) -> str:
    """Generate a Source SPDX 3 SBOM for the project at a Git URL.

    *url* is a clone URL or the address of a repository web page, naming a
    branch, tag or commit and a folder (see
    :func:`~pitloom.extract.remote.git.fetch_git_project`, which fetches it).
    The repository is shallow-cloned into a temporary directory that is
    removed on return.

    *check_url* is called with every redirect target before it is requested
    (the caller's address policy; Pitloom does not check the URL itself).

    The repository is untrusted: its own ``[tool.pitloom]`` is ignored (a
    repository must not name host paths such as fragments or an ID registry)
    unless the caller passes *pitloom_config*, and its build backend is never
    run (a build flag in *build_options* warns once and has no effect). With
    *offline* (else *pitloom_config*'s ``offline``) true nothing is fetched
    (``git.offline``, ``offline-unusable``). The fetch is stopped once the
    checkout takes more disk than *max_download_bytes* (else
    *pitloom_config*'s ``max-download-bytes``, else 512 MiB;
    ``git.too-large``, ``over-cap``). The three resolve as every remote
    route resolves them
    (:func:`~pitloom.core.config_cascade.resolve_fetch_policy`).

    A model file of the repository in a format whose reader a hostile file
    could crash or hang (fastText, GGUF, HDF5, ONNX, PyTorch) is listed
    without its own metadata, with one ``INFO:`` (``reader-unsafe/remote``). With
    *trust_model_files* the caller vouches for the repository's model files
    and those readers run. Never set it from a request a third party can
    make (a service that takes repository URLs): a hostile file can crash
    or hang the process, and Ctrl-C cannot interrupt it. No configuration
    file can set it. When the folder
    holds no Python project but folders below it do, the failure names them
    (``git.no-project``); when it holds files that may be AI models instead,
    the failure says to ask for a model SBOM (:func:`generate_git_sbom`).

    Raises:
        pitloom.extract.remote.errors.RemoteSourceError: the repository could
            not be fetched, or ``git.no-project``.
        pitloom.messages.CodedTypeError: *url* is no string
            (``option-invalid``, from :func:`generate_git_sbom`).
        FileNotFoundError: The folder holds no Python project, no folder
            below it does and no file of it may be a model
            (``project-not-found``); not with *project_metadata*.
        ValueError: *url* is empty or white space only (``option-invalid``,
            from :func:`generate_git_sbom`), a Hugging Face model URL
            (``target-wrong-format``), or a malformed one
            (``hf-url-invalid``), from :func:`generate_git_sbom`.
    """
    configure_logging()
    return generate_git_sbom(
        url,
        sbom_kind=PROJECT,
        check_url=check_url,
        output_path=output_path,
        creation_metadata=creation_metadata,
        pretty=pretty,
        describe_relationship=describe_relationship,
        pitloom_config=pitloom_config,
        id_registry=id_registry,
        provenance=provenance,
        enrich=enrich,
        extract_file_header=extract_file_header,
        scan_model_usage=scan_model_usage,
        content_type=content_type,
        content_type_detector=content_type_detector,
        license_variant=license_variant,
        read_dependency_license_files=read_dependency_license_files,
        offline=offline,
        max_download_bytes=max_download_bytes,
        trust_model_files=trust_model_files,
        update_id_registry=update_id_registry,
        use_lockfile=use_lockfile,
        build_options=build_options,
        max_source_metadata_bytes=max_source_metadata_bytes,
        project_metadata=project_metadata,
        credentials=credentials,
    )
