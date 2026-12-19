---
Created: 2026-12-19
Last-Modified: 2026-12-19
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

## The model file's statement stands

A model file that states none (a GGUF `general.base_model.count` of 0)
takes none from its card: one `WARNING:`, and the card's base models are
candidates passed over in a conflict record of `base_model`. A card's
`base_model` that names no model (a mapping, a number, a boolean, a list
item that is no text) is said once
([`card-malformed`](message-codes-text.md#card-malformed)).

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
linked to the Hub. A display name that states no `organization` is also
one package with a text spelt alike that names no Hub model.

The entry's `version` and `organization` are the package's
`software_packageVersion` and `originatedBy`. Entries stating a different
`version` or `organization` are two packages; a card's id (stating
neither) joins the one it names, and adds none when it names two, with
one `INFO:` naming them.

A GGUF `repo_url` on the Hub that names no Hub model (`gguf-py` writes
`https://huggingface.co//data/m` for a card's local path) has no link; the
entry is then named by its `name`, if it states one. A card's local path
(`./m`, `/data/m`) and the GGUF entry written from it are two base models.

## Links and stubs

A Hub id or URL links to `https://huggingface.co/<id>`; another URL to
itself as written, the package named without its user information or a
credential parameter's value (two values of a parameter only possibly a
credential, `?code=`, are two packages; see
[Credentials in URLs](url-credentials.md)). A package with no link says
why in its `comment`:

| `comment` | When |
| --- | --- |
| `Base model stub: no repository stated` | The base model is stated by a text that is no URL and names no Hub model |
| `Base model stub: the stated URL is not a repository locator` | A URL was stated but cannot be a link: a GGUF `repo_url` of a local path, or a URL with a `.` or `..` part |

## Enrichment fragments

An enrichment fragment (`loom enrich`) cannot rename or link a package
the model file drew; when a card's id names it better, the fragment says
so
([`field-not-recordable/fragment-base-model`](message-codes-model-fields.md#field-not-recordablefragment-base-model)),
naming whether the name, the link or both differ. `loom model --enrich`
records both.
