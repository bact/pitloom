---
Created: 2026-08-11
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# API reference

Auto-generated from docstrings -- full signatures, parameter types, and
defaults for the same [Python API](python-api.md) surface that page
introduces narratively. Start there for how to use it; come here for the
exact call signature.

The functions and classes below check their path, file name, `bool`, byte cap
and choice arguments before they read, fetch or build anything. A value of the
wrong type raises `TypeError`
(`pretty="false"`: a `bool` parameter takes `True` or `False` only, so a
string never switches an option on); a value of the right type that the
parameter does not take, an empty ID registry path or SBOM file name
included, raises `ValueError`. Both carry the code `option-invalid` and name
the parameter (`pretty: must be True or False, got a string 'false'`), as
`loom` names the flag; see [message codes: options](message-codes-options.md).
An empty `project_dir=` raises `ValueError` the same way, and never reads
the current directory. An empty target path (`generate('')`,
`generate_wheel_sbom('')`) is a path that does not exist:
`FileNotFoundError`, code `input-not-found`. A URL argument
(`generate_git_sbom()`, `generate_git_project_sbom()`, `fetch_git_project()`,
`generate_pypi_sbom()`) that is not a string raises `TypeError`, and an
empty or blank one `ValueError`, both `option-invalid`.

## Generator functions

::: pitloom.assemble.generate

::: pitloom.assemble.generate_project_sbom

::: pitloom.assemble.generate_git_sbom

::: pitloom.assemble.generate_git_project_sbom

::: pitloom.assemble.generate_wheel_sbom

::: pitloom.assemble.generate_wheel_sbom_with_metadata

::: pitloom.assemble.generate_model_sbom

::: pitloom.assemble.generate_env_sbom

::: pitloom.assemble.generate_pypi_sbom

::: pitloom.assemble.generate_pypi_sbom_with_download

::: pitloom.assemble.PypiSbom

::: pitloom.assemble.enrich_model

## Git repositories

::: pitloom.extract.remote.fetch_git_project

::: pitloom.extract.remote.RemoteSourceError

## Wheel embedding

::: pitloom.embed.embed_wheel_sbom

::: pitloom.embed.embed_sbom_in_wheel

::: pitloom.embed.ConfigOverrides

::: pitloom.embed.EmbedFileCache

::: pitloom.embed.find_embedded_sbom

::: pitloom.embed.EmbeddedSbomLocation

::: pitloom.extract.wheel.wheel_identity

## Build options

::: pitloom.core.build_options.BuildOptions

## Fragment merging

::: pitloom.assemble.generate_merged_sbom

::: pitloom.assemble.merge_fragments

::: pitloom.assemble.project_document_id

::: pitloom.assemble.FragmentMergeError

## Tracking decorator

`loom.run` is the `Run` class below (`run = Run`) -- use it as a
decorator or a context manager, as shown on the [Python API: tracking
decorator](python-api-tracking.md) page.

::: pitloom.loom.Run

::: pitloom.loom.set_model

::: pitloom.loom.use_model

::: pitloom.loom.set_model_hyperparameters

::: pitloom.loom.add_dataset

::: pitloom.loom.add_validation_dataset

::: pitloom.loom.add_input_dataset

::: pitloom.loom.add_output_dataset

## Creation metadata

::: pitloom.core.creation.CreationMetadata

::: pitloom.core.creation.Creator

::: pitloom.core.creation.Tool

::: pitloom.core.creation.VALID_CREATOR_TYPES

::: pitloom.core.creation.resolve_source_date_epoch

## Settings

::: pitloom.core.config.PitloomConfig

::: pitloom.core.credential_policy.CredentialPolicy

::: pitloom.core.provenance_scan_options.ProvenanceScanOptions

## Provenance configuration

::: pitloom.core.provenance.ProvenanceConfig

::: pitloom.core.provenance.require_max_source_metadata_bytes

## Messages

::: pitloom.messages.code_of

::: pitloom.messages.trusted_message

::: pitloom.messages.Message

## ID registry

::: pitloom.id_registry.IdRegistry

::: pitloom.id_registry.IdRegistrySession

::: pitloom.id_registry.resolve_registry

::: pitloom.id_registry.registry_base_dir

::: pitloom.id_registry.warn_claim_collision

::: pitloom.id_registry.persist_registry

::: pitloom.id_registry.save_registry

::: pitloom.id_registry.registry_key_for_path

::: pitloom.id_registry.type_id_prefix

::: pitloom.id_registry.model_name_key

::: pitloom.id_registry.RegistryEntry

::: pitloom.id_registry.DEFAULT_ID_REGISTRY_FILENAME
