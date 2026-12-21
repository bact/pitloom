---
Created: 2026-12-16
Last-Modified: 2026-12-16
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Basis: open points

See also: [basis.md](basis.md) (the values and their rules; this list
was moved out of it on 2026-12-16, unchanged, for the size of the
page), [reason.md](reason.md), [resweep-rulings.md](resweep-rulings.md).

1. Closed 2026-11-23: `Basis` is always written, in both forms (rule
   5), so a consumer filters on one key and need not know the
   defaults. Not taken: the default left unwritten; or written in
   the JSON record only, where the two forms would differ.
2. Closed 2026-11-21. A licence file matched to an id is
   `Asserter: originator`, `Basis: declared`, with the match as
   `Method: matched` and its `Tool` ([asserter-licence.md](asserter-licence.md), "The
   form of a text match"). `Basis: detected` there would say the
   originator detected it.
3. Closed 2026-12-05 (C1, ruled 2026-11-28): the record of a source's
   outcome is a record of its own on the element, beside its claims,
   keyed by the source and not by a field; and it is written once, on
   the element the source belongs to, not on each element the source
   would have fed (a source that failed cannot say which). A licence
   file of a Hub model that times out is one record on the model:
   the source, `failed`, `download-timeout`. Left to the plan: the
   carrier (which Annotation holds it).
4. Closed 2026-12-05 (C2, [reason.md](reason.md)): the six classes as
   put; `denied` is kept for HTTP 401 and 403. "The class is not
   recorded" is superseded (owner, 2026-12-09): the class is written
   beside the reason ([reason.md](reason.md)).
5. Under C7 (ruled 2026-11-28): the four stand-ins are ruled
   (rule 5; [method.md](method.md), "Stand-ins"). Left: a trace that
   each reaches the SBOM, in the plan.
6. Under C9 (ruled 2026-11-28): whether a GGUF file that states a
   scalar `<key>.length` beside an array `<key>` holds one fact or two
   names that clash. Read at dfa11c14: the name `<key>.length` is the
   one Pitloom gives the derived array length, and the stated scalar
   is kept (`extract/ai_model/_gguf_fields.py`, `read_fields`).
