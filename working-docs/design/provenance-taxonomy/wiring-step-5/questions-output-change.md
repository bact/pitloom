---
Created: 2026-12-09
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 5: rulings and open questions at the output change

See also: [questions.md](questions.md) (Q1 to Q8 and the naming ruling;
this page was its last section),
[output-change-rulings.md](output-change-rulings.md) (each ruling with the
measurement it rests on).

## Rulings at the output change (2026-12-09)

Recorded in full, with the measurement each rests on, in
[output-change-rulings.md](output-change-rulings.md):

- the technique words (owner, word "A"): `environment-inspection`
  (~~`installed-version`~~, superseded), ~~`dependency-tree`~~ (not
  registered: no site; owner to confirm),
  `bundled-library`, `template-composition` (~~`reference-sentence`~~,
  superseded); each applied only where the code is measured to fit its
  definition (owner, "will measurement help");
- Q-e, a credential in a dependency's direct URL (owner, "A accept and
  document"): written nowhere, so no `credentials-unsafe` line, no
  input-side message;
- the class of `entry-unusable`: `unable` (`not-able` in the code until
  step 9 renames it);
- the key `dependencies` written `dependency` by the naming ruling above.
- RULED R-a, first form (owner, "A"), ~~`library-file-suffix`
  (`matched`, `inferred`, no `Tool`) on `name`~~, superseded: it broke
  checks R3 and R9; second form (owner, "A: primary_purpose"):
  `library-file-suffix` (`synthesized`, `inferred`) on the field
  `primary_purpose` of every bundled library (suffix alone, and vendoring
  directory plus suffix); `dependency` (`bundled-library`) only in a
  vendoring directory; the `package` note goes. Built;
- RULED R-b (owner, "B"): `installed-requirement-match` (`matched`,
  `detected`, `Tool: pipdeptree <version>`) for D11 and R2; R3 plain
  `derived`, no technique (OPEN for step 9);
- RULED R-c (owner, "measure. then decide between C and B"; C chosen): a
  run-record default for `attribution_text` (`template-composition`), the
  fetched text its own read claim, a failed fetch a source outcome; built
  in a follow-up PR, today's form kept here.

Closed 2026-12-23 but for 7 (owner: 6 and 8 ruled; for the others "take
the page's pick where it has one"); options and picks in
[output-change-rulings.md](output-change-rulings.md):

1. ~~the facets of `library-file-suffix`~~ (RULED: second form above);
2. an exact pin located at the list key with no item index: as built;
3. a pin from a list of several files gets no version claim: the reader
   is to carry each string's file (**not built**, see the rulings page);
4. a lock with no usable entry stays `partial`: as built;
5. two lock entries of one PEP 503 name give one outcome: as built;
6. ~~a pin whose marker is false still beats the lock~~ RULED: it leaves
   the cascade, the lock's version is used
   ([versions.md](versions.md#a-pin-whose-marker-is-false-here));
7. **OPEN**: a word for R3, Pitloom's own finding of the root's edges
   (step 9);
8. RULED B: a library known by its suffix alone is `contains`; one in a
   vendoring folder keeps `dependsOn`. As the question was put: the SBOM
   holds `dependsOn` for a library found by its suffix alone,
   with no entry. Options: (A) keep the edge, no entry (as built); (B)
   write `contains` instead of `dependsOn` for a suffix-only library (an
   own extension is content); (C) keep `dependsOn` and give it a
   `dependency` claim with `library-file-suffix`. Example, scratch
   `s5demo` (`s5demo-1.0.0-py3-none-any.whl`, member `s5demo/libbar.so`):
   the SBOM holds a `software_Package` `libbar` (`software_primaryPurpose:
   library`), a `LifecycleScopedRelationship` `s5demo` `dependsOn`
   `libbar` (`scope: runtime`), `libbar` `contains` the file
   `s5demo/libbar.so`, and on `libbar` the entries `name`
   (`file-name-stem`) and `primary_purpose` (`library-file-suffix`):
   none for the edge.
   The old `package` note was the edge's only explanation; the ruling R-a
   gives no `dependency` claim there because the file may be the
   project's own.
