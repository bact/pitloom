---
Created: 2026-12-30
Last-Modified: 2026-12-30
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Field notes: finding credentials in an SBOM

See also: [README.md](README.md) (index of these notes),
[credential-detect-and-refuse.md](../credential-detect-and-refuse.md) (the
decision and what was built),
[credential-leak-fixes.md](../credential-leak-fixes.md) (the sinks, the probe
corpus, the gaps), [remote-fetch-hardening.md](remote-fetch-hardening.md),
[raw-exception-text-leaks-paths.md](raw-exception-text-leaks-paths.md). For
users: `docs/url-credentials.md` and `docs/url-credentials-not-detected.md`.

An SBOM is published, and its URLs come from files people wrote by hand. These
notes cover the work from #721 to #1001 (0.26.0) on the policy of 0.25.0:
detect, then warn or refuse. *Run* means run on `main` at eaae11b53 on
2026-12-30; *record* means taken from the PR or its commits and not run again,
and so is an item with no mark. All credentials here are made up.

## 1. The policy

- **Detecting is easier than rewriting.** The first design took credentials out
  of the SBOM. Seven review rounds each found a fault in the fix of the round
  before, most of them in the rewriting: text damaged, an address that was none
  changed, two ids made equal. A rewriter must find the exact span and leave the
  rest; a detector must only answer "could this be one", and a false answer
  costs the user one option.
  Do: detect, name the place, and let the user change the source.
- **Warn by default, refuse by choice.** *Run*: a project whose `Homepage` is
  `https://u:S3CRET@host.example/x` gives exit 0, an SBOM with the password in
  it (twice) and one `WARNING:`; with `--refuse-url-credentials`, exit 1, no
  file, and an `ERROR:` with a fingerprint to accept. The strict default was
  built first and reversed before it was released.
  Do: state the cost of the default plainly. Here it is that a warning can be
  missed and a published SBOM cannot be recalled.
- **The exception list names values, not places.** *Run*: the fingerprint is the
  first 16 hex digits of the SHA-256 of the whole field value. A change anywhere
  in the value needs a new review, and the list does not show the secret.
  Do: accept a reviewed value by its hash, never by "ignore this field".

## 2. What a credential looks like

- **Some harmless values have the shape.** *Run*: `build:42@ci:linux` and
  `https://h.example/?v=10%3A30%40ab%3Ac` (which decodes to `10:30@ab:c`) are
  both found as a password in an scp-style address. No rule tells them from
  `user:pw@host:path`.
  Do: publish the false positives you know, with the way to accept one.
- **Some names look secret and are not, and the reverse.** *Run*: of a signed
  URL's `Policy`, `Signature` and `Key-Pair-Id` only the signature is found:
  without it the others open nothing. `?session=1` is a weak finding, warned of
  and never refused; the value of `?code=1` is written masked, with an `INFO:`.
  Do: give names three classes: secret, perhaps, no.
- **Read a URL as its readers do.** Clients drop a tab or a line break inside a
  URL, so a password can stand behind one. In #962 the check found it while the
  line it printed still showed it: detector and masker read the text
  differently.
  Do: test that no finding's own message holds the secret, over the whole probe
  corpus and every encoding depth.
- **Leave prose to a secret scanner, except your own.** A description or a
  licence text is not searched for bare tokens: an example in a README must not
  stop a build. The generator's own notes about a source are searched (#1000);
  before that only one command, which embeds a given SBOM, told of a token
  there.
  Do: split text by who wrote it, not by the type of the field.

## 3. Where a credential hides

- **In a name.** A requirement that is a URL without a package name gave its
  whole text, with the password, to the package's name, PURL and comment, and
  nothing was said: the check read URL fields only (#962). It now reads every
  string of the graph but for a short list of prose fields.
  Do: list the fields you skip, not the fields you read; a new field is then
  checked without anyone remembering it.
- **In a value that lost.** A conflict record keeps every value of a field for
  audit, so a passed-over `https://user:pw@host/` brought its password into the
  SBOM though the chosen value had none (#861). There the credential is masked,
  an exception to "never rewrite": a value that lost is evidence, not an address
  to use.
  Do: when you add a record of rejected input, ask what the rejection kept out.
- **In the first of two equal keys.** A JSON reader keeps the last value of a
  key given twice; the SBOM holds the text with both. The strict mode read the
  last and let the first through (#833).
  Do: check the text you write, not the object you parsed from it.
- **In an old format.** Statements of 0.25.2 were skipped in silence when a
  merge read them, in the strict mode too (#869). *Read*: 0.26.0 reads them as
  any other tool's text, so a password in a URL is found and a token alone is
  not, except by `embed-wheel --sbom`.
  Do: when a schema changes, decide what the check still finds in the earlier
  form, and say so.
- **In a file name.** The default output name is made from name and version, so
  a name with a credential wrote it into the directory listing and the CI log
  (#969).
  Do: count file names among the outputs.

## 4. Masking has its own faults

- **Compare first, mask second.** Two values that differ only in the password
  are different, and masking them first makes the conflict vanish (#861).
  Do: mask at the writer, after every comparison.
- **A mask is not a secret.** An SBOM with `?token=***`, read again, was warned
  of, and refused in the strict mode, by the tool that wrote the mask (#907).
  Text that only looks like a mask is still found.
  Do: test the round trip: the output of a run must pass the same run's check.
- **A mask that is too wide loses text.** A merge read a description that starts
  with a URL as one URL, so every word after the token went with it (#907).
  Do: read a field as a URL only when its type says so; in prose a URL ends at
  white space.
- **Mask before you cut.** A value shortened for a message can lose the `@host`
  that shows the rest is a password (#969).
  Do: mask the whole value, then shorten it.

## 5. The check must not become the attack

An SBOM check reads text that a stranger may have written, and a merged fragment
has no size cap (#741).

- **Linear by reading is not linear by clock.** *Record* (#741): 1 MiB of URL
  with many secret parameters took 6.8 s, then 2.1 s; 4 MiB took over 40 s, then
  9.3 s. Two causes: each hit compared two views as long as the text, and the
  whole text was masked once per distinct value. *Run*: the same kind of input
  at 194 and 842 thousand characters (4.3 times) takes 0.51 and 2.12 s of
  processor time (4.2 times).
  Do: test with many hits, not only with long text.
- **The first fix for time broke memory.** *Record*: one pass with a search tree
  held in dictionaries took about 210 bytes for each character of what it
  searched for, 903 MB at 4 MiB. The released form searches only for what a
  decode or a dropped character made, in flat arrays, and a test bounds the
  peak.
  Do: measure peak memory whenever you trade time for a table.
- **A growth test needs the right starting size.** The old test was green
  because its sizes were below the point where the quadratic part shows; it now
  starts at 64 KiB. The later one (#1001) asks for at most six times the
  processor time at four times the size, in one of three tries, with the garbage
  collector paused; a quadratic run takes 11 to 17 times in each (*read*, in the
  test).
  Do: prove a growth test on the slow code before you trust it.
- **Equal findings are the proof of a speed fix.** *Record*: the old and the new
  detector gave the same findings on 52,025 texts under 8 sets of flags.
  Do: keep the slow version long enough to compare with.
- **The slow part was not where the brief said.** *Record* (#874): a slowdown on
  3,000 small files was put down to parsing claims. Remembering parsed claims
  saved about 3%; the credential check read 159,000 values of which 12,000 were
  distinct, and remembering the last 256 gave most of the gain (14.5 s to 12.2 s
  in the PR's record).
  Do: profile before you accept a cause, your own included.
- **A cache of checked strings is a store of secrets.** *Record*: the memory is
  emptied when the check ends. The first form missed one path, where the check
  reads the strings a second time; a reviewer found it with a probe of the
  process after the run.
  Do: give a cache in a security check an end, on success and on refusal.

## 6. What found the faults

| Found by | Faults |
| :-- | :-- |
| Review by someone who did not write it | the forms added in #962, the memory after a run, the mask read as a credential |
| A corpus run through old and new code | that no finding was lost in a speed fix |
| A timing at growing size | the quadratic scans, after the unit tests passed |


## Not checked

- The gaps are public, in `docs/url-credentials-not-detected.md`. How often each
  occurs in real metadata was not measured, nor was the rate of false positives
  on a sample of PyPI.
- Times are of one shared Linux machine; the ratios count, not the seconds.
- No comparison with a secret scanner on the same SBOMs was made.
