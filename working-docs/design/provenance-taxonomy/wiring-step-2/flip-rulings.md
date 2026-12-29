---
Created: 2026-12-08
Last-Modified: 2026-12-29
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 2: the flip, rulings as recorded

See also: [flip.md](flip.md) (the design of the
flip and the table of rulings, by id),
[content-facts.md](content-facts.md) (the step
plan), [default-lookup.md](../default-lookup.md) (the two layers, an
element's entry and a run-record default, and how a reader looks a
field up: a shared principle drawn from RR-3 to RR-8 and O-13 to O-18;
also the exception to R-3 ruled 2026-12-09: at `minimal` an entry that
overrides a run-record default is never dropped).

The owner's rulings on the flip and the run record, in the words recorded
when each was made, moved here word for word from the flip page. A line
starting "Since:" is added beside a ruling that a later ruling extends; the
ruling's own text is not changed.

> Superseded in part: 0.26.0 reads no old form (0.25.2 or earlier) except in
> the credential check, which is to go too
> ([removal](../wiring-step-9/removal.md)). The rulings on the `legacy` map and
> on reading both versions are history.

## Rulings as recorded

Moved here from
[content-facts.md](content-facts.md), in the order
made; an example name is the one ruled later.

Ruled for the read side (owner, 2026-12-08):

- While areas are mixed, an element keeps one fields annotation. Its statement
  carries the marker of the second version and two maps: `fields`, the entries
  in the new form, and `legacy`, the entries of the areas not yet wired, as the
  first version writes them. No second annotation is added, so no element id
  shifts. The `legacy` map goes when every area is wired.
  Since (ruled 2026-12-09, singular names): the map `fields` is `field` in
  `fields/2`; `legacy` stays.
- The comment form marks a line in the new form by its prefix,
  `Metadata provenance/2: `; a line in the old form keeps
  `Metadata provenance: `. Still open: whether the comment form stays after
  every area is wired, or is documented as the short form with the annotation
  form for full detail.

  Since: settled by the later ruling "comment line stays and is short" (R-2s)
  and by O-3 of the flip page (the `/2` line is the short one; the old line
  stays as written until each area is wired).
- The `minimal` detail keeps in the new form exactly what it keeps today: an
  entry is dropped only when its asserter is `originator`, its basis is
  `declared`, it has no method, technique, change step or superseded value, its
  source is one of the transparent sources and it is not a classifier entry.
  Still open, for after every area is wired: what "high signal" should mean in
  the claim model.
  Since (owner, 2026-12-09, step 6 question Q7,
  [../wiring-step-6/questions.md](../wiring-step-6/questions.md)): R-3
  is amended. The owner's words: "We can expand minimal". As worded by
  the session that asked: at `minimal` an area's flip may keep more
  entries than today, never fewer; confirmed by the owner's own word on
  2026-12-09 for PR #707 ("707 - A keep": a wheel's and an sdist's Core
  Metadata claims are kept at `minimal` and on the comment line). For the
  Hub route the transparent kinds gain `card` and `repository`, not
  `registry`. What "high signal" should mean is still decided after
  step 9.
- That rule alone does not keep today's set: today an entry with any `Method` is
  kept, and the class `read` is never written in the new form. A parity test
  over the legacy mapping (`tests/assemble/test_provenance_minimal_claims.py`,
  `_DIVERGING_ROWS`) pins the six rows that differ on a transparent source:
  `flit_dynamic_metadata`, `pdm_dynamic_version`, `pinned_requirements`,
  `resolved_lockfile`, `yaml_frontmatter` and `hub_dataset_id` (the location).
  `lfs_pointer` and the `array_length` header-budget case agree now: each has a
  technique (`pointer-oid`, `stated-length`), and "has a technique" keeps the
  entry. Ruled (owner, 2026-12-08): each other such way of reading gets a
  technique in the new form (or its class is corrected to `parsed` where it is
  one), named when its area is wired, so that "has a technique" keeps the entry
  and what the old `Method` said is not lost. In real output the two of this
  step have a model file or a pointer file as their source, which is not a
  transparent source: to confirm by the sweep before the change of output.

Ruled (owner, 2026-12-08), from questions 2 and 7: one Annotation on the
`SpdxDocument` element records facts about the run, not about an artefact. It is
common to every field and has two parts:

- defaults: what an entry that is not written means (a hash Pitloom measured
  itself has no entry of its own);
- settings: what was in force during the run, where it explains a claim.
  Since (ruled 2026-12-09, singular names): the keys are `default` and
  `setting`.

A setting is in the record if, and only if, a `Reason` on a claim or a source
outcome can point at it: a size cap (`over-cap`), a read budget (`lower-bound`),
a time limit of a source, network access, a reader that was not allowed to run.
Each has a stable name; all are listed in a fixed order, reached or not. A
setting that only ends the run with an error is not listed.

Merge: the merged document keeps the record of the merging run and one record
for each fragment whose record differs, each with the fragment's root elements
as its scope; equal records fold into one. A field of a unified element that
came from a run other than the root's gets its entry written out.

How `merge` treats a fragment's `SpdxDocument` and its Annotations is measured
in the step page ("Measured", by running `merge`).

Ruled (owner, 2026-12-08): the scope of a run record is stated, never read from
the spelling of an id. One record in a document needs no scope: it covers every
element. (Superseded (2026-12-09) by O-18: every run record carries its scope;
one without it is not read.) After a merge that leaves several records, each record that is not the
root's states its scope: a namespace, written only when the merge has checked
that every element of that run has the prefix and no other element has it; an
element that fails the check is listed by its id (or its entries are written
out). Measured since: with ids from an ID registry, 2 of 19 elements of each run
lie outside the run's namespace; without a registry, none
([content-facts.md](content-facts.md), "Measured").

Ruled (owner, 2026-12-08): every SBOM Pitloom generates has its run record, at
every detail level and also when every default applies and no limit was reached:
an entry that is not written is a claim only where the default is stated.

Ruled (owner, 2026-12-08): the run record is a statement of its own, with `kind`
`run` and its own schema marker; it is not a fields statement with more maps. A
reader picks its parser by the marker.

Ruled (owner, 2026-12-08): the schema markers leave the host `pitloom.dev`,
which does not exist, for an address under `https://bact.github.io/pitloom/`,
where the schema files can be published once the new schemas are settled. These
statements are Pitloom's own and part of no standard: no backward compatibility
is kept for them. A marker is
`https://bact.github.io/pitloom/provenance/<kind>/<version>`. Of the markers
nothing writes yet, `fields/2` and `conflict/2` have the new address now
(`SCHEMA_BASE` in `core/claim/_vocab.py`); `run/1` gets it when the run record
is designed (no constant exists). The markers written today (`fields/1`,
`artifact-metadata/2`, `conflict/1`, `enrichment/1`, `unification/1`) change
with the flip (PR 2.3a), with the user pages, the skill reference and the
CHANGELOG.

Ruled (owner, 2026-12-08): the namespace of the taxonomy's terms, which the
SSSOM mapping set declares under `https://pitloom.dev/provenance/terms/` today,
takes the same base: `https://bact.github.io/pitloom/provenance/terms/<term>`.
It is applied when the terms are settled (the last step), not before: the names
still move.

Ruled (owner, 2026-12-08): a setting in the run record is named for what is
limited, `<what>_<dimension>` (in snake_case since O-14, below; ruled
first in kebab-case), with its value and unit
(`dataset_hash_size: 4294967296 B`, `hub_timeout: 30 s`, `network: off`); the
names do not follow the spelling of a command-line flag. The list of settings
comes from an inventory of every limit in the code that a reason can point at
(made: the step page, "Measured"; the list: the last ruling below). The owner
adds: where it makes sense, a command-line flag may later be renamed to match
its setting's name in the SBOM (the direction is flag follows SBOM, not the
reverse); not decided per flag yet.

Ruled (owner, 2026-12-08): PR 2.3 is two pull requests. The first moves the
schema markers written today to the new address and changes nothing else. The
second changes the meaning together: content facts in the claim form, the run
record, no entry of its own for a hash Pitloom measured, and the bracketed
locations by kind. Each has its own sweep report of before and after.

Ruled (owner, 2026-12-08): a claim names the setting that stopped a read in its
reason: `over-` and the setting's name (`Reason: over-dataset-hash-size`), so
the reason and the run record's entry meet by name and the claim needs no key
for it. `over-cap` as one general word goes at the flip; the messages and pages
that say it follow the taxonomy.

Ruled (owner, 2026-12-08): after the flip the comment line stays and is short:
it holds only the entries the `minimal` rule keeps, at every detail level; the
full record is in the Annotation. With the comment form alone a reader gets less
than today at `full`: stated in the user pages at the flip.

Ruled (owner, 2026-12-08): PR 2.4 records two of the gaps that only warn today,
both about a model file: the file is over the extract cap (no metadata read),
and its reader is not allowed to run (`--trust-model-files` off). The others go
with their own area's step: lookups skipped offline (dependencies), a Hub or
PyPI lookup that timed out (remote sources), the fixed caps inside the model
readers (model readers), a licence file or usage scan over its size (licence).
This narrows ruling 5 of the step page, which was made before the inventory.

Ruled (owner, 2026-12-08), the written form of a source outcome: one string in
the grammar of a claim with the key `Outcome`
(`Source: big.gguf | Kind: artifact-content | Outcome: refused | Reason: over-model-extract-size`),
kept per source in a third map, `sources` (since 2026-12-09 proposed, not ruled: `source_outcome`, as the claim key `source` means another thing),
of the element's `fields/2` statement: a list in the order the sources were tried. Listed: every outcome
other than `used`, and a `used` source that no claim of the element cites (it
was read and gave nothing). Listing every source, the `used` ones too, stays
open for later (a detail level, for audit).

Ruled (owner, 2026-12-08), the run record after PR 2.3 and PR 2.4:

- settings: `dataset_hash_size` (flag `--max-dataset-hash-bytes`, reason
  `over-dataset-hash-size`), `model_extract_size` (`--max-model-extract-bytes`,
  `over-model-extract-size`) and `model_readers` (`--trust-model-files`, reason
  `reader-not-run`);
- a size is written exactly, in bytes, with its unit (`4294967296 B`), not
  rounded to a larger unit;
- `model_readers` is `safe-only` or `all`: what ran, not the flag's spelling;
- defaults: one entry by field, `verified_using`:
  `Asserter: sbom-tool | Method: derived | Technique: content-hash | Basis: measured`.
  It applies to a hash that has no entry of its own on its element, and not
  where another claim for the same hash is recorded.

Since: after PR 2.3b and PR 2.4 the run record has four settings, not three:
O-6 of the flip page adds `size_number_limit` (value `fixed`), so they are
`dataset_hash_size`, `model_extract_size`, `model_reader` and
`size_number_limit` (spelled `model_readers` when first ruled; singular since
2026-12-09). Step 3 adds `reader_field_limit` and `reader_model_limit`
(value `fixed`;
[wiring-steps-3-to-6-measured.md](../wiring-steps-3-to-6-measured.md#step-3-model-readers)).
The default is written as a record, not as this string (O-2), names its
element types (O-13), and `settings` is an object in RFC 8785 order (O-1).
The example name `network: off` above became `network_access`, added in the
dependencies step with three more defaults (same page).
Since (owner, 2026-12-09), ruled and not built: the dependencies step
adds `lock_file_size`, `pypi_answer_size` and `authors_file_size`, and
puts `pypi_timeout` and `authors_file_timeout` (`5 s`) in the list of
time limits the Hub step makes
([../wiring-step-5/questions.md](../wiring-step-5/questions.md), Q6);
the Hub step adds `hub_timeout` (O-17), `hub_access` (`on`, `off`,
`endpoint-refused`) and `hub_fetch_limit` (`fixed`, reason
`over-hub-fetch-limit`)
([../wiring-step-6/questions.md](../wiring-step-6/questions.md), Q4 and
Q5). Proposed there, not ruled: `hub_file_timeout` (`120 s`) and
`download_size` (the flag cap).

## Names and words of the run record

Ruled (owner, 2026-12-08), after the rulings above; where they differ,
these stand.

- **O-14, casing.** Property names are snake_case: every key of a JSON
  record (`value_type`, `applies_to`), every field name, every setting
  name (`dataset_hash_size`, `network_access`). Values stay kebab-case.
  A reason made from a setting is `over-` and the setting's name with
  `_` written as `-` (`dataset_hash_size`, `over-dataset-hash-size`);
  the variant of a message code is a value too
  (`[over-cap/model-extract-size]`). The whole rule and its reason:
  [README.md](../README.md#rules-for-every-vocabulary), rule 3. On this page and the
  flip page the setting names were rewritten on that day; the reasons
  were not, and need not be.
- **O-15, names in `defaults`.** A default is keyed by Pitloom's own
  field name, the same as in `fields` (`verified_using`), so that one
  key is looked up in both places. Never a property name of one SBOM
  format (`software_packageUrl`). The fields that get a default in
  later steps have no entry today, so their names are new: proposed,
  not ruled, `package_url`, `primary_purpose`, `file_kind`.
- **O-16, words of `applies_to`.** A list of words from a closed list
  of Pitloom's own, kebab-case as values are: `file`, `package`,
  `ai-model`, `dataset`. Never a type name of one format
  (`software_File`). The user page carries the table to SPDX types.
  Proposed, not ruled: the four words; the ID registry's messages
  already name element kinds (`element_kind`), and where its words
  differ they are to be compared before the build.
- **O-17, time limits** (2026-12-09). A time limit of a source is a
  setting like a size limit (`hub_timeout`), and its reason follows
  O-14: `over-hub-timeout`. The reason `download-timeout` is to be
  retired, as `over-cap` is. Not chosen: keeping `download-timeout`,
  one word for every time limit, which leaves the reader to guess
  the setting. From the rulings above, not ruled again: the value is
  written with its unit (`30 s`), and a time limit that only ends the
  run with an error is not listed (RR-2). Not built; no claim is
  written with a time limit today. Proposed, not ruled:
  `pypi_timeout` for the lookup of a dependency; the list of time
  limits is made when the Hub step is planned.

  Since: ruled 2026-12-09 (below): `file`, `model`, `dataset`,
  `package`, not `ai-model`.

Ruled (owner, 2026-12-09), replacing the words proposed in O-16: the
words of `applies_to` are the ID registry's element-kind words plus what
it lacks: `file`, `model`, `dataset`, `package`. A word is added only
when a default needs it. (The hash default names `file` and `model`.)

Ruled (owner, 2026-12-09), O-18, the scope of a run record: every run
record carries its scope, the elements of the run that wrote it; an
element from a fragment with no record (another tool's, one of 0.25.x)
is in no scope and gets no default. Not chosen: one record for the merged
document with a list of exceptions; writing out an entry on every
element at a merge. The shape is the one taken while drafting (below):
`scope` with `namespace` and `elements` (since 2026-12-09: `element`).

RR-3, as built (PR 2.3b, 2026-12-09), the second half of "a field of a
unified element that came from a run other than the root's gets its entry
written out": a default reaches a field only if its value came from the
run that wrote the record. Today the only default is the hash's, so the
field is `verified_using`. When a merge folds an element into another and
the hashes of the result differ from those either side held (a hash from
another fragment, with a record or without, or from another tool), the
element leaves the scope of every record; the hashes a default stood for
(the survivor's, when its run's record reached it; the folded element's,
when its fragment's record reached it) get their entry written out, one
claim per element (`sbom-tool`, `derived`, `content-hash`, `measured`)
whose `Value` names each hash (`sha256:<hex>, sha512:<hex>`); a hash from a
fragment with no record gets none. Limits: an element that already has a
`verified_using` entry keeps it, now beside a foreign hash; the entry is
written in an Annotation, on a `Metadata provenance/2:` comment line, or
both, each its own since 8.5 (the forms its provenance takes; with none, the document's;
with none there, both); a field other than the hash has no default, so
nothing else is written out; a fragment element renamed apart from a holder
of its id (kept apart) stays reached by its own record, as the reach set
holds the element and follows the rename. Each fragment's
record is moved onto the merged document under
`<document>#RunRecord-<16 hex of the SHA-256 of its statement>`, so records
of one document id that differ never meet as one element, equal ones do in
any order, and a merged SBOM merges again (its subject is always in the
document).

Built (2026-12-09), taken, not ruled (the redesign of RR-3's run record
handling): (a) a run record that fails its check (a key outside `schema`,
`kind`, `setting`, `default`, `scope`; an unknown setting (adopted since step 9
Q5 C was built, unless malformed) or a value of the wrong shape; a default for
an unknown field or one that fails the default check; an old plural key) is not
adopted: it is left out of the merge, no default reaches its run's elements,
and a `WARNING:` with `[fragment-invalid/provenance]` says so; (b) a valid
record reaches only the elements of its own fragment that its scope names, of
the kinds its defaults apply to; a scope naming anything outside its fragment
reaches none of it, with the same warning; (c) a `fields/2` statement with a
key its schema lacks (an old plural `fields` among them) is unreadable: both
readers read no entry from it (problem `statement-key-unknown`), and the merge
warns with the same code; it is kept as an Annotation, not read; (d) the
written-out `verified_using` entry takes the forms the element's provenance
already has (`fields` Annotation, `Metadata provenance/2:` line, or both), else
those of the merged document, else both; a merge has no provenance setting of
its own (`loom merge` reads no config), so no deviation warns; (e) the scope's
`element` lists only elements of the default's kinds, not Annotations or
Relationships. The set holds the elements themselves, so it follows every
rename and fold; at the end `namespace` is written when every element of the
default's kinds under it is in the set, else each element by id.


Taken while drafting the schemas, not ruled:

- The scope of a run record that is not the root's is one key,
  `scope`, an object with `namespace` and `elements` (a list of ids),
  either of them absent when it has nothing to say. The content is
  ruled above ("the scope of a run record is stated"); the shape is not.
- Since (ruled 2026-12-09): `elements` is `element`, a list of ids.
- `run/1` and `fields/2` keep their version while steps 3 to 8 add
  settings, keys and words: nothing is released between (R-0). What a
  setting added after the first release does to the version is asked at
  the last step.

Ruled (owner, 2026-12-09), singular names: a Pitloom name is always singular
(snake_case), also when it holds a list or a map. Scope: every key Pitloom
writes into the SBOM (provenance field keys and the keys of its JSON records);
a Python attribute is renamed only where a key is taken from the attribute
name; config keys, CLI flags and stdout keys stay. Each key changes in its own
area's output-change PR
([README.md](../README.md#rules-for-every-vocabulary), rule on singular names).
Since (ruled by the owner, 2026-12-09, the words "for inputs/outputs inside the AI property value; labels, archive_contents --> A rename"): also
outside provenance entries, Pitloom's own key names in a value it writes:
the JSON keys of `ai_informationAboutApplication` are `input` and
`output`; the property names `labels` and `archive_contents` are `label`
and `archive_content`, in the artifact-metadata record and the matching
provenance sub-keys together. `num_labels` and the PT2 `tags` stay as
the file's own names. Built in step 3's output change (717).

- Renamed in PR 2.3b (the new records only): in a `fields/2` statement the map
  `fields` is `field`; in the run record `settings` is `setting`, `defaults`
  is `default`, `scope.elements` is `scope.element`, and the setting
  `model_readers` is `model_reader`; the planned map `sources` of a source
  outcome is `source_outcome` (proposed to the owner, not ruled).
  Since (ruled by the owner, 2026-12-09): `source_outcome` stays, singular; no rename.
- Not renamed: `legacy`, the marker `.../provenance/fields/2` and
  `"kind": "fields"`; `applies_to` and the other setting names; a `fields/1`
  statement keeps `fields`; the field keys of areas not flipped
  (`properties.*`, `hyperparameters.*`, `authors`, ...); conflict,
  unification and enrichment records; artifact metadata; the ID registry file.
