---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: questions for the owner, and what was not checked

See also: [remote-routes.md](remote-routes.md) (the step page),
[claims.md](claims.md), [failures-and-limits.md](failures-and-limits.md),
[git-and-pypi.md](git-and-pypi.md), [pull-requests.md](pull-requests.md).

Before each question the pages named in the brief were searched
(`grep` for its words over `source.md`, `method.md`, `basis.md`,
`conflict.md`, `value-strength.md`, `reason.md`, `change.md`,
`asserter.md`, `asserter-licence.md`, `asserter-licence-points.md`,
`handover-0-25-2.md`, `reconcile-0-25-2.md`, `resweep-rulings.md`,
the folders `wiring-step-2/`, `wiring-step-3/`, `wiring-step-4/` and
the two measured pages), then the nearest hit read. Each question cites
that ruling and what it leaves open. None is answered yet.

## Q1. The name of a Hub model, and `hf.model_id`

Facts: the model's `name` and `extra_data.hf.model_id` are the id the
user gave, or the Hub's `id` when the two differ in letter case only
(`hub_model_name`); a moved model keeps the id given. Today:
`Source: Hugging Face Hub | Field: model_id` for both cases (seen).

Nearest: the measured page, "Ruled for steps 4 and 6", says (read, not
ruled) that `hf.model_id` comes "from no source (the id as given)";
[source.md](../source.md) has kinds `config` (a CLI flag) and `caller`,
neither naming a positional target; the field table of
[asserter.md](../asserter.md) has no row for the API's `id`.

- A. No entry: the id is the user's input, as a local file's path is.
  `loom model demo-org/demo-model` gives the name, no entry.
- B. When the Hub answered: `Source: Hugging Face Hub API | Kind:
  registry | Location: #/id | Asserter: other-party | Basis: declared`
  (the Hub names its repositories); when it did not: no entry.
  `loom model Demo-Org/Demo-Model` then carries the entry, as the
  spelling written is the Hub's.
- C. Always an entry, kind `config`, `sbom-author`, `declared` (the
  user named it).

Recommendation: B. It records the one case where a source changed the
value, and says nothing where the value is the user's own words.

## Q2. The notation of a card's front matter and of the Hub API answer

Facts: the card's YAML front matter is the part of `README.md` that
holds every card field Pitloom reads but the description (the body).
The API answer is JSON, read through `huggingface_hub`'s objects.

Nearest: [wiring-step-3/rulings.md](../wiring-step-3/rulings.md),
"Locations": a value inside a JSON document another part holds is
`<part>#<JSON Pointer>`, and a JSON header that is the source's own is
`#/__metadata__/...`; TOML keeps dotted keys. Nothing rules YAML or an
API answer; the examples write `Location: license` for a card
([examples/other-party.md](../examples/other-party.md), PD-4: an
illustration) and `safetensors.total` for the API (README worked
examples, stated as illustrations).

- A. JSON Pointer from the front matter's root, the label being the
  card: `Source: README.md | Location: #/base_model/0`; the API:
  `Source: Hugging Face Hub API | Location: #/safetensors/total`, keys
  spelt as the API spells them (`#/lastModified`). A description has
  no location.
- B. The part named: `front-matter#/base_model/0`; the API as in A.

Not offered: dotted keys (`base_model.0`, `safetensors.total`). For a
JSON value step 3 ruled them out ("Not chosen: a dotted path with a key
quoted as TOML does"); only a TOML source keeps dotted keys.

Recommendation: A. One notation for every JSON-shaped source; the
card's body has no structured address, so the front matter needs no
name. The same choice must serve the local card of step 3.

## Q3. The `Container` of a claim read from a repository

Facts: the card, the three JSON files and a licence file of a Hub
repository, a dataset's card, and every file of a Git checkout are read
from a repository. Today none has a container; a Git file's label is
its bare name (`phi-tiny-random.safetensors` read from folder
`models`).

Nearest: rule 2 of [source.md](../source.md) ("with `Container:` naming
the repository"); rule B (the state is written once, on the element; a
claim's `Container` leads there). The spelling is not ruled; the
examples write the Hub id (`Container: MiniMaxAI/MiniMax-H3`, ST-1).

- A. The Hub id: `demo-org/demo-model`; a dataset
  `datasets/org/data-one`; a Git repository its host and path.
- B. The repository's page URL: `https://huggingface.co/demo-org/demo-model`,
  `https://huggingface.co/datasets/org/data-one`, the Git URL cloned
  (user information dropped), and a label that is the file's path in
  the repository (`models/phi-tiny-random.safetensors`).

Not offered: the URL at the commit (`.../tree/<sha>`), which puts the
state on each claim; rule B of [source.md](../source.md): "Not taken:
the state on each claim".

Recommendation: B. One form for the Hub and Git; a model and a dataset
of the same id stay apart; the value equals `hf.url`.

## Q4. A route switched off or refused by its own rule

Facts: with `HF_HUB_OFFLINE` set (the library's switch), each Hub
request warns `offline-unusable` and the model keeps its id and URL
(read). With `HF_ENDPOINT` refused (not https, or holding credentials),
one `WARNING:` and nothing is asked (read). A Hub file whose download
redirects to a host not allowed warns `url-unsafe` (read). `--offline`
ends the Hub route with an error.

Nearest: the measured page, "Ruled for steps 5 and 6": `--offline` is
the setting `network_access`, and "To check at the build: whether a run
can be online with one route offline by its own rule". The reasons of
[reason.md](../reason.md) have none for an address refused by policy
(`outside-project` is the file case).

- A. A run-record setting `hub_access` (`on`, `off` for
  `HF_HUB_OFFLINE`, `endpoint-refused`), nothing on the elements, as
  `network_access`; a redirect refused gets `refused` with a new
  reason `address-refused` on the file's source.
- B. Nothing in the SBOM for the two switches (the user set them, or
  the environment did); the redirect as in A.

Not offered: an outcome on the model element for `HF_HUB_OFFLINE` or a
refused endpoint. These are facts of the whole run, and the ruling
says "A fact of the whole run is written once, in the run record; an
element carries only what happened to it."

Recommendation: A. It says in the SBOM why a Hub model has only its
id; only the per-file redirect is a fact of one source.

## Q5. The names of the Hub route's other limits

Facts ([failures-and-limits.md](failures-and-limits.md)): besides the
30-second limit (`hub_timeout`, ruled), a Hub file has a 120-second
download limit; a file a fixed cap by kind (JSON 16 MiB, card 1 MiB,
licence file 256 KiB) under the flag cap `--max-download-bytes`; at
most 20 datasets are looked up; at most 1000 are read from a card; a
description is cut at 500 characters. None has a setting name.

Nearest: O-17 (`hub_timeout`), RN and RR-2 (ids of the table in
[flip.md](../wiring-step-2/flip.md), recorded in
[flip-rulings.md](../wiring-step-2/flip-rulings.md): every limit a
reason points at is a named setting); the step 3 ruling on the
measured page (fixed reader limits as two settings `reader_field_limit`,
`reader_model_limit`, value `fixed`, the exact limit in `Note`).

Taken from the rulings, not asked: the 120-second limit is a setting of
its own, as every time limit is (O-17), proposed `hub_file_timeout:
120 s`; the flag cap is a setting with the flag's value, proposed
`download_size: 536870912 B`. Not offered, by the step 3 ruling ("Not
chosen: a `Limit` key, a setting per limit, a name per kind of
limit"): one setting per fixed limit. Not offered, by O-17 ("one word
for every time limit, which leaves the reader to guess the setting"):
the two time limits as one `hub_timeout`.

What is left: where the Hub's fixed limits go.

- A. Under the two step 3 settings: the description (500) and the
  card's dataset list (1000) cut a field, `reader_field_limit`; a file
  over its fixed cap is a source not read, `reader_model_limit`; the 20
  lookups too. The exact limit in `Note`.
- B. The two field cuts under `reader_field_limit`; the file caps and
  the 20 lookups under one new setting, `hub_fetch_limit: fixed`, the
  limit in `Note`. Against it stands the step 3 ruling, "Not chosen:
  ... a name per kind of limit". B differs in kind, not in grain: the
  step 3 names are for limits inside a reader of a held file, and
  these limit what is fetched over the network; the grain stays one
  setting for many fixed limits, the exact one in `Note`. Whether that
  difference is enough is the owner's.

Recommendation: A, as it keeps the step 3 grouping with no new name,
reading `reader_model_limit` as "a whole source not read". B if the
owner holds that a card or a lookup not fetched is no reader limit.

## Q6. The wheel's selection rule once the PyPI record goes

Facts: by the rule that an entry is about a value the SBOM holds
([README.md](../README.md#keys); step 4, Q8), seven of the eight
acquisition entries go at 6.2; only `release_version` names a value an
element holds (the package's version) and stays, with `Rule: latest`
([git-and-pypi.md](git-and-pypi.md)). `Rule: running-environment` (the
wheel picked because it fits the running environment) sits today only
on `compatible_wheels_skipped`, which goes. It is a selection rule of
the closed list of [conflict.md](../conflict.md).

Nearest: rule C of [source.md](../source.md) (a name asked for is
written beside the id it resolved to) covers `latest`, not a pick among
files of one release; nothing says where a file pick sits when no
claim about the file remains.

- A. It goes with the entry; stderr keeps the pick (`INFO:`).
- B. It moves to the package's `version` claim from the API (A5),
  beside `Rule: latest`: `Rule: latest, running-environment`.
Not offered: the rule on a claim of the package's hash (the Merkle root
of the wheel picked). That would write an entry on a hash Pitloom
measured, and P-2 of [flip.md](../wiring-step-2/flip.md) rules "a
measured hash has no entry; the default is stated once".

Recommendation: A. The version is not what was picked; the pick comes back
with the later idea of a file property ([git-and-pypi.md](git-and-pypi.md)).

## Q7. `minimal` when the label `Hugging Face Hub` splits

Facts: `hugging face hub` is in `TRANSPARENT_SOURCES`; at `minimal` a
Hub model keeps 4 of 21 entries today, those with a method word and the
licence (seen). PyPI labels are not in the set: a PyPI claim is kept.
After the split, the Hub's entries have kinds `card`, `repository` and
`registry`; `registry` is also the PyPI JSON API's (the `version` claim
A5, and the dependency lookups of step 5).

Nearest: R-3 of [flip.md](../wiring-step-2/flip.md) ("keeps exactly
what it keeps today", recorded in
[flip-rulings.md](../wiring-step-2/flip-rulings.md)) and "what high
signal should mean" left open until every area is wired; step 4's plan
says new labels need the rule restated by kind
([../wiring-step-4/pull-requests.md](../wiring-step-4/pull-requests.md)).
Rule 1 of [source.md](../source.md): no code compares labels.

With the rule as written, the claims with `other-party` (`release_time`,
`doi`, `base_model_relation`, the parts `hf.author`, `hf.created_at`,
`hf.last_modified`, `hf.arxiv`) would be kept at `minimal`, as it keeps
every claim whose asserter is not `originator`; today they are dropped
(read from the rule, not run). So no restatement by kind alone keeps
today's set, and every option but C reverses R-3 and needs the owner's
word.

- A. Transparent kinds gain `card` and `repository`, not `registry`:
  more is kept than today (the `other-party` claims above, and the Hub
  API's `originator` claims, `version` and `extra_data.hf.sha`). A
  reversal of R-3.
- B. `registry` transparent too: the `other-party` claims are still
  kept, and a pinned PyPI `version` claim (`originator`, no rule) and
  a dependency's PyPI licence (step 5) are dropped where they are kept
  today. A reversal of R-3, in both directions.
- C. Exactly today's set: the `minimal` rule gains a closed table by
  element type and field (a Hub model's and a Hub dataset's fields,
  each dropped or kept as today), keyed on Pitloom's field names, never
  on a label; it goes when "high signal" is decided after step 9.

Recommendation: C, as R-3 stands; if the owner prefers fewer rules
over parity, A, named as a reversal of R-3.

## Q8. Where the Git commit is written

Facts: the Git route resolves the commit (`GitCheckout.commit`) and
writes it nowhere (seen). [source.md](../source.md) lists six places
and says "an external identifier of type `swhid` holds it. Which of the
places is used is a choice of the code stage", with a format-gap entry
for the download location's syntax.

- A. `externalIdentifier` `swhid`: `swh:1:rev:<commit>;origin=<URL>`,
  and its claim carries the ref (Rule C).
- B. `software_downloadLocation`: `git+https://<host>/<path>@<commit>#subdirectory=<folder>`.
- C. Both.

Recommendation: C, if a format gap entry is acceptable for B's syntax;
else A. A holds the commit in the one typed form; B is where a reader
looks for "where it came from" and also holds the folder.

## Q9. The keys of "a revision asked for, and another read"

Facts: a Hub URL naming a revision is read at the default branch with a
warning; with no `sha` from the Hub, the files are read at the default
branch and no commit is known.

Nearest: [source.md](../source.md), open point 2 ("the keys of the row
'a revision, and another was read' ... and where on the element it
sits") and C8 of [resweep-rulings.md](../resweep-rulings.md)
(`Rule: default-branch` also when no commit is known; where is open).

- A. One claim, `Location` or `Value` of what was read, and the
  revision asked for in `Note: asked main-v2` (for example); with no
  commit known, `Rule: default-branch` on each claim of a file read.
- B. Two claims for the field: the one read, and the one asked for
  with `Asserter: sbom-author` (the user named it).
- C. Two `Location` values on the claim (the first candidate of open
  point 2): the ref read and the revision asked for, as a JSON list.
  Against it: a list of locations means "one value from several keys"
  (the ruling of step 4 and 6), not "read here, asked there".
- D. A `Rule` with the revision asked for (the second candidate):
  `Rule: default-branch` beside the revision named. Against it: `Rule`
  holds words of a closed list ([README.md](../README.md#keys), "one
  key with two groups of values"), and a revision is no such word.

Recommendation: A; `Note` takes free text and carries no meaning a
reader must parse.

The PyPI half. A URL that spells the version otherwise than PyPI
(`1.0` for `1.0.0`) writes `Normalized-From: 1.0` today. By
[change.md](../change.md) ("Fields that change today": "a version as a
URL spelled it" is `form`; `Written` holds the value "whenever a step
other than `form` changed it") the spelling as given has no key in
the new form, so it vanishes. Not offered: `Written` with `respelled`
(the page names the step `form`).

- A. Let it go: the format calls the two equal, and stderr names the
  URL given.
- B. Keep it in `Note: asked 1.0` on the `version` claim (A5).

Recommendation: A.

## Q10. Technique names for this step

Facts: two new techniques are proposed in [claims.md](claims.md),
`tag-prefix` (`parsed`) and `card-paragraph` (`parsed`); the defaults
use `identifier-composition` (`synthesized`, proposed on the measured
page). The three `read` rows with no technique need none
([claims.md](claims.md), last section).

Nearest: [method.md](../method.md), "Adding a technique" (reuse an
existing technique for the same operation; no tool, format or basis
word); the measured page (`identifier-composition` proposed, not ruled).

- A. The names as proposed.
- B. `list-item-prefix` for `tag-prefix`; `first-paragraph` for
  `card-paragraph`.

Not offered: no technique for the tag prefix, with a new `Change` kind
for the prefix cut: the step kinds are closed ([change.md](../change.md),
"Six kinds ... Closed").

Recommendation: A.

## Q11. To confirm: the composed-value ruling reaches step 6

Facts: two values on the Hub route are composed by Pitloom, never read:
`extra_data.hf.url` and the page URL of a dataset named by a bare id
([claims.md](claims.md), "Composed values").

Nearest: the measured page, "Ruled for steps 3 to 5: a value the tool
composes": a default in the run record, an entry on an element only
where its case differs; "Not chosen: an entry for the package URL on
each element". Its heading names steps 3 to 5.

- A. The ruling reaches step 6: two defaults, `download_url` (applies
  to `dataset`) and `extra_data.hf.url` (applies to `ai-model`), names
  proposed.
- B. Step 6 is outside it: an entry on each element, `sbom-tool`,
  `synthesized`, `identifier-composition`.

Recommendation: A; nothing in the ruling's reasons is particular to
steps 3 to 5.

## Not checked

Above all, what only a network run shows:

- The raw key spellings of the Hub API answer (`lastModified`,
  `createdAt`, `safetensors.total`): Pitloom reads the library's
  attributes; the notation of Q2 needs the raw names.
- Whether a gated model's `model_info()` raises `GatedRepoError` (a
  warning) or `RepositoryNotFoundError` (the run ends), for 401 and 403;
  what the Hub answers with 429; whether `huggingface_hub` retries.
- Whether the Hub's prefixed tags (`arxiv:`, `doi:`, `dataset:`,
  `base_model:`) are all computed by the Hub, or some copied from the
  card ([claims.md](claims.md) reads them as added by the Hub).
- Whether the Hub computes `safetensors.total` for the revision asked
  ([source.md](../source.md), D, not checked there either).
- A real dataset's `dataset_info()`, a real card's front matter of many
  shapes, a real CDN redirect; the 120-second deadline; any `network`
  test (none was run).
- The PyPI address route and the Git route on real hosts; the
  `Normalized-From` case was not run by this plan (a test holds it).

Also not checked: the step 3 plan (not in the repository) and PR 2.3b's
branch (read through [flip.md](../wiring-step-2/flip.md) only); whether
`claim_entry` accepts an `other-party` claim printed with no `Method`
(6.1 needs it for H9, H10 and H16); the dataset cap of 1000 and the name cap
(read only); Windows (no path is in the proposed records but the Git
label in Q3 B, a POSIX path inside the repository); the second count of
any number on these pages (each counted once).
