---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: what a weight-comparison score says about lineage

See also: [README.md](README.md) (index of these notes),
[model-file-metadata.md](model-file-metadata.md) (what a file and a card
*state* about a base model; not repeated here),
[model-metadata-mining-paper.md](../../design/model-metadata-mining-paper.md)
(the paper idea on stated metadata),
[slice-8.md](../model-claims-replay/slice-8.md) and
[slice-8-review.md](../model-claims-replay/slice-8-review.md) (what was built
and what its reviews found),
[kit.md](../model-claims-replay/open-rulings/kit.md) (rulings R-55 to R-70),
[sbom-format-gaps-model-provenance.md](../../design/sbom-format-gaps-model-provenance.md)
(FG-40 to FG-42) and the user page `docs/model-provenance-kit.md`.

A model card states a base model; nothing in it proves the statement. Since
#758 (merged 2026-12-18, released in 0.26.0) `--provenance-scan` runs Cisco's
Model Provenance Kit, which compares the weights, and records the result beside
the statement.

The scores here come from the seven captured reports in
`tests/fixtures/provenance-kit/`: kit 1.2.0, database `deep-signals-v2`,
captured 2026-11-28. All are small GPT-2-style models. **Every score is
(provisional)**: another kit version or database can change it. Seven reports
show that a case exists, never how often. "Replayed" means that a captured
report was given to Pitloom's own reader and enricher on 2026-12-30, with a
stand-in for the runner and a model named `ft`; the kit was not run. (The name
matters: a model called `gpt2` that matches `gpt2` is not recorded, since the
link would be to itself; one `INFO:` line says so.)

## The scores by tier

The kit gives a metadata fingerprint score (`mfi_score`) with a tier, a weight
score (`identity_score`), and one score it decides by (`pipeline_score`). The
captures hold tiers 1 and 3 only. "Fine-tune" is
`bkwalsh/distilgpt2-finetuned-wikitext2`, whose base is
`distilbert/distilgpt2`.

| Pair | Tier, `mfi_score` | `identity_score` | `pipeline_score` | Kit's decision | Pitloom records |
| :--- | :--- | :--- | :--- | :--- | :--- |
| gpt2, and gpt2 in the database | 1, 1.0 | 1.0 | 1.0 | `Confirmed Match` | two claims |
| Fine-tune and its base | 1, 1.0 | 0.8293 | 0.8293 | `Confirmed Match` | one claim |
| Fine-tune, and a copy with two config values edited | 3, 0.8351 | 1.0 | 1.0 | `High-Confidence Match` | no claim |
| distilgpt2 and `sshleifer/tiny-gpt2` | 3, 0.7339 | 0.4639 | 0.4639 | `Not Matched` | no claim |
| Fine-tune and gpt2 | 3, 0.7177 | 0.5986 | 0.5986 | `Not Matched` | no claim |
| gpt2 and starcoder2-7b | 3, 0.4409 | 0.6908 | 0.65 | `Not Matched` | no claim |
| Fine-tune and roberta-base, no fingerprints installed | 3, 0.7903 | `null` | 0.7903 | `Metadata Match (unverified)` | no claim |

## What each score can and cannot show

1. **The same field holds two kinds of evidence.** With weight fingerprints
   installed, the fine-tune scores `pipeline_score` 0.5986 against gpt2, equal
   to its `identity_score`. Without them the same pair scores 0.7177, equal to
   its `mfi_score`: a comparison of configurations. The number rose because
   the better evidence was missing. (Fixtures, #758.)
   Do: never read or plot `pipeline_score` without knowing whether
   `identity_score` is `null`.

2. **The configuration score can rank another family first.** With no
   fingerprints, the nearest model to a GPT-2 fine-tune is roberta-base
   (0.7903), then stablelm-3b-4e1t (0.7257), then gpt2 (0.7177), although the
   report itself gives the model's type as `gpt2`. All three are
   `Metadata Match (unverified)`, and Pitloom records none. (#758.)
   Do: treat a tier 3 metadata score as a way to choose what to compare, not as
   evidence of descent.

3. **A higher weight score does not mean a closer relation.** gpt2 against
   starcoder2-7b gives `identity_score` 0.6908. The fine-tune against gpt2,
   both of type `gpt2`, gives 0.5986. Both are `Not Matched`. So below a
   confirmed match the order carries no lineage. (#758.)
   Do: never publish the nearest unconfirmed candidate as a "likely parent";
   Pitloom gives their count on stderr and records none.

4. **The kit caps its own score, so the two scores can differ.** For
   gpt2 against starcoder2-3b and starcoder2-7b the weight scores are 0.6769
   and 0.6908 and the `pipeline_score` is 0.65 for both. Their `wvc` signal is
   0.004 and 0.0024; the reading of kit 1.2.0 recorded at R-70 says that the
   score is capped for a `wvc` under 0.01. Two different measurements then look
   equal. (#812.)
   Do: keep the weight score beside the decision score, each in its report's
   own spelling.

5. **A tokenizer score can point the wrong way.** The confirmed fine-tune has
   `tokenizer_score` 0.092, because one side ships no tokenizer files
   (`tests/fixtures/provenance-kit/README.md`). The pair that is `Not Matched`,
   distilgpt2 and tiny-gpt2, has 1.0. Pitloom keeps three scores
   (`SCORE_KEYS`: `pipeline_score`, `identity_score`, `mfi_score`), so neither
   the tokenizer score nor the tier is in the SBOM. (#758.)
   Do: a missing file must not read as a difference; leave out a score whose
   input was absent.

6. **Equal weights can fail to be a confirmed match.** With `n_layer` and
   `vocab_size` edited in `config.json`, the weights still give
   `identity_score` 1.0, but the tier falls from 1 to 3, `verification` becomes
   `weights_only` and the decision `High-Confidence Match`. Pitloom asks for
   `weights_agree` and `Confirmed Match`, both exactly. Replayed, this gives no
   claim and the outcome `inconclusive`, reason `no-match`. The one useful
   trace is a `WARNING:` (`model-config-conflict`): `vocab_size declared 32000
   observed 50257, num_hidden_layers declared 12 observed 6`. It is on stderr
   only (FG-42). (#758.)
   Do: say of `no-match` that no match was *confirmed*. It is not a finding
   that the weights differ.

7. **`no-match` can also mean that no weights were compared.** Two scans of the
   same fine-tune, one with the fingerprint database and one without, were
   replayed. Both give the same outcome, `inconclusive`, `no-match`, note
   `cisco-ai-provenance-kit scan`. The separate reason `no-weight-signals`
   (#780) does not catch the second: it reads `has_weight_signals`, which is
   about the scanned model and is `true` in both reports, while every
   reference score is `null`. `Reference` is a key of a claim, so an outcome
   does not say which database was used either. Since 0.26.1 the second is
   `no-reference` ([design](../../design/provenance-taxonomy/no-reference.md)).
   The report alone cannot tell: with the database installed, a scan drops
   every candidate under its threshold before it keeps the best three, so all
   three can be uncompared while others were compared (seen with one
   fingerprint installed: `gemma-2b`, 0.4207, was compared and not listed).
   Do: record what a negative result was searched in, and keep "compared and
   not found" apart from "nothing to compare with".

8. **A scan can only find what its database holds.** The fine-tune's true base
   is not in the database: a scan gives three candidates, all `Not Matched`. A
   direct `compare` with the declared base confirms it at 0.8293. So a scan
   answers "which known model is this", and a compare "is the stated base
   right". (#758.)
   Do: when a base is stated, compare with it; do not count a scan's silence
   against the card.

9. **No score states a direction.** A `compare` report names its operands
   `model_a` and `model_b`, as typed, and has no key for which came from which.
   A match fits parent and child, child and parent, two children of one parent,
   or a copy. (#758; FG-40.)
   Do: take the direction from a statement or a date, never from similarity.

## How Pitloom records them

10. **A match is not written as descent.** The card's base stays
    `descendantOf`. A match with an undeclared model is a relationship `other`
    with the comment `weight match: sharesWeightsWith`, since SPDX 3.0.1 has no
    symmetric type for it (#758; the comment's present form is from #776).
    When the match is the declared base there is no second edge: the claim
    points at the card's claim with `Agrees`.
    Do: use the nearest type that is true, and put the missing word where a
    program can find it.

11. **Stated and derived stay two claims.** The card's is `Asserter:
    originator`, `Basis: declared`, field `base_model`. The kit's is `Asserter:
    sbom-tool`, `Method: matched`, `Basis: detected`, field `base_model_match`,
    source the weight file. The scores are in its `Note`, as text, and `Tool`
    names whose they are. A score is not turned into a confidence of Pitloom's
    (#758; the user page says so since #850).
    Do: keep a third party's score under its own name, next to the tool and
    version that gave it.

12. **One match can give two claims, each with only its own scores.** The gpt2
    scan gives `weight-comparison` (`pipeline_score 1.0; identity_score 1.0`)
    and, since the configuration is exact, `architecture-comparison`
    (`mfi_score 1.0`). A `compare` gives one claim with no technique and all
    three scores: it names no best match in a set. (#758.)
    Do: count models, not claims, when counting matches.

13. **A rejected statement is recorded less than a contradicted one.** A match
    with another model than the declared base gives a conflict record. A
    compare that says `Not Matched` gives a `WARNING:` (`base-model-conflict`)
    and `inconclusive` / `no-match`, but no conflict record: the record has no
    value for "not this model". Ruled so, and kept when the record was reworked
    (R-68; #877).
    Do: a study of disagreement must read outcomes and conflict records
    together; the records alone miss every rejected base.

14. **A short name cannot be tied to an owner by guessing.** The kit calls its
    model `gpt2`; the owner shows only in `family_id`, without punctuation
    (`openaicommunity--gpt`). Pitloom accepts it as `openai-community/gpt2`
    when the owner agrees. Against a declared `acme/gpt2`, replayed, it says
    `base-model-ambiguous`, links the match, and writes neither agreement nor
    conflict (#758). With several declared bases the claim's value is the Hub
    id, and at first the kit's own name was lost; the note now ends `the kit
    names it gpt2` (#853).
    Do: allow "cannot tell" as a verdict, and keep the tool's spelling when you
    replace it.

15. **A model not checked must not look like a model that passed.** The kit
    reads no GGUF or ONNX file, and only one of several declared bases is
    compared. Until #850 this was a `WARNING:` only. Now the SBOM has the
    outcome `refused`, reason `tool-not-applicable`; a base not in the local
    cache is `refused`, `not-cached` (#780).
    Do: record "not run" as its own result, with the cause.

16. **The reference set is part of the result.** The kit's reports do not name
    their database. Pitloom reads the marker the kit's download leaves and
    writes `Reference: deep-signals-v2 sha256:<hex>`. That digest is what the
    marker declares; it is not measured again. With another database and no
    marker it is `catalog sha256:<hex>`, of the manifest, measured (#758). The
    format has no property for either (FG-41).
    Do: pin the kit's version and its database together, and say which digests
    you measured.

## What failed, and what found it

17. **One scan became a claim on every weight file of a folder.** The kit takes
    a folder and its report names no file, so two unrelated files each got the
    match. The first independent review found this (blocker B2). The first fix
    was partial: the second review found a run credited to a file the kit never
    loads, such as `weights.safetensors`. Both are recorded in
    [slice-8-review.md](../model-claims-replay/slice-8-review.md) (#758).
    Do: before attaching a result to a file, establish which file the tool
    opened.

18. **The report cannot say which weights were loaded.** When a folder holds
    `model.safetensors` and `pytorch_model.bin`, the kit goes on to the next
    when one fails to load, and only its private cache says which it used. Such
    folders were first refused. Since #780 the run counts only when that cache
    entry says `full` and the expected loader. The entry is a private format,
    so it is read for `1.2.*` only.
    Do: ask for the loaded file's name and digest in a tool's report; a score
    without them is about a folder.

19. **A ruling was reversed when the scoring code was read.** It was ruled
    that `pipeline_score` go on the claim of the technique its tier says. The
    kit's module text says that tiers 1 and 2 give the metadata score. The
    recorded reading of its `decide()` says otherwise: the weight score is used
    at every tier when there is one. The confirmed fine-tune shows it: tier 1,
    `mfi_score` 1.0, `pipeline_score` 0.8293. The rule would have filed weight
    evidence as metadata evidence. (R-70; #812 records why, #843 the final
    ruling, "keep as built".)
    Do: check what a score means against its code and one real report, not
    against its documentation.

20. **A detection was once labelled as declared.** In the conflict record the
    role was fixed per slot, so the kit's side read `declared`. #775 takes it
    from the claim itself (R-57), and since #877 each side of a base model
    conflict states its own claim's asserter and basis.
    Do: derive a label of evidence from the evidence, never from its position.

21. **Tests of hostile text missed hostile shape.** A 2.4 KB report nested 600
    levels ended the whole command with a recursion error, and a score of `NaN`
    reached a claim's `Note`. An independent review found that the tests named
    for this ruling held hostile strings only. A report over 16 levels, or with
    `NaN`, is now refused; the kit's own nest 4 (slice-8-review.md, #758).
    Do: test the shape and the number, not only the text, of another program's
    output.

## For a paper

- The captures support "such a case exists". They support no rate, threshold
  or accuracy: there is no labelled set of true and false parents.
- The two halves differ in failure. A stated base can be wrong or one
  generation off ([model-file-metadata.md](model-file-metadata.md)); a measured
  match can be right and still not say who came first.
- Report four results, not two: confirmed, not matched, not confirmed, and not
  run.

## Not checked

From records alone, not run again or read in code for this page:

- What kit 1.2.0 does inside (items 4, 18 and 19: `decide()`, the 0.01 limit,
  the fall through to other weights, the module text): from R-70 and the slice
  8 pages. The kit's source was not opened.
- What the code did before a fix (items 14, 15, 17, 18, 20 and 21), and who
  found it: from the PR texts, `kit.md` and the slice 8 pages. The old commits
  were not run. The present behaviour was read in code.
- How the captures were made: from the fixtures' README. That the two edited
  config values are the only change in the copy comes from there too.

Not checked at all:

- Any score today: the kit was not run, and no newer kit or database was
  tried.
- Tier 2: no capture has it. Nor has any a quantised or merged model, an
  adapter, or a model trained from scratch on a known configuration.
- How often a declared base is rejected, or an undeclared one found, on real
  models: no public sample exists here.
- The real kit on Windows: the slice's record says that part was by reading
  only.
