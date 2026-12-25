---
Created: 2026-11-10
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Enriching or checking an SBOM generated from a PyPI URL

Companion to `../SKILL.md`. The field-by-field reading of the record is in
`sbom-generate/references/pypi-url.md` (a sibling skill; on GitHub, under
https://github.com/bact/pitloom/blob/main/skills/sbom-generate/references/).

An SBOM from `loom wheel <url>`, `loom project <url>` or `loom generate <url>`
on `https://pypi.org/project/<name>/[<version>/]` (Pitloom 0.24.0 or later) is
the SBOM of a wheel or an sdist whose main package's `software_downloadLocation`
is the exact URL of the file fetched and whose `verifiedUsing` holds its
SHA-256, plus one provenance record on the main package: PyPI's claims
(`download_url`, `version`, `verified_using`) and Pitloom's own of the hash
(an `Annotation`, and the same claims in the package `comment` after
`Metadata provenance/2:`). What follows for this skill:

- **No merge.** Neither a wheel nor an sdist base merges a registered fragment,
  silently. Do steps 1-7 or a standard's steps a-b, report the gaps and hand
  the drafted fragment over, saying it was not merged. Do not run `loom
  generate --enrich` on the URL (a `WARNING: Options:` line says it has no
  effect), and do not run `loom enrich` for it: the downloaded file is gone, so there is
  no model file to read.
- **The record is not an enrichment target.** Never edit it, restate it in a
  fragment or mark it `inferred`: it is PyPI's and Pitloom's record of
  the file and the release.
- **Hash elements (NTIA, FSCT, CISA 2026, BSI "Component Hash").** The
  archive's SHA-256 is in the main package's `verifiedUsing`, with the comment
  `SHA-256 of the archive file`: that element is met. Before it, a wheel's
  package has a Merkle root over its payload files, not an artefact hash. A
  standard that asks for SHA-512 (BSI) stays a gap: Pitloom does not compute
  one here, and a registered fragment holding it is not merged (above).
- **The platform shapes the SBOM.** A wheel is picked for the Python and
  platform Pitloom ran on (`Rule: running-environment` on
  `download_url` when another compatible wheel was passed over): the
  gaps found are those of that wheel there. Say so in the report; a different machine can give a different
  payload. An sdist SBOM does not depend on the platform.
- **Pins and status.** `Rule: latest` on `version` means the URL named no
  version: for a repeatable base and a repeatable fragment match, regenerate
  from the versioned URL. A yanked file's `software_sourceInfo` says so and
  why; a pre-release shows in its version only. Either is a fact about the
  release, not a gap to fill: never overwrite that sentence.
- **Prose and outside sources.** The file was downloaded into a temporary
  directory that is removed, so a README or model card is not on disk. The
  PyPI page, the project's repository and the file's URL are outside sources:
  step 5 applies (ask first; non-interactive: use none and list them as "not
  used -- needs consent"). The project's own PyPI metadata that the SBOM
  already holds is not an outside source.
- **A model stub in a wheel's SBOM** (`[reader-unsafe/remote]`, `INFO:
  FILE=<file>: AI models in these formats are listed without their own metadata
  ...`):
  Pitloom did not run the format's reader on a downloaded file. Report it as
  a gap with that cause (`model-stub-diagnosis.md`); never add
  `--trust-model-files` yourself, and do not infer what the file would give.
- **A dependency's licence or originator from the PyPI JSON API** (a
  `Source: PyPI JSON API` entry on a dependency) is Pitloom's lookup for a
  dependency, not this record; leave it as it is.
- **Nothing to do is a valid result.** On an SBOM that already meets the
  standard asked for, the answer is "no gaps", with no fragment.
- **After enrichment or a gap report**, `sbom-validate` applies to the file
  as to any SBOM. Its `verify-wheel` and `validate-wheel` take a local `.whl`
  only, never a PyPI URL.
