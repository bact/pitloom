---
Created: 2026-09-29
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Troubleshooting: dangling references

See also: `../SKILL.md` ("Troubleshooting: dangling references", which
holds the rule: regenerate the base SBOM, never retry the same merge, never
create or write an ID registry to fix it) and `deterministic-pass.md`.

The lines, one `WARNING:` per dangling reference in sorted order, then the
`ERROR:` (the merge writes nothing, exit 1):

```text
WARNING: Merge: ELEMENT=<spdx-id>: <property> names <reference>, which is not in the merged document [reference-not-found]
ERROR: loom <command>: <number> reference(s) to elements not in the merged document; take the fragment out, regenerate the base SBOM, then run the enrichment again; for a wheel's own SBOM (build hook, embed-wheel --project-dir) of a project with a lock or pin file, set use-lockfile = false in [tool.pitloom] first [reference-not-found]
```

`loom merge`, which has no base to regenerate, ends in `add or repair the file that
holds them, or take out the one that names them`: do that instead of the order below.

The merge runs in the same command that generates the base, so with your
fragments registered the regeneration fails too, and an SBOM at the `-o` path
stays as it was, out of date. In this order:

1. Take each fragment that holds an `ELEMENT=` id of the `WARNING:` lines out of
   `[tool.pitloom.fragment]` `files` (search the registered files for the id),
   whoever added it; leave the rest. Asked only to regenerate: ask before you
   edit the config; non-interactive: report the stale fragments and stop.
2. Regenerate the base with the exact command of step 1 of `../SKILL.md`, and
   find the cause below.
3. Run `loom enrich` again (if step 2 applied), and in your own fragment put the
   new ids of the base's elements (`examples.md`, section 2). Its other facts
   stand as long as the prose they came from does.
4. Do the pre-merge check, register the fragments again and re-run.

If Pitloom was upgraded since the base SBOM was generated, regenerate the base
before merging when the upgrade could have changed file discovery for this
project's build backend (check the CHANGELOG). A fragment for a model file's own
SBOM (`loom enrich` without `--project-dir`) made before 0.26.0 does not match,
unless an ID registry gives the model its id: run `loom enrich` again.

An `ERROR: loom <command>: ID registry: FILE=...: version 3, expected 4 ...
[registry-wrong-format]` means the declared
registry is an old format: never delete or rewrite it from this skill; hand the
user to `sbom-generate` ("Pinning element ids"), or when non-interactive stop
and report the `ERROR:`.

Why each cause makes the ids miss, in the order to check:

- **The project changed** since the fragment was drafted: any edit to a file
  that goes into the build, or a new version number, gives new ids. Tell the
  user when you register a fragment: each such change needs the steps above
  (ids pinned in a registry, which is `sbom-generate`'s, hold only for what did
  not change: a new project version, an edited file or model, or another release
  of a dependency still gets a new id).
- **The fragment is in the build itself:** written into a folder the wheel
  packages, it changes the file list. Move it out (`examples.md`, section 4).
- **The model file changed**, for a model file's own SBOM: its ids take in the
  file's SHA-256 (a `could not read for the model hash` `WARNING:` on one of the
  two runs has the same effect).
- **A Pitloom upgrade** changed file discovery. Ids are content-addressed
  from the resolved file set (`doc_uuid` includes the Merkle root of the
  file list), so a more accurate list from unchanged source gives new ids.
- **A registry mismatch:** declared on one run but not the other, or a
  different file in each. Base run and `loom enrich` must resolve the same
  registry; without `--project-dir`, `loom enrich` reads no project
  config, so pass the base run's `--id-registry`/`--config`.
- **`--project-dir` omitted** for a project-level base (`../SKILL.md`,
  step 2; why: `deterministic-pass.md`).
- **A flag mismatch:** `--config` or `--use-lockfile`/`--no-use-lockfile`
  differs between the base run and `loom enrich`.
- **The merge runs in the Hatchling build hook or `embed-wheel --project-dir`**
  and the project has a lock or pin file: a wheel's SBOM reads none, so its ids
  are not those of a `loom project` base (also when the wheel is built from an
  sdist that leaves the lock out), and with the hook the wheel build itself
  fails. The way out is `use-lockfile = false` in `[tool.pitloom]`.
  Embed: `loom embed-wheel WHEEL --sbom <merged-sbom>` keeps the lock. Hook:
  tell the user the choice. That setting gives both SBOMs the same ids (not
  where a build hook makes a file of the wheel: embed instead), but the
  project's then lists only the direct dependencies, at the version installed
  where `loom` runs. Or they leave the fragment unregistered in the build and
  embed the merged SBOM as above: the only way for a fragment about a package
  only the lock file names.
  Pinned ids help only a fragment about the project's own package and files:
  the build does not know a locked dependency's version.
- **A base built with `--allow-build`** (`../SKILL.md`, step 2; why:
  `deterministic-pass.md`).
- **One package key held twice** (two bundled libraries of one name and
  version; two versions are two keys): a run never writes it to the registry,
  so its id can move with the source. Pinning belongs to `sbom-generate`: when
  the user asks to pin ids (or agrees to), hand off, and it runs `loom id
  generate <PATH> -e NAME@VERSION:software_Package -o <registry>` for the
  first holder; write the fragment against that id after. Only one holder can
  be pinned, so every later run prints an expected `WARNING: ID registry: ...
  is registered for both ...` for the other. This skill creates no registry (it
  passes only the one the base run declared); with no one to ask, change
  nothing and tell the user. See `sbom-generate`'s "Pinning element ids" and
  its `references/id-registry.md` (sibling skill; on GitHub:
  <https://github.com/bact/pitloom/blob/main/skills/sbom-generate/references/id-registry.md>).
