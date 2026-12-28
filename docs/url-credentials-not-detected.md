---
Created: 2026-12-23
Last-Modified: 2026-12-28
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Credentials in URLs, not detected

What the check of an SBOM and the masking of log lines do not find, or find
though it is no secret.

See also: [Credentials in URLs](url-credentials.md) (what is found, the modes,
how to accept a value).

Pitloom reads the shapes [listed there](url-credentials.md#what-is-found); these
are not detected, so keep such credentials out of URLs:

- A `/` in a password after a user name with a `.`, or `localhost`
  (`https://a.b:p/w@host/x`): it reads as a host, a wrong port and a path
  (`https://github.com:owner/repo@v1`). After any other user name it is found.
  A `|` or a backslash in a
  password is found: a provenance note holding
  `foo @ https://user:pa|ss@example.invalid/foo.whl` is read back as written
  and masked (`URL=foo @ https://***:***@example.invalid/foo.whl`).
- A password that starts with `?` or `#` right after `user:` and holds `=` or
  `&` (`https://u:?a=b@host/x`): it reads as a host, an empty port and a query.
  Conversely, `https://host:?mirror@cdn/x` is found, and a message masks
  `host`: nothing tells a host and an empty port from a user name and an empty
  password. Accept its fingerprint.
- A password that holds a space, in a text that is more than the URL, when it
  starts with digits and the space (`https://u:12 pw@host/x`) or with a word for
  a port (`https://u:PORT pw@host/x`): it reads as a host and its port, then
  text. Any other one is found (`https://u:pass word@host/x`).
- A password of digits, then a `,`, `;` or quote, and more
  (`https://u:12,pw@host/x`), in an author field or a licence expression: it
  reads as a host and its port, then another entry
  (`https://host:443,ann@example.org`). In a URL field it is found.
- A percent-encoded URL that is a whole licence or classifier
  (`https%3A%2F%2Fu%3Ap%40host%2Fx`).
- A `user:password@host:path` address in a comment, a name or a licence
  expression (`MIT OR u:p@host:o/r`).
- A licence that states a URL inside a sentence (`See https://u:p@host/x`): it
  is prose. A licence that is a URL, or an expression with one
  (`MIT OR https://u:p@host/x`), is found.
- The no-slash form of a scheme other than `http`, `https`, `ftp`, `ftps`,
  `sftp` and `ssh` (`svn:u:p@host`). Of those it is found (`https:u:p@host`).
- A tab or a line break inside a `user:password@host:path` address: the parts
  of a table look the same. Inside an access token it is masked in a message.
- A password whose `@host` was left out (`https://u:p/x`): a message about that
  URL shows `***` for it, but in an SBOM or other text it reads as a host and a
  wrong port.
- A `setup.cfg` extras line that starts with an scp-style address
  (`u:p@host:o/r = foo`): `configparser` reads it as an extra `u`.
- An scp-style address whose user is a bare token (`TOKEN@host:o/r`).
- A credential in a query value or fragment percent-encoded more than five
  times (a redirect chain may encode an ordinary URL that often, so it is not
  flagged); a message prints such a value as `***`.
- A query value that decodes to a time and a host-like word
  (`?v=10%3A30%40ab%3Ac`, which reads `10:30@ab:c`) is found as an scp-style
  password: accept its fingerprint.
- A secret-named pair at the start of a query value, plain or encoded
  (`?next=access_token=T`, `?next=access_token%3DT`): a value is no query, and
  search and filter values hold such pairs (`?filter=auth%3Dbasic`,
  `?u=key%3Dvalue`). After a `?`, `&` or `;` inside the value it is found
  (`?next=%2Fcb%3Ftoken%3DT`), and so is `key`, `auth` or `sig` there even when
  it holds no secret (`?return_to=%2Fsettings%3Fkey%3Dtheme`): accept its
  fingerprint.
- `state=` (OAuth's anti-forgery value) and CloudFront's `Policy=` and
  `Key-Pair-Id=` are no secret by decision: the `Signature=` beside them is
  found.
- A PURL or an scp-style address after a direct reference's `@`
  (`foo @ pkg:pypi/x?token=abc`, `foo @ alice:pw@host:o/r`); a URL there is
  found.
- An access token followed by `;` or `#` in a PURL qualifier, and a token with
  a variation selector (U+FE0F) inside it.
- An old Slack workspace or bot token without the digit groups (`xoxa-`,
  `xoxr-`): a word fits its shape.
- A GitLab (`glpat-`) or Google (`AIza`) key that lacks a digit, an upper-case
  or a lower-case letter: a word fits the shape otherwise. A
  legacy OpenAI key (`sk-` without `proj-`, `svcacct-` or `admin-`).
- In a URL field or a provenance note, a URL, PURL or scp-style address
  that starts after the first white space of the value
  (`! https://user:pw@host`), an access token that is the whole value
  (`ghp_...` as a home page), and a PURL qualifier with no `=`
  (`pkg:pypi/x?a=1&https://user:pw@host`). Log lines mask them.
- A token inside prose, a README or a description: see [What is not
  read](url-credentials.md#what-is-not-read). That includes a dataset or model `name` that is a
  URL (a name is prose), and the free strings not typed as a URL
  (`hashValue`, `software_attributionText`, `standardName`,
  `software_packageVersion`), and a `DictionaryEntry` value, except in a file
  given to `embed-wheel --sbom`, where every string is read.
- A JSON statement's or a model's metadata *key* that is a credentialed URL
  (its values are read), but for a dataset's name in a claim key and, in a
  file given to `embed-wheel --sbom`, any key of a statement Pitloom writes
  that is no scp-style address; and a JSON statement nested too deeply for
  `json.loads` (a merged fragment can hold one).
- An `ssh` user name that looks like a value (`ssh://abcdeftokenvalue@host`) is
  only warned of, as a weak value.
- A file name in a URL field that is scp-shaped (`meet-10:30@ab:c.txt`) is
  found: accept its fingerprint.
- In a log line, after `Bearer` or `Basic` with no `Authorization` header name
  before it (or after another scheme in one), a credential under 8 characters,
  of letters only with no single lower-case letter among capitals
  (`abcdefghij`, `Abcdefghijklmnop`), of one case or of words (`passw0rd`,
  `mySecretPassword`, `qwertyUIOP`), or with fewer digits at its end than
  letters; a `Basic` value that is not base64; a `Digest` or `AWS4-HMAC-SHA256`
  header spread over lines; a header name not in the list above
  (`X-Custom-Token:`), a second word of a listed header's value, or its value
  on the next line (masked where the text is put on one line, as an
  exception's is); a credential after a terminal colour sequence of more than
  16 parameter characters, or after another kind of terminal sequence; a
  credential after a control character that is no white space or line break
  (`Authorization: Bearer\x00...`). A known token shape is masked anywhere.
- In a log line or a statement read as text, a tab or line break inside an
  scp-style address (`u:`, a tab, `p@h:o/r`) or a token (`g`, a tab, `hp_...`).
- Logs that are not Pitloom's own: a third-party library's warning or log line
  and a Hatchling traceback are not masked (`urllib3` and `requests` log lines
  are, once Pitloom has set up its logging), and a line break in a password can
  split a traceback line so its parts are not recognised.
- The GitHub Action prints `::add-mask::` for the credential-shaped parts of a
  URL in its `project-path`, `model`, `args` and `accept-url-credentials`
  inputs (user information, password, query and fragment; a piece under 6
  characters is not masked) before anything else, but GitHub prints a step's
  inputs before the step runs: only a `${{ secrets.NAME }}` value is hidden
  from the start. The decoded form of a percent-encoded password is not masked.
- A Git URL's query and fragment are dropped before the clone URL is built, so
  a `?token=` never reaches `git`'s command line or the clone's
  `.git/config`, nor does user information (`https://user:token@host`).
  Neither is in the repository URL the SBOM writes, where a token's shape is
  masked.

A credential no rule here matches is written as in the source.
