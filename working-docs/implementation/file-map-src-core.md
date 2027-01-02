---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom - source file map (`src/pitloom/core/`)

See also: [file-map-src.md](file-map-src.md) (the rest of `src/`, and the
conventions), [file-map.md](file-map.md) (the rest of the repository).

The format-neutral data models and the helpers every layer shares. Only
`models.py`, `license_individuals.py` and `relationship_class.py` import an SBOM
library (`spdx_python_model`). This lists the modules worth knowing before a
change, not every one: `git ls-files src/pitloom/core` does.

```text
src/pitloom/core/
├── _ai_model_format.py  # AiModelFormat and the model file suffixes
├── _licence_list_*.py  # Rows of the table of licence lists (licence_list.py reads it)
├── _discovery_child.py, _discovery_run.py, own_process.py, _own_process_*.py, _package_on_first_use.py  # File discovery, or any Pitloom function, in a process of its own
├── _project_code.py  # Whether a file discovery may run the project's own code
├── _config_keys.py  # Keys of [tool.pitloom] and the warning for any other key
├── _config_legacy.py  # Migration error checks and constants
├── _config_parse.py  # TOML parser for [tool.pitloom]
├── _config_parse_scan.py # File/model scanning keys (content-type, extract-file-header)
├── _config_read.py  # Leaf read primitives (bool/int/table/choice) for the parsers
├── _config_types.py  # Configuration dataclasses and type definitions
├── _inert_config_keys.py  # [tool.pitloom] keys a surface cannot act on
├── _models_wheel.py  # get_wheel_files(): discovery facade + shared per-file processing loop
├── _models_wheel_build_and_read.py  # --allow-build: build a real wheel, extract its files
├── _models_wheel_build_kill.py  # Kill the build's process tree
├── _models_wheel_build_subprocess.py # Run `python -m build` as a child tree with a timeout
├── _models_wheel_dispatch.py  # Backend dispatch: static module, build-and-read, Hatchling fallback
├── _models_wheel_flit.py  # flit-core-backed discover()
├── _models_wheel_hatchling.py  # Hatchling WheelBuilder-based discover()
├── _models_wheel_lock.py  # Reader/writer lock for backend file discovery
├── _models_wheel_pdm.py  # pdm-backend-backed discover()
├── _models_wheel_poetry.py  # poetry-core WheelBuilder-based discover()
├── _models_wheel_setuptools.py # setuptools static-config-based discover()
├── _models_wheel_setuptools_relay.py # setuptools' warnings relayed as tagged records
├── _models_wheel_unlistable.py  # Warn about project directories file discovery could not list
├── _models_wheel_types.py # IncludedFile, BackendDiscoverer protocol, shared helpers
├── _models_wheel_*.py  # Also: a temporary clone, the guard a discovery runs within, header fields, poetry-core's relay
├── ai_metadata.py  # AiModelMetadata; re-exports AiModelFormat
├── beside_licences.py  # The licences a model card states beside the file's
├── archive_member_names.py # zip_file_members()/archive_members(): member -> install location
├── archive_read_time.py  # ReadTime: the limit on the processor time of an archive's reads
├── archive_zip.py  # ArchiveZipFile: a wheel or .zip sdist, its index bounded before it is loaded
├── base_model*.py  # Base models a model states: reading a card, key, fold, conflict, caller-given
├── bounded_calls.py, bounded_run.py, timed_run.py, process_kill.py  # Calls and programs run within a limit
├── bounded_zip.py # BoundedZipFile: a ZIP to read, each member unpacked a piece at a time
├── build_options.py  # BuildOptions: --allow-build flags, validation, no-effect warnings
├── build_signals.py  # TerminationGuard: SIGTERM/SIGHUP cleanup of a build-and-read
├── canonical_json.py  # The one serialisation of JSON text embedded in an SBOM string
├── claim/  # The claim model: vocabularies, string and JSON record, parser, checks, source outcomes, conflict records
├── claim_entry.py, *_claims.py, *_entry.py  # Typed claims written as provenance entries
├── config.py  # PitloomConfig facade and re-exports
├── config_cascade.py  # ConfigOverrides + the one [tool.pitloom] cascade every surface resolves through; resolve_fetch_policy()
├── content_type_config.py # [tool.pitloom.content-type] settings
├── core_metadata_text.py  # METADATA/PKG-INFO that is not UTF-8: decode_core_metadata(), installed_files()
├── creation.py  # CreationMetadata (creator / timestamp)
├── credential_policy.py  # URL credential fingerprint; CredentialPolicy: which values a run accepts
├── dataset_hash.py  # Hash a dataset path: file SHA-256 or directory Merkle root
├── dataset_merge.py  # One dataset referenced more than once becomes one dataset
├── dataset_names.py  # When two dataset spellings are one dataset; the listing cap
├── dataset_metadata.py # DatasetMetadata
├── dataset_roles.py  # The role a model card's datasets play for the model
├── document.py  # DocumentModel (assembled, pre-serialisation)
├── enrich_config.py  # [tool.pitloom.enrich] / EnrichConfig
├── evidence.py  # Fact: a value with the basis of its claim; which basis wins where two are recorded
├── extra_gate.py  # The extras a requirement marker requires, read from its text
├── fetch_policy.py  # RemoteFetchPolicy: max_bytes, offline, check_url of a Git, PyPI or Hugging Face fetch
├── field_conflict.py, field_origin.py  # A field two sources state differently; where a value was stated
├── file_hash.py  # One chunked reader: SHA-256 and SHA-512 of a file, from one pass
├── file_identity.py  # Whether two paths are one file, by identity not spelling
├── file_names.py  # is_plain_file_name(), escape_file_name_part(): an SBOM file name is a name, not a path
├── frontmatter.py  # YAML frontmatter of a model or dataset card: the one delimiter rule
├── hub_areas.py  # Hugging Face URL first segments that name no model owner
├── hub_dataset_id.py, hub_model_url.py, hub_repo_id.py  # Hugging Face ids and URLs, read from their text
├── internal_error.py  # InternalError: a broken internal contract
├── iri.py  # Human name to IRI segment for an SPDX 3 identifier
├── lfs_pointer.py  # Git LFS pointer grammar, bounded read, run summary warning
├── lock_origin.py, locked_conflict.py, locked_hash.py  # Which lock gave the pins; several versions of one package; a digest
├── project_markers.py  # PROJECT_MARKERS, has_project_config(): what makes a folder a project
├── inert_options.py  # INERT: options a target kind can't act on; forward_options()
├── licence_list.py, licence_settings.py  # How a list of licences is read, by format; the settings of a licence reading
├── installed_packages.py  # the one lookup of an installed package an SBOM describes (loom env: of the active environment)
├── license_individuals.py  # The SPDX 3 named licence individuals Pitloom emits
├── model_extract_limit.py  # Validation of max-model-extract-bytes and max-dataset-hash-bytes
├── model_originators.py  # A model's originators: the names a source states
├── model_format_recognition.py, model_keys.py, model_media_type.py  # How a format was recognised; the provenance keys of a reader
├── model_parameters.py  # A model's parameter count: derived from shapes or stated
├── model_member.py  # MemberFile: one file a model consists of or is published with
├── model_stub.py  # The mark of a base-model stub, read by the ID registry
├── model_usage.py  # How a Python file uses an AI model file (UsageAccess)
├── models.py  # Deterministic UUIDs, Merkle root, SPDX ID generation facade
├── optional_libraries.py  # Optional libraries per step, extras, library-missing error
├── path_confine.py  # Confined open: a project's own files must lie inside it
├── path_probe.py  # Genuinely missing path vs present-but-inaccessible
├── placeholder_words.py, placeholder_merge.py, value_strength.py  # Placeholder, explicit none or real value, and merging by it
├── pep440.py  # Every PEP 440 version and specifier Pitloom parses (number length bounded)
├── pep508.py  # Every PEP 508 requirement and marker Pitloom parses
├── no_effect.py  # warn_no_effect(): the one "has no effect" WARNING: shape
├── requirements.py  # Requires-Dist strings of a built wheel: names canonicalised, extras tagged
├── _extra_expansion.py  # An extra naming the project's own extras, expanded: Expansion
├── project.py  # ProjectMetadata, ProjectFile
├── provenance.py  # ProvenanceConfig; the escapes of a provenance string and comment line, and their undoing
├── provenance_keys.py, provenance_scan_options.py, kit_report.py  # Keys of project fields; --provenance-scan; what a Model Provenance Kit run reported
├── run_route.py, run_settings.py, output_settings.py, invocation.py  # The settings of a run, as its run record lists them
├── scalar_text.py  # The one spelling of a scalar as text
├── purl.py  # pkg:huggingface and pkg:generic package URLs
├── quote_source.py  # Quote a path or file name for a message
├── untrusted_text.py  # Untrusted text shown to a reader, controls made visible
├── temp_dirs.py  # registered_temp_dir(): temp dirs removed via TerminationGuard
├── url_masking/  # URL credentials: masking, the detector, the temporary Git checkout (__init__.py: public functions; _detect.py: detector; _hits.py: what it reads; _mask.py: masker; _tokens.py: token shapes; _userinfo.py: user information rule; _loose.py: one written loosely; _split_tokens.py: a token with a tab or line break in it; _params.py: secret parameters; _auth_schemes.py, _headers.py: HTTP schemes and headers; _netloc.py: URL with no scheme; _normalise.py, _purl_parts.py, _boundary.py, _runs.py, _spaces.py: shared parts; _scan.py: masker's scanner; _urls.py: detector's URL scanner)
├── walk_rules.py  # Rules shared by every project file walk
├── warning_capture.py  # The one lock on Python's warning state; per-thread warning recorder
├── wheel_dist_info.py  # A wheel's own .dist-info: resolve_own_dist_info(), wheel_members(), open_wheel_zip(), NotAWheelError
└── wheel_metadata.py  # read_metadata_headers(): the headers of a wheel's METADATA
```
