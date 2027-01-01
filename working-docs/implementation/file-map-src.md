---
Created: 2026-11-26
Last-Modified: 2026-12-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom - source file map (`src/`)

See also: [file-map.md](file-map.md) (the rest of the repository; read it
first), [summary.md](summary.md).

The `src/pitloom/` part of the project file map, split out for size. Same
conventions as file-map.md: one line per module, a comment saying what it
holds.

```text
pitloom/
├── src/
│   └── pitloom/
│       ├── assemble/               # Layers 2+3 -- build DocumentModel + map to spec
│       │   ├── spdx3/  # SPDX 3 specific (future: spdx23, cyclonedx)
│       │   │   ├── _agents.py  # The one generic Agent per name (originators, supplier, dataset creators)
│       │   │   ├── _ai_base_model.py  # Base-model stub and descendantOf lineage
│       │   │   ├── _ai_base_model_identity.py  # Which base model an ai_AIPackage is, read from what it carries
│       │   │   ├── _ai_batches.py  # AI models of a project document in two batches: read, then formats with no reader
│       │   │   ├── _ai_lineage_ids.py  # Id prefixes of base-model stubs and lineage relationships
│       │   │   ├── _ai_member_files.py  # Member files of an AI model: File elements and contains / hasMetadata edges
│       │   │   ├── _ai_originators.py  # Model originators and supplier as Agents
│       │   │   ├── _ai_licence.py  # A model's declared licences, its card's too, and their record
│       │   │   ├── _ai_package.py  # AIPackage creation and optional field mapping
│       │   │   ├── _ai_registry_hits.py  # Each AI model's ai_AIPackage ID registry lookup and a document's hits
│       │   │   ├── _dep_groups.py  # Declared dependencies resolved and grouped into packages
│       │   │   ├── _dep_scope.py  # Edge kind of a dependency: required or optional (extras)
│       │   │   ├── _display_text.py  # Display text of an element from untrusted model data
│       │   │   ├── _document_conflicts.py  # Conflict Annotation per main-package field conflict
│       │   │   ├── _document_deployed.py  # Deployed-environment assembly
│       │   │   ├── _document_file_hits.py  # Registry hits for files and directories, before minting
│       │   │   ├── _document_files.py  # File-element assembly
│       │   │   ├── _document_lfs.py  # One WARNING per kind of Git LFS pointer in a document
│       │   │   ├── _document_locked_deps.py  # Locked-dependency dedup, conflicts, exact-version pins
│       │   │   ├── _document_enrichment.py  # Enrichment fragment of a model
│       │   │   ├── _document_main_package.py # Creation objects and the main package of a project SBOM
│       │   │   ├── _document_model.py  # Single-AI-model assembly
│       │   │   ├── _fragments_base_stubs.py  # An enrichment fragment's base models joined to those of the documents that hold the model
│       │   │   ├── _fragments_envelope.py  # SpdxDocument envelope of a merge output
│       │   │   ├── _fragments_equal.py  # Two JSON texts that say the same, in any spelling
│       │   │   ├── _fragments_evidence.py # A not_measured provenance entry that a merge made untrue
│       │   │   ├── _fragments_hashes.py  # Hash conflict test, same-name-different-hash warning
│       │   │   ├── _fragments_generated.py  # A fragment value replaces one generated from the model file
│       │   │   ├── _fragments_ids.py  # rename_id_clash: new id for a type or digest clash
│       │   │   ├── _fragments_licenses.py  # Licence unification for a fragment merge
│       │   │   ├── _fragments_model_names.py  # Base-document AI model name a fragment re-declares
│       │   │   ├── _fragments_props.py  # Property compare and merge helpers
│       │   │   ├── _fragments_read.py  # Read one SPDX 3 JSON-LD fragment file into an object set
│       │   │   ├── _fragments_refs.py  # Referential-integrity check of a merged graph
│       │   │   ├── _fragments_unify.py  # Fragment entity unification and deduplication
│       │   │   ├── _license_record.py  # Its Annotation, and a fragment's conclusion in it
│       │   │   ├── _license_elements.py  # The one place a licence value becomes a licence element
│       │   │   ├── _licensing_profiles.py  # Licensing profiles a graph needs in profileConformance
│       │   │   ├── _main_authors.py  # Main package authors as originatedBy Agents
│       │   │   ├── _package_ids.py  # Registry pre-resolution of packages
│       │   │   ├── _project_model_ids.py  # The id of each model in a project's SBOM, found without building it
│       │   │   ├── _reserved_ids.py  # Registry-held ids a document's mints skip
│       │   │   ├── _provenance_encoders.py  # Provenance encoder and payload builders
│       │   │   ├── ai.py  # AI model element assembly facade
│       │   │   ├── creation_info.py  # Shared CreationInfo construction
│       │   │   ├── dataset.py  # Dataset element assembly
│       │   │   ├── deps_installed.py # Installed-environment dependency tree mapping
│       │   │   ├── deps_license.py  # License element assembly
│       │   │   ├── deps_phantom.py  # Phantom (bundled binary) dependency assembly
│       │   │   ├── deps_pypi.py  # PyPI release-info lookups
│       │   │   ├── deps_originator.py # Originator resolution
│       │   │   ├── deps.py  # Dependency enrichment facade
│       │   │   ├── document.py  # Facade: build(DocumentModel) -> Spdx3JsonExporter
│       │   │   ├── fragments.py  # Fragment merging + unification provenance facade
│       │   │   ├── provenance.py  # Provenance Annotation builders/emitter facade
│       │   │   └── __init__.py
│       │   ├── _generators.py  # Project/sdist SBOM generator
│       │   ├── _generators_env.py  # Installed-environment (Deployed) SBOM generator
│       │   ├── _generators_git.py  # SBOM generator for a project or a model file in a remote Git repository (generate_git_sbom)
│       │   ├── _generators_merge.py  # Merged SBOM generator: a directory of fragments
│       │   ├── _generators_project_options.py # Options the project generator settles before its config
│       │   ├── _generators_shared.py # Helpers shared by every generator (_sync_registry)
│       │   ├── _generators_wheel.py # Built-wheel (Analyzed) SBOM generator
│       │   ├── _model_enrich.py # Model enrichment fragment generator (enrich_model), project document id
│       │   ├── _model_generator.py # Model SBOM generator (generate_model_sbom)
│       │   ├── _model_in_project.py # Which model of a project a file is, and its id there
│       │   ├── _model_local.py # Local model file read, hash and registry lookup both model generators share
│       │   └── __init__.py  # Public assemble facade and generate() entrypoint
│       ├── cli/                    # CLI: argparse, options, dispatch
│       │   ├── commands/  # One module per subcommand: _run_<verb>_command() + add_parser()
│       │   │   ├── _embed_wheel_batch.py # embed-wheel batch context, project-dir/registry resolution
│       │   │   ├── embed_wheel.py  # loom embed-wheel
│       │   │   ├── enrich.py  # loom enrich
│       │   │   ├── env.py  # loom env
│       │   │   ├── fragment.py  # loom fragment
│       │   │   ├── generate.py  # loom generate (smart entrypoint; -o required)
│       │   │   ├── merge.py  # loom merge
│       │   │   ├── _remote.py  # run_remote(): a Git URL for loom project, model and generate
│       │   │   ├── model.py  # loom model
│       │   │   ├── project.py  # loom project
│       │   │   ├── utils.py  # cli_error_handler decorator, wheel-glob path resolution
│       │   │   ├── validate_wheel.py  # loom validate-wheel
│       │   │   ├── verify_wheel.py  # loom verify-wheel
│       │   │   └── wheel.py  # loom wheel
│       │   ├── _id_entity.py  # Key and SHA-256 that id generate -e NAME:TYPE stores
│       │   ├── _id_target.py  # Where id generate/import write the registry; config hint
│       │   ├── constants.py  # Shared literals (.spdx3.json ext, source labels)
│       │   ├── id.py  # loom id generate|import
│       │   ├── kv_output.py  # print_kv(): KEY=VALUE stdout data lines; INFO: KEY=VALUE on stderr
│       │   ├── options.py  # add_*_argument()/warn_*() flag-definition helpers
│       │   ├── options_config.py  # args -> library kwargs/ConfigOverrides map; --config loading
│       │   ├── options_resolve.py  # CLI > --config > pyproject.toml > default resolution
│       │   ├── parser.py  # argparse tree: parent parser + every subcommand
│       │   ├── _parser_creation.py  # --creator-*, --creation-* and --no-creation-tool
│       │   ├── _parser_credentials.py  # --accept-url-credential, --refuse-url-credentials -> CredentialPolicy
│       │   └── verbose.py  # --verbose effective-options report (project targets only)
│       ├── core/                   # Format-neutral data models (no SBOM lib deps)
│       │   ├── _ai_model_format.py  # AiModelFormat and the model file suffixes
│       │   ├── _config_keys.py  # Keys of [tool.pitloom] and the warning for any other key
│       │   ├── _config_legacy.py  # Migration error checks and constants
│       │   ├── _config_parse.py  # TOML parser for [tool.pitloom]
│       │   ├── _config_parse_scan.py # File/model scanning keys (content-type, extract-file-header)
│       │   ├── _config_read.py  # Leaf read primitives (bool/int/table/choice) for the parsers
│       │   ├── _config_types.py  # Configuration dataclasses and type definitions
│       │   ├── _inert_config_keys.py  # [tool.pitloom] keys a surface cannot act on
│       │   ├── _models_wheel.py  # get_wheel_files(): discovery facade + shared per-file processing loop
│       │   ├── _models_wheel_build_and_read.py  # --allow-build: build a real wheel, extract its files
│       │   ├── _models_wheel_build_kill.py  # Kill the build's process tree
│       │   ├── _models_wheel_build_subprocess.py # Run `python -m build` as a child tree with a timeout
│       │   ├── _models_wheel_dispatch.py  # Backend dispatch: static module, build-and-read, Hatchling fallback
│       │   ├── _models_wheel_flit.py  # flit-core-backed discover()
│       │   ├── _models_wheel_hatchling.py  # Hatchling WheelBuilder-based discover()
│       │   ├── _models_wheel_lock.py  # Reader/writer lock for backend file discovery
│       │   ├── _models_wheel_pdm.py  # pdm-backend-backed discover()
│       │   ├── _models_wheel_poetry.py  # poetry-core WheelBuilder-based discover()
│       │   ├── _models_wheel_setuptools.py # setuptools static-config-based discover()
│       │   ├── _models_wheel_setuptools_relay.py # setuptools' warnings relayed as tagged records
│       │   ├── _models_wheel_unlistable.py  # Warn about project directories file discovery could not list
│       │   ├── _models_wheel_types.py # IncludedFile, BackendDiscoverer protocol, shared helpers
│       │   ├── ai_metadata.py  # AiModelMetadata; re-exports AiModelFormat
│       │   ├── beside_licences.py  # The licences a model card states beside the file's
│       │   ├── archive_member_names.py # zip_file_members()/archive_members(): member -> install location
│       │   ├── bounded_zip.py # BoundedZipFile: a ZIP to read, each member unpacked a piece at a time
│       │   ├── build_options.py  # BuildOptions: --allow-build flags, validation, no-effect warnings
│       │   ├── build_signals.py  # TerminationGuard: SIGTERM/SIGHUP cleanup of a build-and-read
│       │   ├── canonical_json.py  # The one serialisation of JSON text embedded in an SBOM string
│       │   ├── config.py  # PitloomConfig facade and re-exports
│       │   ├── config_cascade.py  # ConfigOverrides + the one [tool.pitloom] cascade every surface resolves through; resolve_fetch_policy()
│       │   ├── content_type_config.py # [tool.pitloom.content-type] settings
│       │   ├── core_metadata_text.py  # METADATA/PKG-INFO that is not UTF-8: decode_core_metadata(), installed_files()
│       │   ├── creation.py  # CreationMetadata (creator / timestamp)
│       │   ├── credential_policy.py  # URL credential fingerprint; CredentialPolicy: which values a run accepts
│       │   ├── dataset_hash.py  # Hash a dataset path: file SHA-256 or directory Merkle root
│       │   ├── dataset_merge.py  # One dataset referenced more than once becomes one dataset
│       │   ├── dataset_names.py  # When two dataset spellings are one dataset; the listing cap
│       │   ├── dataset_metadata.py # DatasetMetadata
│       │   ├── document.py  # DocumentModel (assembled, pre-serialisation)
│       │   ├── enrich_config.py  # [tool.pitloom.enrich] / EnrichConfig
│       │   ├── evidence.py  # Evidence levels of a recorded fact, and the one writer of their provenance segment
│       │   ├── extra_gate.py  # The extras a requirement marker requires, read from its text
│       │   ├── fetch_policy.py  # RemoteFetchPolicy: max_bytes, offline, check_url of a Git, PyPI or Hugging Face fetch
│       │   ├── file_hash.py  # One chunked reader: SHA-256 and SHA-512 of a file, from one pass
│       │   ├── file_identity.py  # Whether two paths are one file, by identity not spelling
│       │   ├── file_names.py  # is_plain_file_name(), escape_file_name_part(): an SBOM file name is a name, not a path
│       │   ├── frontmatter.py  # YAML frontmatter of a model or dataset card: the one delimiter rule
│       │   ├── hub_areas.py  # Hugging Face URL first segments that name no model owner
│       │   ├── internal_error.py  # InternalError: a broken internal contract
│       │   ├── iri.py  # Human name to IRI segment for an SPDX 3 identifier
│       │   ├── lfs_pointer.py  # Git LFS pointer grammar, bounded read, run summary warning
│       │   ├── project_markers.py  # PROJECT_MARKERS, has_project_config(): what makes a folder a project
│       │   ├── inert_options.py  # INERT: options a target kind can't act on; forward_options()
│       │   ├── installed_packages.py  # the one lookup of an installed package an SBOM describes (loom env: of the active environment)
│       │   ├── license_individuals.py  # The SPDX 3 named licence individuals Pitloom emits
│       │   ├── model_extract_limit.py  # Validation of max-model-extract-bytes and max-dataset-hash-bytes
│       │   ├── model_originators.py  # A model's originators: the names a source states
│       │   ├── model_parameters.py  # A model's parameter count: derived from shapes or stated
│       │   ├── model_member.py  # MemberFile: one file a model consists of or is published with
│       │   ├── model_stub.py  # The mark of a base-model stub, read by the ID registry
│       │   ├── model_usage.py  # How a Python file uses an AI model file (UsageAccess)
│       │   ├── models.py  # Deterministic UUIDs, Merkle root, SPDX ID generation facade
│       │   ├── optional_libraries.py  # Optional libraries per step, extras, library-missing error
│       │   ├── path_confine.py  # Confined open: a project's own files must lie inside it
│       │   ├── path_probe.py  # Genuinely missing path vs present-but-inaccessible
│       │   ├── pep440.py  # Every PEP 440 version and specifier Pitloom parses (number length bounded)
│       │   ├── pep508.py  # Every PEP 508 requirement and marker Pitloom parses
│       │   ├── no_effect.py  # warn_no_effect(): the one "has no effect" WARNING: shape
│       │   ├── requirements.py  # Requires-Dist strings of a built wheel: names canonicalised, extras tagged
│       │   ├── _extra_expansion.py  # An extra naming the project's own extras, expanded: Expansion
│       │   ├── project.py  # ProjectMetadata, ProjectFile
│       │   ├── provenance.py  # ProvenanceConfig, provenance-string parser, builders and sanitiser
│       │   ├── scalar_text.py  # The one spelling of a scalar as text
│       │   ├── purl.py  # pkg:huggingface and pkg:generic package URLs
│       │   ├── quote_source.py  # Quote a path or file name for a message
│       │   ├── untrusted_text.py  # Untrusted text shown to a reader, controls made visible
│       │   ├── temp_dirs.py  # registered_temp_dir(): temp dirs removed via TerminationGuard
│       │   ├── url_masking/  # URL credentials: masking, the detector, the temporary Git checkout (__init__.py: public functions; _detect.py: detector; _hits.py: what it reads; _mask.py: masker; _tokens.py: token shapes; _userinfo.py: user information rule; _loose.py: one written loosely; _split_tokens.py: a token with a tab or line break in it; _params.py: secret parameters; _scan.py: masker's scanner; _urls.py: detector's URL scanner)
│       │   ├── walk_rules.py  # Rules shared by every project file walk
│       │   ├── warning_capture.py  # The one lock on Python's warning state; per-thread warning recorder
│       │   ├── wheel_dist_info.py  # A wheel's own .dist-info: resolve_own_dist_info(), wheel_members(), open_wheel_zip(), WheelRefused
│       │   └── wheel_metadata.py  # read_metadata_headers(): the headers of a wheel's METADATA
│       ├── enrich/                 # Local README/model-card frontmatter enrichment
│       │   ├── _readme_licence.py  # The card's licence, beside the model file's own
│       │   ├── base.py  # Enricher protocol + run_enrichers_for_models()
│       │   └── readme.py  # README.md/MODEL_CARD.md YAML frontmatter enricher
│       ├── export/                 # Layer 4 -- serialise to physical format
│       │   ├── _spdx3_credentials/  # Warn of or refuse an SBOM whose URL-typed field holds a credential; __init__ re-exports
│       │   │   ├── _check.py  # check_graph_credentials(): warn/refuse/accept per policy, stale fingerprints
│       │   │   ├── _fields.py  # URL_FIELDS, REFERENCE_FIELDS, NOT_READ, Reading; statement/comment separators
│       │   │   ├── _find.py  # find_graph_credentials(), GraphFinding: the walk of fields and comments
│       │   │   ├── _hit.py  # read_hit(): the credential in one value
│       │   │   └── _statements.py  # statement_values(), pointer_text(): the strings of a JSON statement, each pointer masked
│       │   ├── hashes.py  # sha256_of, file_digests_of: read an element's SHA-256/SHA-512
│       │   ├── spdx3_describe.py  # One way to name an SPDX 3 element or value in a message
│       │   └── spdx3_json.py  # SPDX 3 JSON-LD serialiser
│       ├── extract/                # Layer 1 -- read sources
│       │   ├── ai_model/  # AI model extractors (crfsuite, fasttext, gguf, hdf5, hdf5_config, _keras_config_parts, keras, keras_config, keras_training_config, numpy, onnx, pytorch, pytorch_pt2, safetensors, reader, reader_requirements, network_formats, _reader_registry; unread_formats, directory_formats, format_roles, hf_config: formats recognised with no reader)
│       │   │   └── formats/  # Metadata-only format readers, stdlib only, no Pitloom import (pickle_walk, crfsuite)
│       │   ├── dataset/  # Dataset extractors (card, croissant, croissant_key, licence, reader)
│       │   ├── lock/  # Lockfile extractors (cascade, poetry, pdm, uv, pylock, pipfile, requirements, _common, _hash, etc.)
│       │   ├── project/  # Build backend & project metadata extractors (pyproject, poetry, pdm, flit, setuptools, sdist, hatchling, reader)
│       │   ├── remote/  # Remote sources (git, git_url, git_target, _git_* helpers, errors, huggingface, huggingface_dataset, huggingface_fetch, huggingface_field, _hub_config_fields, _hub_files, pypi*, _http_fetch/_http_errors/_http_credential/_http_watch)
│       │   ├── _author_parts.py  # Where a free-text author field is cut into entries
│       │   ├── _author_warnings.py  # WARNING: lines of the free-text author reading
│       │   ├── _core_metadata.py  # Shared RFC 822 Core-Metadata parsing helpers
│       │   ├── _interrupt_hold.py  # Bounded waiting for the undo of a capture block
│       │   ├── _json_io.py  # Shared raw-bytes JSON-file read
│       │   ├── _extract_utils.py  # Shared extraction utilities
│       │   ├── _file_headers.py  # SPDX-File* comment-header scanner
│       │   ├── _license_classify.py  # Classify a licence value; provenance notes for a rewrite
│       │   ├── _license.py  # Licence facade of the project readers (uses licenseid)
│       │   ├── _reader_log.py  # Capture of the log records an AI model reader emits
│       │   ├── _scanner_messages.py  # Text helpers for AI model scanner messages
│       │   ├── _license_codemeta.py  # The JSON of a codemeta.json, or the line why not
│       │   ├── _license_detect.py  # License file and metadata scanning of a project
│       │   ├── _license_resolve.py # A declared licence value read through licenseid.resolve
│       │   ├── _license_text_match.py, _license_texts_held.py # Licence text detection with licenseid's detector, each text once
│       │   ├── _licenseid_relay.py # What licenseid says, relayed as tagged records
│       │   ├── authors.py  # The one reading of a free-text author field, on every surface
│       │   ├── copyright_notices.py  # Copyright notices in a package's own licence files
│       │   ├── dependency_authors.py  # A dependency's originators from its author/maintainer fields
│       │   ├── binary.py  # Bundled third-party binary ("phantom dependency") detection
│       │   ├── env.py  # Deployed SBOM: installed-environment dependency tree
│       │   ├── env_left_out.py  # Deployed SBOM: the installed packages pipdeptree passes over
│       │   ├── _license_root_list.py  # Several License:: classifiers, each a declared licence
│       │   ├── _license_root_record.py, _license_root_sides.py, _license_root_statements.py, _license_ungraded.py  # The one conflict record of a package's licences
│       │   ├── card_licence.py  # The license of a model card, one or a list
│       │   ├── _beside.py, scan_candidates.py, _unread_entry.py  # Files beside a model; the scanner's candidate types; the entry of a format with no reader
│       │   ├── _model_directory.py, _model_directory_disk.py, _model_directory_walk.py, _scanner_wheel_directories.py  # A model that is a directory: recognition, bounded listing, wheel members
│       │   ├── _model_grouping.py, _model_grouping_attach.py, _model_scan_plan.py, _model_evidence.py, _model_folder.py  # Files of one folder judged to be one model, and the claim that says so
│       │   ├── model_target.py  # What a path, folder or Git folder names: a project or one model file (resolve_sbom_target)
│       │   ├── scanner.py  # AI model discovery policy: ModelCandidate, discover/attach passes
│       │   ├── scanner_project.py  # Project-directory producer for the AI model scanner
│       │   ├── scanner_wheel.py  # Built-wheel producer for the AI model scanner
│       │   ├── stderr_capture.py  # Per-thread capture of what third-party code writes to sys.stderr
│       │   ├── python_parse.py      # A project's own Python parsed with room on 3.10
│       │   ├── _usage_ast.py, _usage_attach.py, _usage_match.py, _usage_parse.py, _usage_paths.py, _usage_table.py  # AI model usage scan of Python files
│       │   └── wheel.py  # Analyzed SBOM: project metadata + file records from a built .whl
│       ├── id_registry/             # Loom ID registry (loom-id-registry.json)
│       │   ├── __init__.py  # Public API re-exports (IdRegistry, IdRegistrySession, resolve_registry)
│       │   ├── _ambiguous.py  # Names held by several elements of one document (never harvested)
│       │   ├── _counters.py  # id_counters: retired ids are never minted again (I8)
│       │   ├── _sbom_read.py  # Read an SPDX 3 SBOM for id import
│       │   ├── _format.py  # v3 file load/save, strict validation
│       │   ├── _generate.py  # index_files: `id generate` file and model indexing
│       │   ├── _harvest.py  # SBOM-element harvest helpers (_import_sbom_element)
│       │   ├── _persist.py  # save_registry, persist_registry, rebase and replay
│       │   ├── _registry.py  # IdRegistry class (typed table)
│       │   ├── _session.py  # IdRegistrySession: one document's first-claimant-wins lookups
│       │   ├── import_keys.py  # Keys `id import` writes entries under
│       │   ├── keys.py  # Loom ID registry keys: the one place every surface computes them
│       │   ├── _types.py  # Registry dataclasses, element keys, file traversal
│       │   └── resolve.py  # resolve_registry(id_registry, configured, base_dir)
│       ├── messages/               # Message catalogue: one module per family, emit() and the codes (url_credentials, _url_credentials: the credentials-unsafe family)
│       ├── plugins/                # Build-system integrations
│       │   ├── _hatch_config.py  # Validation of the [tool.hatch.build.hooks.pitloom] table
│       │   └── hatch.py  # Hatchling BuildHookInterface (PEP 770)
│       ├── __about__.py            # Package version (__version__)
│       ├── __init__.py
│       ├── __main__.py             # Thin entry point only: logging setup + args.func dispatch
│       ├── _embed_build_sbom.py    # embed-wheel Build SBOM: project rescan + wheel files, EmbedFileCache
│       ├── _embed_generate.py      # Embed SBOM JSON: registry peek, batch option settling, standalone/project branch
│       ├── _embed_given_sbom.py    # embed-wheel --sbom: read, credential check, once per batch
│       ├── _embed_stale.py         # Which earlier SBOMs a wheel embed replaces
│       ├── _embed_wheel.py         # Low-level ZIP rewriting: the embed itself
│       ├── _embed_wheel_checks.py  # Embed refusals: SBOM file name, .dist-info name, signed RECORD
│       ├── _embed_wheel_record.py  # Embed RECORD rewrite and ZIP entry timestamp
│       ├── _loom_caller.py         # Caller stack inspection and registry lookup helpers
│       ├── _loom_claims.py         # Claims of a loom run's caller and hyperparameters
│       ├── _loom_active_run.py     # Active-run state machine
│       ├── _loom_dataset.py        # Loom datasets: package plus contained file, hash, registry lookup
│       ├── _loom_model.py          # Loom models: declared, resolved and recorded at run exit
│       ├── _loom_dataset_meta.py  # What a loom dataset's own sources state about it
│       ├── _loom_dataset_keys.py   # Loom dataset registry keys and Hash comments (incl. LFS pointer oid)
│       ├── _toml_io.py             # Shared tomllib/tomli compat import + raw TOML-file read
│       ├── _embed_overlay.py  # What an embed takes from its project directory onto the wheel metadata
│       ├── _sbom_format.py  # SBOM format detection, recommended extensions, name/version cross-check
│       ├── _sbom_io.py  # Write SBOM text with LF endings and UTF-8 on every platform
│       ├── _wheel_sbom_location.py  # Locate an SBOM already embedded in a wheel (read-only)
│       ├── embed.py                # PEP 770 wheel embedding facade
│       ├── logging_config.py       # Shared INFO:/WARNING:/ERROR: stderr formatting (configure_logging)
│       ├── loom.py                 # ML tracking SDK facade (Run context manager / decorator)
│       └── py.typed                # PEP 561 marker
```
