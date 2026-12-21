---
Created: 2026-12-21
Last-Modified: 2026-12-21
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Fragment merge: a relationship stated twice is amended, not dropped

See also: [fragment-merge-unification.md](fragment-merge-unification.md)
(element unification), [fragment-merge-mechanism.md](fragment-merge-mechanism.md),
`src/pitloom/assemble/spdx3/_fragments_relationships.py` (the rule),
`docs/fragments.md` (the user-facing contract).

Owner ruling (2026-12-21): "We need a proper fix: [a fragment] should amend
[the] existing edge." Trigger: `loom model` draws `model descendantOf base`
with no comment; `loom enrich` learns the relation from the card and can only
add elements, so the relation had no way onto that edge.

## What was wrong (`_dedupe_relationships`, before)

- Key `(from, relationshipType, frozenset(to))` only: a `Relationship` and a
  `LifecycleScopedRelationship`, and a build-time and a runtime `dependsOn`,
  collapsed into one.
- Every later duplicate removed with no log line; its `comment`,
  `completeness` and times lost.
- The removed element stayed in `obj_by_id` (no `create_index()`), so an
  `Annotation` on it was not flagged by the dangling-reference check: the
  merged SBOM shipped a dangling `subject`, exit 0. Probed on `a8df142b`
  with `loom merge` of a base and a fragment restating its `descendantOf`
  with a comment and a note.
- Survivor: lowest `spdxId` by `_canonical_merge_key`, so in a project build
  a fragment's id (`https://example.org/...`) could win over the project's
  (`https://spdx.org/spdxdocs/...`) by spelling alone.

## The rule now (`amend_relationships`)

- Identity: class, `from`, `relationshipType`, set of `to`, `scope`.
- Survivor: the document's own relationship (ids held before any fragment
  merged, `_MergeIndex.own_relationships`), else the lowest id. Independent of the
  fragment order (`loom merge` sorts files by name; tested both orders).
- Fold through `_merge_properties`, as element unification does: comments
  joined by `_merge_comment` (`; `, or a newline next to a provenance line;
  one form per field), lists unioned, a missing single value filled.
- `completeness`: `noAssertion` is a placeholder (AGENTS.md: a placeholder is
  not a claim), so an explicit `complete`/`incomplete` replaces it.
  `complete` against `incomplete`, two `startTime`/`endTime`, two
  `name`/`description`/`summary`: two statements, both kept. Rejected:
  keeping the survivor's value with a `fragment-conflict` `WARNING:` (drops a
  statement); keeping the "stronger" completeness (`complete` is not stronger
  than `incomplete`, they contradict).
- Every reference to a folded id re-pointed with `_to_id_refs` (the same
  rewrite `_MergeIndex.promote` uses), then `create_index()`.
- Lines: `relationship-conflict` (`INFO`), on the new page "SBOM fragment
  merges" (the fragments page went over 30,000 bytes; the merge-conflict
  families moved with it, public module `pitloom.messages.fragment_merges`).
  The other id rides in the existing `<reference>` value (the values page is
  at 29,999 bytes: the next new value needs a split of that page).

## Inventory: who can state one relationship twice

Probe: `_dedupe_relationships` instrumented on `a8df142b` to log each drop
(both edges' class, comment, scope, completeness, times, and annotations on
the dropped one), the whole suite run. Every drop came from a fragment
restating an edge of the base or of another fragment, identical in every
compared field and with no annotation; none from a single `build()`.
So `build()` (no merge) and the directory build (merge with no fragments)
give the same document; with fragments, the library, `loom project`, the
hook and `loom merge` share `merge_fragments()`.

What can reference a relationship by id: an `Annotation` `subject`
(provenance, claims, `fields/2` statements, unification records), another
relationship's `from`/`to`, a collection's `rootElement`/`element`. All go
through `_to_id_refs`. A `fields/2` statement's JSON names its subject only
through the annotation's `subject`, not in the text.

Not done (open): two equal `Annotation`s (one per edge) are both kept after
re-pointing; no `unification` annotation is written for a relationship fold
(it would be on every `loom merge` that restates a `contains`).

## Follow-up for PR #762 (carry over)

Once this lands, the enrich route on #762 writes the amended edge instead of
`WARNING: [field-not-recordable/fragment-relation]`: the fragment restates
`model descendantOf base` (same `from`, type, `to`; any id of its own) with
the relation comment (`derivation: <word>` after the model-derivation-mapping
rename) and its claim `Annotation` on that edge. The merge keeps the base's
edge id, joins the comment, and moves the claim's `subject` to it. Drop the
`fragment-relation` variant if nothing else says it.
