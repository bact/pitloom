---
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Test fixtures

1. Project fixtures (`projects/`)
    - For project metadata extraction testing
    - For build-backend hook testing
    - [Details](./projects/README.md)
2. SBOM fragments fixtures (`fragments/`)
    - For SBOM aggregation testing
    - [Details](./fragments/README.md)
3. AI model fixtures (`aimodels/`)
    - For AI model metadata extraction testing
    - [Details](./aimodels/README.md)
4. Hugging Face Hub fixtures (`huggingface-hub/`)
    - For AI model metadata retrieval from HG Hub testing
    - [Details](./huggingface-hub/README.md); the survey of 165 model repos:
      [findings](./huggingface-hub/survey-findings.md),
      [metadata availability](./huggingface-hub/metadata-availability.md),
      [model zoo](./huggingface-hub/model-zoo.md)
5. Croissant fixtures (`croissant/`)
    - For Dataset metadata extraction testing
    - [Details](./croissant/README.md)
6. Real-world project fixtures (`real-world-projects/`)
    - Vendored sdist archives of real, published PyPI packages, one per
      build backend, for wheel-file-discovery regression testing
    - [Details](./real-world-projects/README.md)
7. pipdeptree output fixtures (`pipdeptree/`)
    - Captured `pipdeptree --json` / `--json-tree` output for `loom env`
      testing
    - [Details](./pipdeptree/README.md)
8. Licence text fixtures (`license-texts/`)
    - Real `LICENSE` files a licence detector can rank wrong or miss,
      for licence-detection regression testing
    - [Details](./license-texts/README.md)
9. Real-world extras fixtures (`real-world-extras/`)
    - Real `pyproject.toml` files of published packages that declare
      extras, one or more per build backend, for extras-reader testing
    - [Details](./real-world-extras/README.md)
10. SPDX model snapshot (`spdx-model/`)
    - Unmodified SPDX 3.0.1 context, SHACL model and JSON schema
      (Community-Spec-1.0), for offline `spdx3-validate` runs, and the 3.1
      draft model, for its relationship-end rules
    - [Details](./spdx-model/README.md)
11. Conformance fixtures (`conformance/`)
    - Expected G7 SBOM for AI, CISA 2026, FSCT 2024 and BSI rule outcomes per
      scenario and snapshots of their SPDX 3.0 mappings, for
      `tests/conformance/`
    - [Details](./conformance/README.md)
12. Git LFS pointer fixtures (`lfs-pointers/`)
    - Real Git LFS pointers from the Hugging Face Hub (pointer text only),
      for Git LFS pointer detection testing
    - [Details](./lfs-pointers/README.md)
13. Message inventory baseline (`message-inventory/`)
    - Uncoded message sites per module in `src/pitloom`, for the message
      ratchet in `tests/test_message_ratchet.py`
    - [Details](./message-inventory/README.md)
14. Released message lines (`message-catalogue/released-lines.tsv`)
    - Every catalogued line the last release prints (code, level, template;
      tab-separated, sorted, LF), after a `# released-lines <release>` line;
      now v0.26.0's
    - A line absent from it must say a later `since`
      (`tests/messages/test_messages_line_since.py`); refreshed at each
      release bump by `scripts/generate_message_reference.py --snapshot`
15. File-size baseline (`file-size/`)
    - Authored text files over the soft size limit, for the file-size
      ratchet in `tests/test_file_size_limits.py`
    - [Details](./file-size/README.md)
16. Model Provenance Kit report fixtures (`provenance-kit/`)
    - Captured `provenancekit compare` / `scan` `--json` output, for the
      reader of the kit's output and the fake kit of
      `tests/enrich/provenance_kit/`
    - [Details](./provenance-kit/README.md)
17. Licences of two sources (`licence-between-sources.json`)
    - 155 drawn or chosen projects whose two or three sources of metadata state
      licences, with what was declared and concluded before lists of classifiers
      were read, for `tests/assemble/test_license_between_sources.py`
18. Old-form corpus (`old-forms/`)
    - SBOMs and loom fragments made by v0.25.2 and by `main` between wiring
      steps, for testing how today's code reads old-form input
    - [Details](./old-forms/README.md)
19. Real-world lock fixtures (`real-world-locks/`)
    - Real metadata files and lock or pin files of published projects, one
      directory per format, for lock-file reader testing
    - [Details](./real-world-locks/README.md)
