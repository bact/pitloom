---
Created: 2026-12-08
Last-Modified: 2026-12-08
SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
SPDX-FileType: DOCUMENTATION
SPDX-License-Identifier: CC0-1.0
---

# Conflict: mappings to other vocabularies

See also: [conflict.md](conflict.md) (the page this section was moved
from, so that it stays under the size limit), [alignment.md](alignment.md).

## Mappings (loose)

| Term | Wikidata | SSSOM | BSI v2.1.0 | CycloneDX |
| --- | --- | --- | --- | --- |
| `selected` | `wikibase:PreferredRank` | - | - | `evidence.identity[].concludedValue` |
| `coexisting` | `wikibase:NormalRank` | - | - | - |
| `passed-over` | `wikibase:NormalRank` (not deprecated: the value is not called wrong) | `predicate_modifier: Not` (nearest) | - | - |
| rule | P7452 reason for preferred rank | `curation_rule` | "the referenced BOM prevails" is a `source-order` | - |

OpenVEX's closed `justification` codes are the pattern the rule list
follows: a small closed set, plus free text in `Note`.

SIO 1.62 is the one vocabulary read that grades disagreement. Its
relations are sub-properties of `has evidence` and run from a proposition
to anything that bears on it, so each row is a related match.

| Term | SIO |
| --- | --- |
| agreement | `is supported by` (`SIO_000206`) |
| `compatible` | `is disputed by` (`SIO_000207`) |
| `incompatible` | `is refuted by` (`SIO_000774`) |
| the candidates of one field | `is alternate of` (`SIO_001098`) |
| a concluded licence | `conclusion` (`SIO_000262`) |
| its rationale in `note` | `justification` (`SIO_000683`) |

SIO's `disagreement` (`SIO_000967`) is a subclass of `agreement quality`,
"the degree of consensus for some set of assertions". It is about
consensus in a group, not about two propositions, and is a loose match
for a conflict.

PROV-O, SOSA and SSN have no term for two values that disagree. PROV-O's
`prov:alternateOf` relates the candidates without grading them: two
alternate entities "present aspects of the same thing", and the aspects
"may be the same or different" ([alignment.md](alignment.md)).

ODRL 2.2 names strategies, as the rule list does, for one case: a
permission that meets a prohibition, in one policy or after a merge of
policies. Its three core values may be extended by a profile.

| Term | ODRL | Its text |
| --- | --- | --- |
| rule | `odrl:conflict` | "the conflict-resolution strategy for a Policy" |
| - | `odrl:perm` | "Permissions take preference over prohibitions" |
| - | `odrl:prohibit` | "Prohibitions take preference over permissions" |
| `no-rule` | `odrl:invalid` | "The policy is void"; the default when no strategy is set |

Two differences. ODRL's strategy is set by the author of the policy, where
Pitloom's rule is Pitloom's own and is recorded. And ODRL's conflict is
between rules about what may be done with an asset, not between claims
about which licence applies. `perm` and `prohibit` are a pattern for the
rule names of picking a concluded licence, should a rule come (none
for now, ruled 2026-11-23;
[asserter-licence-points.md](asserter-licence-points.md)), and no more.

A permission against a prohibition, on one asset and for the same action
or one that includes the other, would be a sufficient test for
`incompatible` in some pairs, were each licence written as a policy. It
is not one for `-only` against `-or-later`: a later version is not an
action.
