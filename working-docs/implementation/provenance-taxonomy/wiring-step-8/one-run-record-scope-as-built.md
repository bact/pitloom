---
Created: 2026-12-24
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# 8.5 as built: one run-record scope per element

See also: [questions.md](../../../design/provenance-taxonomy/wiring-step-8/questions.md) (Q6, the ruling),
[default-lookup.md](../../../design/provenance-taxonomy/default-lookup.md) (what a default reaches) and
[flip-rulings.md](../../../design/provenance-taxonomy/wiring-step-2/flip-rulings.md) ("RR-3, as built").

At the end of a merge (`RunReach.finish`), an element that run records which
differ reach leaves the scope of each. Its `verified_using` entry is written
on it, unless it has one, and the merge says one `INFO:` line with
`[fragment-conflict/run-record]`: the first element by id and how many.

- Two records differ when anything but their scope does: the same test that
  keeps them from folding into one. So `asked` counts too.
- It covers a fold, a project's own record against a fragment's, and two
  records of one fragment that overlap.
- The number counts files and models with no hash too: they leave the scopes,
  and nothing is written for them.
- An element that another hash took out of every scope (RR-3) is not counted.

Before (two runs of one wheel, with and without `--trust-model-files`): the
two files with a hash, one with none and the model in the scope of both
records. After: in neither, the three hashed ones with a claim that names the
hashes.

## Found on the way, fixed here

- **The entry stands alone.** It was added to the element's own `fields`
  Annotation and comment line. Merging the merged SBOM with one of its
  fragments then kept both versions of the Annotation, and left a comment line
  that starts with `verified_using:` and no prefix, which no reader reads. It
  is now an Annotation and a comment line of its own, so the rest folds again.
  A `fields/1` Annotation is no longer rewritten as `fields/2` for it.
- **Merging in two steps.** `merge(merge(A, B), C)` put what A and B share in
  C's scope alone. An entry a merge wrote out, on an element no record of its
  fragment reaches, now marks that an earlier merge took it out: it stays out
  (`RunReach.out`), with the `INFO:` line when a record reaches it again.
- **Two merged SBOMs merged** each brought their entry of one hash. The first
  Annotation by id and the first comment line of equal hashes stay
  (`fold_written_out`).
- **A merged SBOM merged again** drew "run record reaches none of its
  fragment's hashed element(s)" for each record once every hashed element had
  left. An element with its own entry needs no default, so it no longer counts,
  and nothing is said of a fragment that holds an element marked as above.
- **An order.** A file from a fragment with no record, then the same file from
  a run, then a foreign hash on it: the hashes the run measured got no entry.
  In the other order they did. Now they do in every order, also when the run's
  file comes after two others whose hashes add up to its own.

## Limits

- Only hashes are compared: a fold that changes another field leaves the
  element in scope ([default-lookup.md](../../../design/provenance-taxonomy/default-lookup.md), Open 8).
- An element with no hash gets no entry, nor does one whose hashes had one
  before (a Git LFS pointer file), so nothing marks it: a later merge can put
  it in one run's scope again. When every element taken out is like that, a
  merge of the merged SBOM can draw "run record reaches none" beside another
  tool's file.
- One marked element silences "run record reaches none" for its fragment: a
  merged SBOM with an element taken out looks the same as one whose records
  were emptied by hand.
- When only a later fragment brings the element's `fields` Annotation, the
  written-out entry is in the comment alone, and in both forms when all are
  merged at once. No fact is lost.
- The place of the written-out comment line beside the source outcomes' lines
  can depend on the order of the merges.

## Taken, owner to confirm

1. The entry in an Annotation and a comment line of its own (above).
2. One line per merge, not one per element: two runs of one project share
   every file.
3. The code is `fragment-conflict/run-record`, level `INFO` (ruled).
