---
Created: 2026-12-23
Last-Modified: 2026-12-23
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# 8.3c as built: `enrichment/2`

See also: [pull-requests.md](pull-requests.md) (row 8.3c),
[questions-7-to-12.md](questions-7-to-12.md) (Q7) and
[steps-8-and-9-remaining.md](../steps-8-and-9-remaining.md) (question 4).

The record is `schema`, `kind` and `field`, a map from a key to a claim
record, or to a list for several, as in a `fields` statement. Each claim
has its `value`. `changes`, `before`, `after` and `role` are gone.

- An enricher returns `EnrichedField(field, claim)`. The assembler groups
  the claims by key and prints them with the printer of the `fields`
  statement; no record is written by hand.
- `enrich/readme.py` makes a claim for the licence and for each dataset.
  Their entries on the element are printed from that claim, in today's
  text, until 7.3 converts them. A run with the old and the new code on
  one model and card differs in the enrichment statement only.
- The exporter's credential mask reads the dataset's name in the key.
  It still reads `datasets:<name>` of an `enrichment/1` fragment, which a
  merge carries as it is.
- The schema is `generated/enrichment-2.schema.json`: a `fields` map whose
  claims each need a `value`.

## With the base-model rulings (#820)

- The record names what those rulings record: `Finetune` is `finetune` with
  `Change: form`, a word cut for its length has `Change: cut`, another word
  is as spelt. A placeholder, a `none` beside a base model and the model's
  own id have no claim. A `none` beside a caller's or a file's base models
  is in the conflict record only.
- Each claim is the one the model's own entry holds, with the value. At the
  default detail (`minimal`) the element's `fields` statement leaves out a
  plain declared claim (`filter_high_signal`), so there the enrichment
  record is the only one that shows it.
- A merge that leaves out the base models of one of several models of a name
  (`_fragments_same_name.py`) knows the record by its schema of any version:
  a fragment with an `enrichment/1` record is one too. The record itself
  stays, on the first model of the name, and still names the base model left
  out: the known gap of
  [fragment-relationship-amend.md](../../../implementation/fragment-relationship-amend.md).

## Taken, owner to confirm

1. A claim has its `location` (`#/license`, `#/datasets/<index>`), as the
   base model claims have. The sketch of question 4 shows none.
2. A field with several values has one key and a list: `base_model`, not
   `base_models:<n>`; `base_model_match`, not `base_model_match:<model>`.
3. A card that states no base model (`base_model: []`, `none`) is
   `base_model` with the value `""`, as the conflict record states it.
4. A dataset read from its Hub page address has the method `parsed` and
   the technique `url-path`, as its element's entry says. The old record
   said `yaml_frontmatter`.
5. The value of a kit comparison is the claim's own: the declared base
   model it agrees with. When the kit calls the match `gpt2` and the
   declared base model is `openai-community/gpt2`, the kit's own name for
   the match is no longer in the record, as it was in `enrichment/1`. The
   owner decides whether to keep it.
6. Two datasets whose names differ only in a masked URL value, or that
   read alike once a control character is escaped, share a key and are a
   list, in the order of the card.
7. The credential check reads a dataset's name, in the claim's key, that
   starts with `/` or `\` as an address with no scheme: `//u:p@h/d`,
   `//h/d?token=T`. `enrichment/1` was refused for it because its field,
   `datasets://...`, looked like a URL. One separator counts too, as it did
   there, so a dataset named `/me@work/d` is still told of. No other string
   is read so. The line and the fingerprint are of the name with `https:`
   in front. The `value` needs no such reading: it is always the key's name,
   in a list too.
   - `TOKEN@host:o/r` as a dataset name is no longer found: an scp-style
     address with no password. `enrichment/1` found it only because
     `datasets:` stood in front of it (`user:password@host`), and refused
     `git@github.com:o/r`, which holds no secret, by the same accident.
8. A dataset name that holds the six characters `\u202e` as text now gives
   the `[text-unsafe]` line, as a file or key name with them does.
9. A given SBOM (`embed-wheel --sbom`): a statement Pitloom writes is read
   by its strings and keys, at any depth, each for a URL or a token anywhere
   in it, and no longer as one value too. That reading showed one string's
   secret in the line of another's.
   - A source outcome string is read by its values and by each segment they
     do not state (an unknown key, a second `Note:`).
   - No longer found: what only the join of two strings made (a URL in one,
     `h/d?token=T` in the next), and an scp-style address with a password as
     a key (`u:p@h:o/r`): a file's name may look like one.
   - A value that a repeated key hides (`"a": 1, "a": 2`) is read too, in a
     build and a merge as well, at the pointer of the statement.
