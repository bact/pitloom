---
Created: 2026-11-26
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom - source file map (`src/`)

See also: [file-map.md](file-map.md) (the rest of the repository; read it
first), [file-map-src-core.md](file-map-src-core.md) (`src/pitloom/core/`),
[summary.md](summary.md).

The `src/pitloom/` part of the project file map, split out for size. Same
conventions as file-map.md: a name, and a comment saying what it holds. Every
package is here; of its modules, those worth knowing before a change. A family
of private modules with one job has one line with a `*`. For the full list, run
`git ls-files src/pitloom`; the first line of a module's docstring says what it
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
│       │   │   ├── _ai_base_model_*.py  # Also: what a model states (_stated), several at once (_several), a fragment's amendment (_amend)
│       │   │   ├── _ai_batches.py  # AI models of a project document in two batches: read, then formats with no reader
│       │   │   ├── _ai_lineage_ids.py  # Id prefixes of base-model stubs and lineage relationships
│       │   │   ├── _ai_member_files.py  # Member files of an AI model: File elements and contains / hasMetadata edges
│       │   │   ├── _ai_originators.py  # Model originators and supplier as Agents
│       │   │   ├── _ai_licence.py  # A model's declared licences, its card's too, and their record
│       │   │   ├── _ai_package.py  # AIPackage creation and optional field mapping
│       │   │   ├── _ai_conflicts.py, _dataset_conflicts.py, _dep_conflicts.py, _conflict_written.py  # conflict/1 records of base models, datasets, dependencies, project fields
│       │   │   ├── _ai_variants.py  # hasVariant between serialisations of one model
│       │   │   ├── _ai_weight_match.py  # What a Model Provenance Kit run found, in SPDX 3
│       │   │   ├── _ai_registry_hits.py  # Each AI model's ai_AIPackage ID registry lookup and a document's hits
│       │   │   ├── _dep_groups.py  # Declared dependencies resolved and grouped into packages
│       │   │   ├── _dep_scope.py  # Edge kind of a dependency: required or optional (extras)
│       │   │   ├── _dep_*.py  # Also: a dependency's claims, name, hash, declared pin, installed version, version record
│       │   │   ├── _display_text.py  # Display text of an element from untrusted model data
│       │   │   ├── _display_text_elements.py  # The display escape of every element of a document
│       │   │   ├── _document_conflicts.py  # Conflict Annotation per main-package field conflict
│       │   │   ├── _document_deployed.py  # Deployed-environment assembly
│       │   │   ├── _document_file_hits.py  # Registry hits for files and directories, before minting
│       │   │   ├── _document_files.py  # File-element assembly
│       │   │   ├── _document_lfs.py  # One WARNING per kind of Git LFS pointer in a document
│       │   │   ├── _document_locked_deps.py  # Locked-dependency dedup, conflicts, exact-version pins
│       │   │   ├── _document_enrichment.py  # Enrichment fragment of a model
│       │   │   ├── _document_finish.py  # The last step every SBOM builder takes on its document
│       │   │   ├── _file_content_type.py, _file_header_claims.py  # A file's contentType, and the claims of its header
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
│       │   │   ├── _fragments_*.py  # Also, one job each: load, errors, conflicts and candidates, relationships, source outcomes, licence records, releases, hash index
│       │   │   ├── _license_record.py  # Its Annotation, and a fragment's conclusion in it
│       │   │   ├── _license_elements.py  # The one place a licence value becomes a licence element
│       │   │   ├── _license_conclusion.py, _license_relationship.py, _license_package_claims.py, _model_licences.py  # Declared and concluded licence relationships, and their provenance
│       │   │   ├── _licensing_profiles.py  # Licensing profiles a graph needs in profileConformance
│       │   │   ├── _main_authors.py  # Main package authors as originatedBy Agents
│       │   │   ├── _package_ids.py  # Registry pre-resolution of packages
│       │   │   ├── _project_model_ids.py  # The id of each model in a project's SBOM, found without building it
│       │   │   ├── _reserved_ids.py  # Registry-held ids a document's mints skip
│       │   │   ├── _provenance_encoders.py  # Provenance encoder and payload builders
│       │   │   ├── _provenance_*.py  # Also: artifact-metadata/1, the comment form, minimal detail, reading a fields/1 statement
│       │   │   ├── _run_record*.py, run_record_check.py  # The run record on the SpdxDocument: built, checked, opened and merged from fragments
│       │   │   ├── dataset_roles.py, model_derivations.py, model_matches.py, relationship_edges.py  # Word to relationship tables
│       │   │   ├── provenance_acquisition.py, provenance_git.py  # Provenance of a downloaded archive, and of a Git address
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
│       │   ├── _generators_pypi.py  # SBOM generator for a release named by a PyPI URL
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
│       │   │   ├── _remote_pypi.py  # A PyPI URL on the command line: download, then the wheel or sdist
│       │   │   ├── _fragment_claims.py, _spdx3_validation.py  # loom fragment validate: claim strings; running spdx3-validate
│       │   │   ├── model.py  # loom model
│       │   │   ├── project.py  # loom project
│       │   │   ├── utils.py  # cli_error_handler decorator, wheel-glob path resolution
│       │   │   ├── validate_wheel.py  # loom validate-wheel
│       │   │   ├── verify_wheel.py  # loom verify-wheel
│       │   │   └── wheel.py  # loom wheel
│       │   ├── _id_entity.py  # Key and SHA-256 that id generate -e NAME:TYPE stores
│       │   ├── _id_args.py, _path_args.py  # argparse type= callables of loom id and of path options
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
│       │   ├── _parser_licences.py  # Shared flags that steer how licences are read
│       │   └── verbose.py  # --verbose effective-options report (project targets only)
│       ├── core/                   # Format-neutral data models, shared helpers: see file-map-src-core.md
│       ├── enrich/                 # Local README/model-card frontmatter enrichment
│       │   ├── _readme_licence.py  # The card's licence, beside the model file's own
│       │   ├── _readme_*.py  # Also: the card's base models, datasets and claims
│       │   ├── provenance_kit/  # --provenance-scan: find, run and read Cisco's Model Provenance Kit, and write its claims
│       │   ├── base.py  # Enricher protocol + run_enrichers_for_models()
│       │   └── readme.py  # README.md/MODEL_CARD.md YAML frontmatter enricher
│       ├── export/                 # Layer 4 -- serialise to physical format
│       │   ├── _spdx3_credentials/  # Warn of or refuse an SBOM whose URL-typed field holds a credential; __init__ re-exports
│       │   │   ├── _check.py  # check_graph_credentials(): warn/refuse/accept per policy, stale fingerprints
│       │   │   ├── _conflicts.py, _mask.py, _pieces.py, _places.py, _unshown.py  # Values in conflict records and masked parameters
│       │   │   ├── _fields.py  # URL_FIELDS, REFERENCE_FIELDS, NOT_READ, Reading; statement/comment separators
│       │   │   ├── _find.py  # find_graph_credentials(), GraphFinding: the walk of fields and comments
│       │   │   ├── _hit.py  # read_hit(): the credential in one value
│       │   │   └── _statements.py  # statement_values(), pointer_text(): the strings of a JSON statement, each pointer masked
│       │   ├── hashes.py  # sha256_of, file_digests_of: read an element's SHA-256/SHA-512
│       │   ├── spdx3_describe.py  # One way to name an SPDX 3 element or value in a message
│       │   ├── _spdx3_graph.py  # The @graph as written
│       │   └── spdx3_json.py  # SPDX 3 JSON-LD serialiser
│       ├── extract/                # Layer 1 -- read sources
│       │   ├── ai_model/  # AI model extractors (crfsuite, fasttext, gguf, hdf5, hdf5_config, _keras_config_parts, keras, keras_config, keras_training_config, numpy, onnx, pytorch, pytorch_pt2, safetensors, reader, reader_requirements, network_formats, _reader_registry, coreml, coreml_package, tflite, hf_tokenizer, format_recognition, limits, parameter_count, onnx_external, onnx_type; _gguf_*, _*_properties: parts of a reader; unread_formats, directory_formats, format_roles, hf_config: formats recognised with no reader)
│       │   │   └── formats/  # Metadata-only format readers, stdlib only, no Pitloom import (pickle_walk, crfsuite, coreml*, fasttext_layout, flatbuffers, gguf_header, gguf_types, protobuf_wire, tflite*)
│       │   ├── dataset/  # Dataset extractors (card, croissant, croissant_key, licence, reader)
│       │   ├── lock/  # Lockfile extractors (cascade, poetry, pdm, uv, pylock, pipfile, requirements, common, _lock_io, _pins, _hash, a *_hash per format, etc.)
│       │   ├── project/  # Build backend & project metadata extractors (pyproject, poetry, pdm, flit, setuptools, sdist, hatchling, reader, pyproject_dynamic; _poetry_*, _pyproject_*, _sdist_*, _setup_cfg_*, _setuptools_*: parts of each)
│       │   ├── remote/  # Remote sources (git, git_url, git_target, _git_* helpers, errors, huggingface, huggingface_dataset, huggingface_fetch, huggingface_field, huggingface_hub_info, _hub_*, pypi*, authors_file, _http_fetch/_http_errors/_http_credential/_http_watch)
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
│       │   ├── _license_conclude.py, _license_relation.py, _license_statement.py, _license_rules.py, _license_root*.py  # A licence read from several statements: each alone, their relations, the conclusion
│       │   ├── _license_*.py  # Also, one rule each: family, GNU names, notice, offer, variant, thresholds, file name
│       │   ├── _dependency_licences.py  # A dependency's declared and concluded licences
│       │   ├── _source_outcomes.py  # The source outcome of a model file whose read stopped or failed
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
│       │   ├── installed_headers.py, installed_misnamed.py  # Metadata headers of an installed package; a folder named for another package
│       │   ├── _license_root_list.py  # Several License:: classifiers, each a declared licence
│       │   ├── _license_root_record.py, _license_root_sides.py, _license_root_statements.py, _license_ungraded.py  # The one conflict record of a package's licences
│       │   ├── card_licence.py  # The license of a model card, one or a list
│       │   ├── _beside.py, scan_candidates.py, _unread_entry.py  # Files beside a model; the scanner's candidate types; the entry of a format with no reader
│       │   ├── _model_directory.py, _model_directory_disk.py, _model_directory_walk.py, _scanner_wheel_directories.py  # A model that is a directory: recognition, bounded listing, wheel members
│       │   ├── _model_grouping.py, _model_grouping_attach.py, _model_scan_plan.py, _model_evidence.py, _model_folder.py  # Files of one folder judged to be one model, and the claim that says so
│       │   ├── _model_sidecar*.py, _model_variants.py, _model_licence_*.py, _model_named*.py, _model_sniff.py  # Hugging Face files beside a model; serialisations; licences; a file named on its own; its format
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
│       │   ├── _held.py, _key_case.py, _mints.py, _credentials.py  # Entries a name hits; letter case of a Hub id; ids not to mint; a credential in a stored value
│       │   ├── _harvest/  # SBOM-element harvest (_import_sbom_element)
│       │   ├── _persist.py  # save_registry, persist_registry, rebase and replay
│       │   ├── _registry.py  # IdRegistry class (typed table)
│       │   ├── _session.py  # IdRegistrySession: one document's first-claimant-wins lookups
│       │   ├── import_keys.py  # Keys `id import` writes entries under
│       │   ├── keys.py  # Loom ID registry keys: the one place every surface computes them
│       │   ├── _types.py  # Registry dataclasses, element keys, file traversal
│       │   └── resolve.py  # resolve_registry(id_registry, configured, base_dir)
│       ├── messages/               # Message catalogue: one module per family, emit() and the codes. <topic>.py: what callers import; _<family>.py: its lines; _<family>_say.py: how they are said; _fields*.py: field writers; _catalogue.py, _templates.py: the tables
│       ├── plugins/                # Build-system integrations
│       │   ├── _hatch_config.py  # Validation of the [tool.hatch.build.hooks.pitloom] table
│       │   ├── _hatch_base.py, _hatch_document.py, _hatch_failure.py  # The hook's base class, its document, a failed run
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
│       ├── _loom_args.py             # The one check of the arguments given to the SDK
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
│       ├── _sbom_document.py, _sbom_file_hashes.py  # Read an SBOM's bytes once; its hashes against the wheel
│       ├── _log_text.py, log_masking.py  # Untrusted text in a log message; URL credentials masked in log records
│       ├── _module_run.py  # `python -m pitloom` and `loom` without the current directory on the import path
│       ├── _wheel_sbom_location.py  # Locate an SBOM already embedded in a wheel (read-only)
│       ├── embed.py                # PEP 770 wheel embedding facade
│       ├── logging_config.py       # Shared INFO:/WARNING:/ERROR: stderr formatting (configure_logging)
│       ├── loom.py                 # ML tracking SDK facade (Run context manager / decorator)
│       └── py.typed                # PEP 561 marker
```
