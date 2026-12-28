---
Created: 2026-12-09
Last-Modified: 2026-12-09
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Wiring step 6: questions 9 to 11 for the owner

See also: [questions.md](questions.md) (questions 1 to 8, all ruled,
how each question was searched for first, and what was not checked),
[remote-routes.md](remote-routes.md) (the step page),
[pull-requests.md](pull-requests.md).

Status (2026-12-09): all three are ruled (owner): Q9 (both halves,
with the key `asked`), Q10 (`tag-prefix`, `first-paragraph`), Q11 (A,
two run-record defaults). No step 6 question is open.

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

### Ruled (owner, 2026-12-09): the Hub half, option E

E was put to the owner after this page was drafted, in answer to the
owner's point that B is easier for a tool to read than a `Note`. Ruled
("E, measure it"), then its shape (option A of two):

- each claim of a file read at the default branch carries
  `Rule: default-branch` and nothing else about the revision: no `Note`,
  no second claim;
- the revision asked for is written once, in the run record, with the
  repository it was asked of, and only when a revision was asked for;
- what was read stays on the element (`version`, the commit the Hub
  states); the run record does not repeat it.

Put to the owner, not chosen: A to D above; for the shape, repeating
the revision read in the run record as a map by repository.

Measured by reading the code on main (no run; a run needs the network):
a merge needs no new rule, as each fragment's run record keeps its own
scope and its id is a hash of its content
(`assemble/spdx3/_run_record_merge.py`, `RunReach._adopt`); only a Hub
model URL can name a revision (`extract/remote/_hub_url.py`,
`url_revision`), so a run has at most one; the revision read is a fact
of each repository, not of the run (the model's files at the Hub's
`sha`, each dataset repository at its own).

The key and its form were ruled next (below). To verify at the
build: that the run-record check accepts the new key (a record with
an unknown key is refused at a merge today).

### Ruled (owner, 2026-12-09): one key `asked`, and the PyPI half

Put to the owner after the Hub half, as option C of the PyPI half
(beside A and B above), then in two forms (one key `asked`; a key per
kind, `version` and `revision`). Ruled: "C with single `asked` key +
`target` + the rule and criteria of redirection, and measure it".

- The run record has one key `asked`, written only when the SBOM
  differs from what was asked for; absent otherwise.
- `target` in it is the address asked for (the Pitloom word for what
  the user pointed at; not `container`, which on a claim says where a
  source file sits).
- The Hub half above takes this form (the field names `revision` and
  `version` are this session's, shown to the owner in the examples):
  `"asked": {"target": "https://huggingface.co/owner/name", "revision": "main-v2"}`.
- The PyPI half: a version the URL spells otherwise than PyPI is kept,
  `"asked": {"target": "https://pypi.org/project/demo/", "version": "1.0"}`;
  the `version` claim reads `1.0.0` from the PyPI answer and carries
  no `Note`. `Normalized-From` goes.
- A redirect:
  1. one that changes which repository or project was read (a rename,
     a move, a name PyPI spells otherwise): the SBOM writes what was
     read, and `asked` keeps the address asked for (`target` alone
     means the address differs);
  2. one that only changes where the bytes come from (a file host, a
     content network, `http` to `https`): not recorded;
  3. one refused: a source outcome `refused` with `address-refused`
     (Q4), not `asked`.

Put to the owner in the same exchange, with no objection (not ruled in
words): `target` holds the address as asked, credentials dropped and
nothing else changed; a soft link given as a local path writes no
`asked` (the request was honoured, and the link's target is a path of
the machine that ran Pitloom; a link out of the project or a dangling
one is a source outcome); a later kind of request not honoured adds a
field (`path`, for a Hub URL naming a file where the repository is
read).

Not chosen: A (let the spelling go), B (a `Note` on the `version`
claim), a key per kind.

### Measured after the ruling (2026-12-09)

Read in the code on main, except the soft link, which was run (offline,
one benign GGUF fixture), and three requests to the servers (below).
No Pitloom run over the network.

| Route | Redirects today | In the SBOM today | What the ruling changes at the build |
| --- | --- | --- | --- |
| Hub, files | followed by Pitloom's own client, each hop checked against the host list, a cap on hops (`extract/remote/_http_fetch.py`); the final address is only said on stderr (`INFO`, `url-moved`; since 0.26.0 not for the Hub's own storage) | the address as asked | nothing (kind 2); a refused hop becomes a source outcome (kind 3) |
| Hub, a repository that moved to another id | later files are asked of the id the Hub answered (`huggingface_fetch.py`, line 380) | the id as typed, unless the two differ in letter case only, with a `WARNING` (`_hub_api.py`, `hub_model_name`) | the name is the id answered (Q1, ruled B) and `asked.target` holds the address typed (kind 1): a value change, to show in PR 6.2 |
| PyPI | the same client; the request uses the canonical project name (`pypi_url.py`) | name: the canonical name, not the answer's `info.name` (only checked equal); version: `info.version`; `Normalized-From` for the version only | `asked` with `version` when the spelling differs; a name typed otherwise shows in `asked.target` |
| Git | `git` runs with `http.followRedirects=false`; Pitloom follows the hops itself before the clone (`_git_redirect.py`) and clones the final address; one from https to http is a `WARNING` (`url-moved/downgrade`) | the final address (`git.py`, `repo_url=clone_url`) | `asked.target` holds the address typed (kind 1) |

So the limit named when the question was put ("a redirect followed
inside `git` is not reported") was wrong: Pitloom knows the final
address on the Git route and writes it.

The repository's record (`model_info()`) is asked by the Hub library's
own client, not Pitloom's. Read in the library installed here
(`huggingface_hub` 2.5.0, `utils/_http.py`, `default_client_factory`;
other versions in the supported range were not read): the client
follows redirects (`follow_redirects=True`, the client library's own
cap on hops), to any host; Pitloom sets no client of its own
(`extract/remote/huggingface_fetch.py`, `_load_model_info`), so its
host list does not act on this call and the final address is not
reported to it. What Pitloom learns is the answer's `id`, which is
enough for kind 1 (a moved repository). A hop of this call to a host
not allowed is neither refused nor recorded: kind 3 holds for the
files only. Already on the roadmap ("Hub API calls bypass the fetch
policy", [roadmap.md](../../roadmap.md)); not fixed by step 6.

Asked of the servers (2026-12-09, with the owner's leave to use the
network; headers only, one name each, so a sample, not a rule):

| Asked | Answer |
| --- | --- |
| Hub API, a model that moved (`bert-base-uncased`) | `307`, `location: /api/models/google-bert/bert-base-uncased` (the same host); followed, the answer's `id` is `google-bert/bert-base-uncased` |
| PyPI JSON API, a name spelled otherwise (`Flask_SQLAlchemy`) | `200`, no redirect |
| GitHub, the Git address of a repository that moved (`mitsuhiko/flask.git/info/refs`) | `200`, no redirect: the server answers under the old name |

So on the Hub a move is seen through the answer's `id` (kind 1 can be
written). On GitHub this one moved repository gave no redirect at
all: there the address asked for is the address written, the move is
not known to Pitloom, and `asked` is not due. The commit still pins
the content.

### What a run can know, without and with the network

Asked for by the owner (2026-12-09), from the measurements above.

| Fact | Without the network (`--offline`, a local file) | With the network |
| --- | --- | --- |
| the revision a Hub URL asks for | known (it is in the URL) | known |
| the revision read (the commit) | not known | known when the Hub states `sha` |
| a Hub repository that moved | not known | known, by the answer's `id`: `asked.target` |
| a PyPI version spelled otherwise | no such run (the route needs the network) | known: `asked.version` |
| a Git address that redirects | not known | known when the server redirects (Pitloom follows the hops itself) |
| a Git repository that moved, where the server gives no redirect | not known | not known (the GitHub sample): the address asked for is the one written |
| a hop of the Hub library's own call to another host | none | followed, not seen by Pitloom |
| the target of a soft link | known on the machine, not written (by the rule) | the same |

So `asked` says only what the network told Pitloom: no `asked` means
"no difference known", not "no difference". The run record's setting
`hub_access` (Q4) tells a reader which column a Hub run was in. To
say in the user page at PR 6.2.

The soft link: a link `snap/model.gguf` to `blobs/abc123` and a plain
copy named `model.gguf` gave byte-identical SBOMs; neither `abc123`
nor an absolute path is in the output; the name written is the last
part of the path as typed (`model_path.name` in the readers). So
nothing differs from the request and no `asked` is due.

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

### Ruled (owner, 2026-12-09): `tag-prefix` and `first-paragraph`

The owner first said A, then "switch to mixed"; the second word
stands. "Mixed" was this session's pick of one name from each option:
`tag-prefix` from A and `first-paragraph` from B (in place of
`card-paragraph`), both class `parsed`. Not chosen: A as a
whole, B as a whole. This session's reason for the mixed pick, on
which the owner did not comment: `first-paragraph` can serve a README
that is not a card later. Not registered yet: PR 6.2 registers both
([method.md](../method.md), "Techniques").

## Q11. To confirm: the composed-value ruling reaches step 6

Facts: two values on the Hub route are composed by Pitloom, never read:
`extra_data.hf.url` and the page URL of a dataset named by a bare id
([claims.md](claims.md), "Composed values").

Nearest: the measured page, "Ruled for steps 3 to 5: a value the tool
composes": a default in the run record, an entry on an element only
where its case differs; "Not chosen: an entry for the package URL on
each element". Its heading names steps 3 to 5.

- A. The ruling reaches step 6: two defaults, `download_url` (applies
  to `dataset`) and `extra_data.hf.url` (applies to `model`, the word
  ruled under O-16 of
  [flip-rulings.md](../wiring-step-2/flip-rulings.md#names-and-words-of-the-run-record);
  `ai-model` when this page was drafted), names
  proposed.
- B. Step 6 is outside it: an entry on each element, `sbom-tool`,
  `synthesized`, `identifier-composition`.

Recommendation: A; nothing in the ruling's reasons is particular to
steps 3 to 5.

### Ruled (owner, 2026-12-09): A

The ruling on a value the tool composes reaches step 6: two run-record
defaults, `download_url` (`applies_to` `dataset`) and
`extra_data.hf.url` (`applies_to` `model`). The key names are still
this session's proposal (O-15), not ruled. Not chosen: B.

The owner added: "the layers and lookup criteria should be noted
somewhere. it will be shared principle." Noted in
[default-lookup.md](../default-lookup.md), with the lookup as it was
put to the owner and what of it is built. The owner also said a user
may be able to adjust defaults later; no design exists, and it is not
planned work.
