---
Created: 2026-08-17
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Pitloom - project file map

See also: [summary.md](summary.md) (implementation summary) and
[cli-test-coverage-roadmap.md](cli-test-coverage-roadmap.md)
(the CLI, test-suite, and source modularisation this tree reflects);
[file-map-src.md](file-map-src.md) (the `src/` subtree) and
[file-map-src-core.md](file-map-src-core.md) (its `core/` part).

This tree is the canonical reference for the repository's file/directory
layout; `README.md` and design docs point here rather than duplicating
it. `docs/` is the published GitHub Pages site (user-facing);
`working-docs/design/` and `working-docs/implementation/` are the
internal design/progress docs, including this file.

```text
pitloom/
├── docs/  # Published site (mkdocs.yml at repo root); user-facing
│   ├── agent-skills.md
│   ├── ai-model-formats.md  # Also ai-model-formats-{base-models,companion-files,fields,hugging-face,unread}.md
│   ├── ai-model-scan-limits.md  # Also ai-model-scan-limits-{caps,known-limitations}.md
│   ├── allow-build.md  # --allow-build/--no-build-isolation/--build-timeout, split from cli.md
│   ├── api.md
│   ├── claude-code-plugin.md
│   ├── cli.md  # Flags of every command: cli-flags.md
│   ├── configuration.md  # Also configuration-subtables.md
│   ├── creation-metadata.md
│   ├── dependency-sources.md  # Also dependency-sources-messages.md
│   ├── fragments.md  # Also fragments-{later-pitloom,list,one-id,validate}.md
│   ├── g7-sbom-for-ai.md
│   ├── git-urls.md  # Git URL targets; also git-urls-behaviour.md
│   ├── github-action.md
│   ├── hatchling-build-hook.md
│   ├── id-registry.md  # Also id-registry-{create,keys}.md
│   ├── index.md
│   ├── licence-lists.md  # How a list of licences is read, generated in part (scripts/generate_licence_lists.py)
│   ├── licence-files.md  # Also licence-decision-{rules,examples}.md
│   ├── mascot.png
│   ├── message-codes.md  # Index of the codes, generated (scripts/generate_message_reference.py); one page per topic: message-codes-*.md (values-*: what each `<name>` stands for)
│   ├── messages.md
│   ├── metadata-provenance.md  # Also metadata-provenance-*.md: one page per kind of record or subject
│   ├── metadata-reading-back.md
│   ├── model-provenance-kit.md  # --provenance-scan
│   ├── provenance/  # JSON Schema files and term pages of the claim model, generated (scripts/generate_claim_schemas.py)
│   ├── pypi-urls.md  # PyPI URL targets
│   ├── python-api.md  # Also python-api-{remote,tracking}.md
│   ├── resources.md
│   ├── stated-values.md
│   ├── url-credentials.md  # Also url-credentials-not-detected.md
│   └── wheel-sbom.md  # Also wheel-sbom-from-python.md. Plus slide decks, a diagram and posters (pdf/pptx/key)
├── docs-theme/  # main.html: the browser's title of a docs page is its heading
├── working-docs/  # Internal notes; topic-first kebab-case files, grouped in subfolders at 3+ related files
│   ├── design/  # Unbuilt plans and follow-ups; roadmap.md is the canonical roadmap
│   │   └── */  # One folder per subject (known-bugs, provenance-taxonomy, sbom-fragments, ...); start at README.md where there is one
│   ├── implementation/  # What was built: decisions, why, rejected paths; this file, summary.md
│   │   ├── combined-review-2026-12-09/  # One review's findings
│   │   ├── g7-coverage-history/  # Coverage-report snapshots (JSON)
│   │   ├── licenseid/  # How Pitloom uses LicenseID
│   │   ├── model-claims-replay/  # Replay of model claims
│   │   ├── provenance/  # Provenance annotation docs, start at README.md
│   │   ├── provenance-taxonomy/  # What each step of the claim model built, start at README.md
│   │   └── sbom-generator-field-notes/ # Paper notes, start at README.md
│   └── archive/  # Rejected or superseded as a whole (protobom-evaluation.md, provenance-*.md)
├── skills/  # Claude Code Skills (also bundled by .claude-plugin/)
│   ├── sbom-generate/  # Generate an SBOM/AIBOM
│   ├── sbom-enrich/  # Enrich an existing SBOM with agent-inferred facts
│   └── sbom-validate/  # Schema/SHACL conformance check
├── .claude-plugin/
│   ├── plugin.json  # Plugin manifest
│   └── marketplace.json  # Self-hosted marketplace entry
├── evals/  # One case.yaml per trial of a skill's trigger and answer (tests/test_skill_evals.py)
├── examples/
│   └── sentimentdemo-aibom/  # Worked AI-pipeline SBOM example
├── fuzz/  # Fuzz targets, run by .github/workflows/fuzz.yml (README.md there)
├── src/  # Package source (src/pitloom/): see file-map-src.md
├── tests/  # Mirrors src/pitloom/<package>/ (AGENTS.md Testing section)
│   ├── assemble/  # assemble/, embed*.py, enrich/ coverage + conftest.py
│   ├── cli/  # one per src/pitloom/cli/ module and subcommand, + shared.py
│   ├── conformance/  # G7, CISA 2026, FSCT 2024, BSI checker outcomes vs tests/fixtures/conformance/*-expected.tsv
│   ├── core/  # core/, loom.py (the SDK)
│   │   ├── claim/  # The claim model
│   │   ├── generator/  # Generator orchestration per target
│   │   ├── models_wheel/  # Wheel file discovery: backends, build-and-read, build timeout/kill
│   │   └── url_masking/  # URL credential detector and masker
│   ├── enrich/  # provenance_kit/: the Model Provenance Kit run
│   ├── export/
│   ├── extract/  # One subfolder per extractor package
│   │   ├── ai_model/  # AI model readers (formats/ for the stdlib-only readers)
│   │   ├── dataset/
│   │   ├── lock/
│   │   ├── model_directory/  # A model that is a directory
│   │   ├── model_grouping/  # Files of one folder judged to be one model
│   │   ├── model_sidecars/  # Hugging Face files beside a local model
│   │   ├── project/
│   │   ├── remote/  # Git URL and Hugging Face tests
│   │   │   └── hf_patches/  # Shared mock patches for HF tests
│   │   └── scanner/  # AI model scanner
│   ├── fixtures/  # Per-format model/project fixtures (see fixtures/README.md)
│   ├── id_registry/  # Loom ID registry tests, with shared helpers
│   ├── logging/  # Credential masking at each log sink
│   ├── messages/  # Message catalogue, drift guards, per-family tests
│   ├── scripts/  # Mirrors scripts/: probe, resolver, install and Generate-step tests
│   │   ├── action/
│   │   ├── ci/
│   │   └── message_inventory/
│   ├── test_*_surfaces.py  # One behaviour checked on every surface (CLI, library, hook, embed)
│   ├── _raw_archive.py  # Write zip/tar members under exact raw names on every OS
│   ├── _wheel_damage.py  # Wheels with one damaged member (bad CRC, encrypted, ...) for the refusal tests
│   ├── build_and_read_shared.py  # Shared fake build, temp-dir and simulated-signal helpers
│   ├── _*.py  # Shared helpers, one subject each; the docstring says which (also _network.py, _platform.py, _loopback_server.py)
│   ├── _spdx3_validate.py  # Offline schema/SHACL validation against fixtures/spdx-model/
│   ├── conftest.py  # Cross-cutting fixtures (each subfolder has its own too)
│   └── warning_helpers.py  # Shared WARNING:/caplog assertion helpers
├── scripts/
│   ├── action/  # GitHub Action helpers (install, Python probe/resolver)
│   ├── ci/  # CI helpers (skip_duplicate_push.py)
│   ├── check_sbom_license.py  # Release check: root package declares and concludes the licence
│   ├── claim_schemas/  # Parts of generate_claim_schemas.py
│   ├── check_version_consistency.py  # CI version check; --print-version also used by the action
│   ├── compare_allow_build.py  # Manual --allow-build parity check
│   ├── content_sweep/  # Before/after sweep of the content facts an SBOM holds
│   ├── extract_wheel_sbom.py  # Release check: extract the SBOM the build hook embedded in a wheel
│   ├── generate_claim_schemas.py  # Generate docs/provenance/
│   ├── generate_licence_lists.py  # Generate the table of docs/licence-lists.md
│   ├── generate_name_ledger.py  # Generate the ledger of provenance names (name_ledger/ holds its parts)
│   ├── generate_message_reference.py # Generate the message reference: docs/message-codes*.md and the skills' messages*.md
│   ├── g7_coverage_report.py  # Checker coverage report and expected tables (--standard g7ai|cisa2026|fsct3|bsi)
│   ├── legacy_remainder/  # Report what still uses the old provenance machinery
│   ├── licence_sweep/  # Sweep a licence corpus through one or two source trees
│   ├── licence_adoption_sweep.py  # Sweep licenseid's parity corpus through the declared-licence path
│   ├── manual_cli_checks/  # Unattended manual CLI checks: _checks_*.py, CLI matrix, command sequences
│   ├── message_inventory/  # Message emission-site inventory and ratchet baseline (--check)
│   ├── message_reference/  # Parts of generate_message_reference.py
│   ├── message_review/  # Run inputs with a known problem; compare lines, exit status and records with the docs
│   ├── name_ledger/
│   ├── old_form_corpus/  # Make tests/fixtures/old-forms/
│   ├── release_sweep/  # What a release changes for its users, against a released version
│   ├── refresh_spdx_model_snapshot.py # Refresh tests/fixtures/spdx-model/ from spdx.org
│   └── retry_network.py  # Run a command, retrying only on a network failure (CI)
├── .github/  # Workflows, composite actions, issue and PR templates, pinned uv
├── .gitattributes  # LF for *.sh and action.yml
├── AGENTS.md  # CLAUDE.md and GEMINI.md are symlinks to this
├── CHANGELOG.md  # 0.19.0 and newer; add new entries here
├── CHANGELOG-archive.md  # releases before 0.19.0, condensed
├── CITATION.cff
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
├── action.yml  # GitHub Action wrapper (loom project/model/embed-wheel)
├── codemeta.json
├── mkdocs.yml  # docs/ site config; nav: tabs, then groups of at most 13 (tests/test_docs_links.py)
└── pyproject.toml  # Project config and Hatchling build settings
```
