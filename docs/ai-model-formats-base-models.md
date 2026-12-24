---
Created: 2026-12-19
Last-Modified: 2026-12-24
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# AI model formats, base models

See also: [AI model formats, fields read](ai-model-formats-fields.md) (where
`base_models` goes, with the other fields), [Hugging Face Hub
models](ai-model-formats-hugging-face.md) and the
[model field messages](message-codes-model-fields.md).

Use this when an SBOM's `descendantOf` relationships or its base model
packages are not what the model file, its card or the Hub states.

A model gets one `Relationship` `descendantOf` per base model, in stated
order, to an `ai_AIPackage` for it (made if absent); at most 100 from each
source (a GGUF header, a card), with one `WARNING:` past them.

## A card and the model file

Every base model the card and the model file state is linked: the union
of the two statements. Where both state something and the base models
differ (a GGUF `general.base_model.count` of 0 is a statement of none),
both statements are in a [conflict record](#conflict-records), with one
`WARNING:`
([`model-field-conflict/card-base-models`](message-codes-model-fields.md#model-field-conflictcard-base-models));
a source that states nothing is no conflict. A base model only the file
names is labelled a probable base of the model it was converted from.

A base model stated as `UNKNOWN`, `NOASSERTION` or `N/A`, in any letter
case, is a placeholder: it has no package and no relationship, and the next
source is asked. `none` on its own states that the model has no base model,
as `base_model: []` does; beside a base model it is left out. Each is said,
`INFO:`
([`model-field-invalid/base-placeholder`](message-codes-model-fields.md#model-field-invalidbase-placeholder)).
An id such as `org/none` is a base model.

A library caller that sets a model's `base_models` states them itself:
their claims have `Asserter: sbom-author`. Where they differ from the ones
Pitloom read, only the caller's are linked, and both are in a
[conflict record](#conflict-records), with the same `WARNING:`; a local
card's are added to the caller's. The caller's `base_model_relation` has such
a claim too, after the ones Pitloom read of the base models still linked.

A card's `base_model` (a local card's or a Hub model's) that names no model
(a mapping, a number, a boolean, a list item that is no text) is said once
([`card-malformed`](message-codes-text.md#card-malformed)), as is a
`base_model_relation` that is no text.

## How the model was derived

The `comment` of a base model's `descendantOf` says how the model was
derived from it: `derivation: <word>` (`finetune`, `adapter`,
`quantized`, `merge`, `converted`, or any other word a card states, such as
`distill`, as it spells it; two words comma-separated, in this order, when
two sources state them of one base model, by whatever route). The Hub's
four words are read in any letter case (`Finetune` is `finetune`); a `;`, a
`,` or a line break in another word is escaped (`\u002c`). No relation stated, no comment.
SPDX 3.0.1 has no relationship type for any of them. An adapter also gets
a `LifecycleScopedRelationship` `dependsOn`, scope `runtime`, to its base
(it cannot run without it); a converted model's base also gets a
`hasVariant` to the model. Neither has a comment: both types are exact.

Where the relation comes from:

- A card's `base_model_relation` (Hub or local) is stated of the card's
  base models only, never of a base model only the model file names.
  A local card that names no base model (no `base_model`, or only the
  model itself) states it of each base model the model file names that no
  source states a relation of; its claim then has the `Note` `relation
  from the card, which names no base model`, as has the dataset role it
  implies. When each such base already has a relation (a GGUF
  `converted` source) or the SBOM draws none, the claim is still recorded, on
  no edge, its `Note` adding `, not applied: each base has a relation` or
  `, not applied: no base model drawn`. A card stating there is none
  (`base_model: []`) puts its relation on no edge either; its claim's
  `Note` is `the card states no base model`. In each case the dataset
  role follows the recorded relation. A Hub card's relation is recorded so
  too when its `base_model` is `none`, `[]`, a placeholder or only the model
  itself, or when it has none and the Hub adds no `base_model:` tag (with
  one, the tag says the relation).
  A word the Hub does not define gives the dataset no role, and a
  placeholder (`unknown`) or `none` states no relation.
- A GGUF file's `general.source.repo_url` (else `general.source.url`) is
  one more base model, the model it was converted from, with `converted`;
  a source that names the model itself is no base model and states no
  relation.
- A Hub tag `base_model:<relation>:<id>` gives the relation of the base
  model its id names where the card states none, or beside a card's word
  the Hub does not define (a card's `converted` too), each with its claim (the first 100 tags
  read). A tag naming no stated base model is said once, `INFO:`
  ([`model-field-conflict/base-relation-tag`](message-codes-model-fields.md#model-field-conflictbase-relation-tag));
  two naming one base model with two relations keep the first tag's, said
  once, `INFO:`, both in a [conflict record](#conflict-records)
  ([`model-field-conflict/base-relation-tags`](message-codes-model-fields.md#model-field-conflictbase-relation-tags)).
- A library caller's `base_model_relation` is of every base model no
  statement and no tag states one of.

The claim of `base_model_relation` says which source stated it: the
card's or the GGUF file's is `declared`, a tag's `inferred`; a word in
another letter case has `Change: form`, one cut for its length `Change:
cut`.

## Conflict records

A model whose sources state different base models has one `conflict/2`
Annotation of the field `base_model`, and each linked base model that sources
state two relations of (Hub tags, a card, a GGUF file's `converted`, a library
caller) one of `base_model_relation`. [How to read
one](metadata-provenance-project.md#conflicts) holds for these too, with more
words, as a model can have several base models. A GGUF file that states
`org/a` beside a card that states `org/b`:

```json
{
  "candidate": [
    {"asserter": "originator", "basis": "declared", "kind": "artifact-content",
     "location": "general.base_model.0.repo_url",
     "note": "named by the model file only: a probable base model of the model it was converted from",
     "slot": "base_model", "source": "m.gguf", "status": "coexisting",
     "value": "https://huggingface.co/org/a"},
    {"asserter": "originator", "basis": "declared", "kind": "card", "location": "#/base_model",
     "slot": "base_model", "source": "README.md", "status": "coexisting", "value": "org/b"}
  ],
  "field": "base_model",
  "kind": "conflict",
  "rule": {"base_model": "no-rule"},
  "schema": "https://bact.github.io/pitloom/provenance/conflict/2"
}
```

- `status`: `coexisting`, one of several linked; `selected`, the only one
  linked (or the statement of none, when none is); `passed-over`, one not
  linked. Another source of the same base model is in the `agrees` of the
  first.
- `rule`, why one was passed over: `basis-order`, a declared base model
  stands before one a [weight match](model-provenance-kit.md) names;
  `source-order`, a library caller's before the model's own sources, a card's
  relation before a tag's, the first tag, or a card that names the model
  itself (its `note` says so); `strength`, a base model before a source that
  states there is none. `no-rule`: none was. One passed over for another
  reason than the record's rule says so in its `note`:
  `passed over by strength`.
- A library caller whose list only leaves some base models out: each kept one
  has its source's claim with the caller in its `agrees`, each other the
  `note` `left out by the library caller`.
- `value` is the text as the source spells it; `[]`, with `"value_type":
  "empty-list"`, states that there is no base model.
- The `note` of each candidate of `base_model_relation` names the base model:
  `of the base model org/a`. Any relation of a base model that is not linked
  (the model itself, one only a Hub tag names, or one a library caller took
  out) is in no record: the `Note` of the model's `base_model_relation` entry
  says `finetune, quantized of the base model acme/model, which is not
  linked`, on the claim of each source that states one. At the default
  `detail = "minimal"` a model card's plain claim is left out, and its note
  with it. A URL's credential in such a note is masked.

The claim that stands names the `rule` too, in the record and in the model's
provenance entry, but for `no-rule`. Four claims do not:

- one that has a rule already keeps it: a file of a Hub model read at no known
  commit has `default-branch`;
- the entry of a model whose record another run adds (`loom enrich`, then
  `loom merge`);
- the relation of a base model that a tag states, when the entry has no claim
  of that tag: it holds one tag's claim at most, whatever other base models
  have tags;
- a source's statement that there is no base model, once a library caller
  unsets the list: the entry goes with it.

Where the sources turn out to state one base model, there is no record: its
claim names the others in `Agrees`, at every detail level. This is rare. It
takes a library caller that names two releases of one display name
(`base_model_details`) with its own words as the provenance entry, where the
model file names one of them: the two are written alike, and the file agrees.
Sources that spell one base model in two ways never differ, and have no
`Agrees`. Sources that state one relation of a base model have neither.

## Spellings of one model

Two spellings of one model (its Hub URL and id, two letter cases of its
id, a URL differing only in the case of its scheme or host, a default or
empty port, an empty `?` or a credential's value, `@main`) are one package
and one relationship, whatever the order they are stated in. The package
is drawn from a spelling that names a Hub model (a stated URL over the id
it names, so its link is kept; of letter cases the least), with one
`INFO:` per other spelling.

`owner/name@<rev>` or a Hub page `.../tree/<rev>` other than `main` names
another model; a `.` or `..` part of its path or revision names no Hub
model
([`model-field-invalid/base-dot-segment`](message-codes-model-fields.md#model-field-invalidbase-dot-segment)).
A base naming the model itself gives no relationship
([`model-field-invalid/own-base`](message-codes-model-fields.md#model-field-invalidown-base)).

## GGUF entries

A GGUF entry's `name` is a display name, never a Hub id: linked only to
the entry's `url`. It is one package with a card's id only when it is the
name `gguf-py` writes for that id (`gpt2` as `Gpt2`, not `gpt2`) and its
`url`, if any, names that model; the package is then named by the id and
linked to the Hub. The id may be spelt in any letter case, as the Hub
compares ids: `GPT2`, which `gguf-py` writes from the id `GPT2`, is one
package with a card's `gpt2`. A display name that states no
`organization` is also one package with a text spelt alike that names no
Hub model.

The entry's `version` and `organization` are the package's
`software_packageVersion` and `originatedBy`. Entries stating a different
`version` or `organization` (compared in any ASCII letter case, which
`gguf-py` takes from the id's spelling: `Microsoft` and `MICROSOFT`, `v0.2`
and `V0.2` are one) are two packages; a card's id (stating
neither) joins the one it names, and adds none when it names two, with
one `INFO:` naming them; each that states no link takes the one it
states. When several such statements state different links, each takes
that of the one naming a package best (a Hub id first), and the `INFO:`
of each other one says its link is on none and names the one taken. An
entry stating no `url` beside two entries of its name that state
different ones joins the first by sort order, with one `INFO:` naming
each
([`model-field-conflict/base-model-tie`](message-codes-model-fields.md#model-field-conflictbase-model-tie)). A
display name spelt as a Hub id (`gpt2`) is not that id: two packages.

A GGUF `repo_url` on the Hub that names no Hub model (`gguf-py` writes
`https://huggingface.co//data/m` for a card's local path) has no link; the
entry is then named by its `name`, if it states one. A card's local path
(`./m`, `../org/m`, `/data/m`), recorded as stated and never resolved, and
a GGUF entry are one base model, named by the entry, when the entry's
`name`, `organization` and `repo_url` are exactly what `gguf-py` writes
from that path (`M` from `./m`; `Data/M` with `repo_url`
`https://huggingface.co//data/m` from `/data/m`), only one entry is it
(releases `M` v1 and v2 are two), and no other text of the card gives the
same entry. Otherwise (beside an entry at a Hub page too) they are two or
more, with one `INFO:` saying why
([`model-field-conflict/base-model-path`](message-codes-model-fields.md#model-field-conflictbase-model-path)).
A Windows path (`.\m`, `C:\m`, `\\server\share\m`), `~user/m` and a
`file:` URL are local paths too, and the entry is the one `gguf-py` writes
from the card's text as stated, its surrounding spaces kept.

## Links and stubs

A Hub id or URL links to `https://huggingface.co/<id>`; another URL to
itself as written but for the value of a `code` or `model_key` parameter,
masked (`?code=***`; a URL that holds a credential besides, `?token=`, is
written as stated, so one fingerprint accepts it), the package named without its user information or a
credential parameter's value (two values of a parameter only possibly a
credential, `?sort_key=`, are two packages, but two values of `code` or
`model_key` on one address are one; see
[Credentials in URLs](url-credentials.md#what-is-masked), also for the line
said). A package with no link says why in its
`comment`:

| `comment` | When |
| --- | --- |
| `Base model stub: no repository stated` | The base model is stated by a text that is no URL and names no Hub model |
| `Base model stub: the stated URL is not a repository locator` | A URL was stated but cannot be a link: a GGUF `repo_url` of a local path, or a URL with a `.` or `..` part |

## Enrichment fragments

An enrichment fragment (`loom enrich`) cannot rename or link a package
the model file drew; when a card's id names it better, the fragment says
so
([`field-not-recordable/fragment-base-model`](message-codes-model-fields-unrecordable.md#field-not-recordablefragment-base-model)),
naming whether the name, the link or both differ. `loom model --enrich`
records both.

When a card states a relation of a base model the model file names, which
the base SBOM already links, the fragment holds that `descendantOf` again,
with the relation in its `comment`, to a package of its own for the base
model. A merge looks for that base model among the ones the base SBOM links
the same model to, by the rules above (name, link, `version`,
`organization`), and joins the two: one relationship, with the relation, and
one package. What the fragment's package says beyond which model it is
is merged as of any element two sources state, unless the base SBOM describes
that model itself: such a package is never written on. The relationship then
names that model, and one `INFO:`
([`field-not-recordable/fragment-merge`](message-codes-model-fields-unrecordable.md#field-not-recordablefragment-merge))
names the properties it does not state; when the two state different values
of one property, they stay apart. Of several that match, the one spelt the
same is taken, then the closest, then one the base SBOM states before one
another fragment adds. With none, or still several, the fragment's package and
relationship stay. For several, and for a described model that says otherwise,
one `INFO:`
([`relationship-conflict`](message-codes-fragment-merges.md#relationship-conflict)).

When the merged SBOM describes several models of one name, a fragment made
without an [ID registry](id-registry.md) does not say which it is of. Its base
models are then left out, with one `WARNING:` (`field-not-recordable/fragment-merge`
too): use an ID registry for both the SBOM and the fragment, or `--enrich`
when generating the SBOM.
The ids of a fragment's packages and relationships are made of what they
state, so merging it again into the merged SBOM adds nothing.
A base model only the card names is drawn in the fragment, with the
relation.
