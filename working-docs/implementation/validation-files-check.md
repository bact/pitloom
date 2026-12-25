---
Created: 2026-12-25
Last-Modified: 2026-12-25
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# How Pitloom knows that a validation ran

See also: [allow-build-validation.md](allow-build-validation.md) (another
subject), `src/pitloom/cli/commands/_spdx3_validation.py` (the code).

**Ruling (owner, 2026-12-25):** when the SPDX files the validator downloads
were replaced by something else (a sign-in or proxy page, HTTP 200), Pitloom
says "not checked", never "valid" and never "invalid".

## What was measured

`loom fragment validate` against a local server that replaces one file, for a
valid SBOM and one that breaks only a SHACL rule. "Released" is
`spdx3-validate` 0.0.7 of PyPI, which a user gets; "pinned" is the Git build
of the tests, which also reports 0.0.7.

| File | Replaced by | Released, before | Pinned, before |
| :--- | :--- | :--- | :--- |
| context | HTML typed as HTML, or a JSON list | valid, both SBOMs | valid, both SBOMs |
| context | another body | uncoded `ERROR:` | `sbom-invalid` |
| schema | a JSON object | valid, if SHACL passes | valid, if SHACL passes |
| schema | another body | uncoded `ERROR:`, or `sbom-invalid` | `sbom-invalid` |
| shapes | an empty body | valid, both SBOMs | valid, both SBOMs, and a Python warning |
| shapes | another body | uncoded `ERROR:` | `sbom-invalid` |
| any | not downloaded (no network, 404) | uncoded `ERROR:` | `validation-network-failed` |

The released build lets the errors of a download and of a parser through; only
the pinned one wraps them in `SpdxValidateError`. A test with the pinned build
alone does not show what a user sees.

## What is done

Pitloom runs the steps of `spdx3_validate.validate` itself, through the
functions of `spdx3_validate.core` that `validate` is made of, and looks at each
file between loading and use:

- **context**: each type the document names became a class of its SPDX version.
  When not, a document of one element is loaded alone: if that has no class
  either, the context is not the SPDX one; else the fault is the document's, and
  it is loaded again (the page may have come only once) and looked at again: a
  document still not loaded, or with no SPDX term, needs a second usable answer.
- **schema**: it accepts an empty `@graph`, and refuses a document without a
  context and an element without a type.
- **shapes**: they describe `SpdxDocument`, and every SPDX class and property
  they refer to. A file cut between two statements still parses; of 150 such
  cuts (3.0.0 and 3.0.1) none passes both.

A failure in loading the schema or the shapes is never the document's, so it
needs no reading of the validator's words. Once they are right, a failure in the
check itself (an SBOM nested too deeply) is the document's. A fault of the machine
(no memory, no file handles, a disk error) or a mistake in Pitloom or the
validator is neither's: it is raised, and the command says it as it is. The class
of an error does not show a mistake: `rdflib` and `jsonschema` raise
`AttributeError`, `TypeError` and `UnboundLocalError` on odd content (`<a>?</a>`
as Turtle, `{"$schema": 5}`), so the package that raised it decides. An `OSError`
does not either: an element's own `"@context": "x"` is opened as a file. A good run downloads three files, as before; two more requests are made for a
context in doubt, which includes an SBOM that names no type by an SPDX term (an
empty `@graph`, types written as IRIs, an unknown type).

## Paths rejected

- **Comparing a digest**: a mirror that reformats a file, or a correction at
  `spdx.org`, would stop every validation.
- **Reading the files ourselves and handing them over** (`model_dir`): the best
  design, one download for any number of documents, but no released version
  takes them. Take it up when one does.
- **Loading once to look and calling `validate` after**: twice the downloads,
  and the second may differ from the one looked at.
- **Guarding the graph alone** ("no SPDX term in it"): misses the schema and the
  shapes.

A drift test compares the findings with those of `validate` itself.
Limits: a page that is itself a usable context, schema or shapes file is not
told from the real one. For a document that did not load at first, a context that
is replaced, right, replaced and right again is not noticed.

## Draft for the `spdx3-validate` project (not posted)

> **A replaced download can make an invalid document valid**
>
> `validate()` downloads the context, schema and shapes. Behind a captive
> portal, `https://spdx.org/rdf/3.0.1/spdx-context.jsonld` answers 200 with
> `text/html`. rdflib then takes the page for JSON-LD in HTML with no script
> element, the context is empty, the graph has no triple of SPDX, and SHACL has
> nothing to check: a document that breaks only a SHACL rule is reported valid.
> The same happens with an empty body for `spdx-model.ttl` (`main` warns, 0.0.7
> says nothing), and a JSON object such as `{"error": "login"}` for the schema.
>
> `main` has `_check_context_matches()`, which finds this, but runs it only for
> a context given with `context_urls` or `model_dir`. Would you run it for the
> downloaded context too, and raise, not warn, for shapes that target no class of
> the version and for a schema that accepts anything? An error class of its own
> (say `ResourceInvalidError`) would let a caller tell "not checked" from
> "invalid".
>
> A release with `model_dir` and the wrapped download errors would help as well:
> in 0.0.7 `urllib.error.URLError` and `json.JSONDecodeError` reach the caller.
