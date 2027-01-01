---
Created: 2027-01-01
Last-Modified: 2027-01-01
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Faster SPDX 3 validation: a proposal for spdx3-validate

See also: [testing-and-review-policy.md](../implementation/testing-and-review-policy.md),
[ci-test-speed.md](../implementation/ci-test-speed.md),
`tests/_spdx3_validate.py` (what the tests do already).

Status: a proposal. It changes another repository, so the maintainer decides.
Part 1 is the open draft JPEWdev/spdx3-validate#16 (on top of #13).

## The cost today

Validating an SBOM of about 20 elements takes about 1.3 s, nearly all of it
work on the SPDX model, which is the same for every document:

| Work, for each call of `validate` | Time |
| --- | --- |
| Read the JSON schema and the shapes, check the schema against its meta-schema | about 0.4 to 0.6 s |
| Add the model (the ontology) to a copy of the document's graph, in pySHACL | about 0.4 to 0.5 s |
| Judge the document | about 0.4 s |

Measured with Python 3.13 on Linux, 70 documents, 35 of them broken; the time
varies with the load of the machine.

## What the tests do already

`tests/_spdx3_validate.py` reads and checks the model once per process, through
two public functions of `spdx3_validate.core`. The findings are the same on the
70 documents, in either order.

## Proposal

1. **A reusable validator in spdx3-validate.** An object that holds the schema,
   its validator and the shapes of one SPDX version, with a method that
   validates a document. `validate` makes one for each call, so nothing changes
   for its callers. `loom fragment validate` and `loom validate-wheel` already
   read the model once per run; they could drop their own copy of the steps.
2. **Prepare the ontology once.** pySHACL copies the ontology into each
   document's graph (`Validator.mix_in_ontology`, not public). With the prepared
   part kept, a validation takes about 0.4 s. It needs a public way in pySHACL,
   so the request goes there first. Replacing the private function from outside
   is not proposed.

What a kept model must respect, found while building the helper:

- pySHACL adds two triples to the shapes graph it is given
  (`owl:Class` and `owl:DatatypeProperty`, each a subclass). They must be taken
  out again, or the graph copied, before the next use.
- The prefixes of the graph are part of the wording of a message. A prototype
  that did not carry them over printed full IRIs instead of `ns1:comment`.

## A fault in pySHACL found on the way

`pyshacl.rdfutil.stringify.stringify_blank_node` keeps the text of a blank node
per `id()` of its graph. Python gives the `id()` of a freed graph to a new one,
so a message can quote a blank node of a document validated earlier in the same
process. In one run, 1 of 54 messages of an unchanged `spdx3_validate.validate`
showed the creation time of another document; with the cache cleared before each
call, none of 54 did. RDFLib/pySHACL#359 (open, 2026-12-22) gives each call a
cache of its own.

**The verdict is not affected.** In pySHACL 0.40.2 the constraint code uses
these texts only in `make_generic_messages` and `make_v_result_description`,
which write messages. Of 300 small graphs 185 had a wrong text; no verdict,
constraint component or result path changed. The texts do take part in
`check_dash_result`, which spdx3-validate does not ask for.

Pitloom was affected until #1073: `loom fragment validate --no-merge` on 30 broken SBOMs, each
with its own creation time, quoted the time of another file in 6, 9 and 3 of its
30 messages (three runs in one process).

Ways for Pitloom to avoid it with public functions only, on the same 30 SBOMs:

| Way | Wrong texts | Cost |
| --- | --- | --- |
| None | 7, 4, 4 | 25 s in all |
| Keep each document's graph | as above: Pitloom does so already, and the freed graph is pySHACL's own copy | none |
| One process for each file | not run | about 0.8 s more for each (calculated) |
| Blank node labels of their own for each document | 0, 0, 0 | 0.6 ms for each |

The last is built (#1073), also for one document of a call, as
`loom validate-wheel` checks several wheels one by one in one process. The added
ending of a label is taken off where a message shows the label
(`Focus Node: _:creationinfo`). The merged check joins the graphs on the labels
as stated, then gives the joined graph an ending of its own.
