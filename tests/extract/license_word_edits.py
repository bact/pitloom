# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Edits of licence texts, each ``(licence, words, other words)``, in words as
LicenseID normalises them: changes of a term and changes of none, written by a
reader who had not seen the rule they test.

See also: test_license_changed_words_texts.py (what reads them).
"""

from __future__ import annotations

from typing import Final

Edit = tuple[str, str, str]

#: A term is changed.
CHANGED: Final[tuple[Edit, ...]] = (
    # no range of numbers
    ("MPL-1.1", "sections 3 1 3 2 3 3 3 4 and 3 5", "section 3.1, 3.5"),
    ("MPL-1.1", "sections 3 1 3 2 3 3 3 4 and 3 5", "section 3.5"),
    ("MPL-1.1", "choice of the mpl or", "choice of the gpl or"),
    ("MIT", "without restriction", "with restriction"),
    ("MIT", "sublicense and or sell", "sublicense"),
    ("MIT", "to any person obtaining", "to any natural person obtaining"),
    ("MIT", "to any person obtaining", "to an academic person obtaining"),
    (
        "MIT",
        "free of charge to any person",
        "free of charge for one year to any person",
    ),
    ("MIT", "shall be included in all", "should be included in all"),
    (
        "MIT",
        "shall be included in all copies or substantial portions",
        "shall be included in all copies",
    ),
    ("MIT", "is hereby granted", "was hereby granted"),
    ("MIT", "permission is hereby granted", "permission is hereby revoked"),
    ("MIT", "in no event shall", "in any event shall"),
    ("MIT", "without warranty of any kind", "with warranty of any kind"),
    ("MIT", "without warranty of any kind", "within warranty of any kind"),
    ("MIT", "deal in the software without", "deal in the software in europe without"),
    ("MIT", "to permit persons", "to prevent persons"),
    (
        "MIT",
        "and to permit persons to whom the software is furnished to do so subject",
        "subject",
    ),
    ("MIT", "year copyright holders", "2024 acme students only"),
    (
        "BSD-3-Clause",
        "with or without modification are permitted",
        "without modification are permitted",
    ),
    ("BSD-3-Clause", "are permitted provided", "are prohibited provided"),
    ("BSD-3-Clause", "may be used to endorse", "must be used to endorse"),
    ("BSD-3-Clause", "without prior written permission", "without prior permission"),
    (
        "BSD-3-Clause",
        "neither the name of the copyright holder",
        "the name of the copyright holder",
    ),
    (
        "BSD-3-Clause",
        "redistribution and use in source and binary forms",
        "redistribution and use in source forms",
    ),
    (
        "BSD-3-Clause",
        "redistribution and use in source and binary forms",
        "use in source and binary forms",
    ),
    (
        "BSD-2-Clause",
        "in the documentation and or other materials",
        "in the advertising and or other materials",
    ),
    (
        "BSD-2-Clause",
        "in the documentation and or other materials",
        "in the documentation and other materials",
    ),
    ("ISC", "with or without fee", "with fee"),
    ("ISC", "for any purpose", "for educational purpose"),
    ("ISC", "for any purpose", "for one purpose"),
    ("ISC", "use copy modify and distribute", "use copy and distribute"),
    (
        "Apache-2.0",
        "royalty free irrevocable copyright license",
        "royalty free revocable copyright license",
    ),
    (
        "Apache-2.0",
        "non exclusive no charge royalty free irrevocable copyright",
        "exclusive no charge royalty free irrevocable copyright",
    ),
    ("Apache-2.0", "worldwide", "nationwide"),
    ("Apache-2.0", "such litigation is filed", "such litigation is settled"),
    ("Apache-2.0", "perpetual", "temporary"),
    ("Apache-2.0", "fifty percent 50", "ten percent 10"),
    ("MPL-2.0", "30 days", "3 days"),
    ("MPL-2.0", "60 days", "90 days"),
    (
        "MPL-2.0",
        "world wide royalty free non exclusive",
        "world wide royalty bearing non exclusive",
    ),
    ("MPL-2.0", "more than fifty percent 50", "more than five percent 50"),
    ("GPL-2.0-only", "valid for at least three years", "valid for at least two years"),
    (
        "GPL-2.0-only",
        "at no charge to all third parties",
        "at a charge to all third parties",
    ),
    (
        "GPL-2.0-only",
        "you may not impose any further restrictions",
        "you may impose any further restrictions",
    ),
    ("GPL-3.0-only", "at least three years", "at least thirty years"),
    (
        "GPL-3.0-only",
        "each contributor grants you a non exclusive",
        "each contributor sells you a non exclusive",
    ),
    ("MIT", "shall be included in all copies", "shall be excluded in all copies"),
    (
        "MIT",
        "including without limitation the rights",
        "excluding without limitation the rights",
    ),
    (
        "MIT",
        "implied including but not limited to the warranties",
        "implied excluding but not limited to the warranties",
    ),
    ("MIT", "copy modify merge", "copy notify merge"),
    (
        "MIT",
        "to whom the software is furnished to do so",
        "from whom the software is furnished to do so",
    ),
    ("MIT", "the software to deal", "the software for one user to deal"),
    ("MIT", "copies or substantial portions of the software", "copies of the software"),
    (
        "MIT",
        "in no event shall the authors or copyright holders be liable for any "
        "claim damages or other liability whether in an action of contract tort "
        "or otherwise arising from out of or in connection with the software or "
        "the use or other dealings in the software",
        "",
    ),
    (
        "MIT",
        "the authors or copyright holders",
        "the authors except as agreed in writing",
    ),
    (
        "MIT",
        "substantial portions of the software",
        "substantial portions of the software students and hobbyists alone enjoy "
        "these rights",
    ),
    (
        "BSD-3-Clause",
        "provided that the following conditions are met",
        "provided that the following conditions are met in europe",
    ),
    ("BSD-3-Clause", "are disclaimed", "are proclaimed"),
    ("BSD-3-Clause", "with or without modification", "with modification"),
    (
        "BSD-3-Clause",
        "of the copyright holder nor",
        "of acme commercial users must pay nor",
    ),
    (
        "BSD-3-Clause",
        "provided by the copyright holders and contributors",
        "provided for evaluation only by acme",
    ),
    (
        "BSD-3-Clause",
        "in no event shall the copyright holder or contributors",
        "in no event shall commercial users sue or acme",
    ),
    ("ISC", "with or without fee", "without fee"),
    ("ISC", "for any purpose with or without fee", "for any purpose without fee"),
    (
        "Apache-2.0",
        "licensor for inclusion in the work",
        "licensee for inclusion in the work",
    ),
    (
        "Apache-2.0",
        "each contributor hereby grants to you a perpetual",
        "each contributor hereby grants to you a perpetual irrevocable royalty bearing",
    ),
    ("Apache-2.0", "fifty percent 50", "sixty percent 50"),
    ("Apache-2.0", "licensor provides the work", "licensee provides the work"),
    ("Apache-2.0", "you must retain", "you may retain"),
    ("Apache-2.0", "any direct indirect", "any indirect indirect"),
    (
        "GPL-3.0-only",
        "permission to run the unmodified program",
        "permission to run the modified program",
    ),
    ("GPL-3.0-only", "your unlimited permission", "your limited permission"),
    ("GPL-3.0-only", "are irrevocable provided", "are revocable provided"),
    (
        "GPL-3.0-only",
        "you may make run and propagate covered works that you do not convey "
        "without conditions",
        "you may make run and propagate covered works that you do not convey "
        "within conditions",
    ),
    ("GPL-3.0-only", "requirement in section 4", "requirement in section 6"),
    (
        "GPL-2.0-only",
        "terms of sections 1 and 2 above",
        "terms of sections 1 and 3 above",
    ),
    ("MPL-2.0", "royalty free non exclusive license", "royalty free exclusive license"),
    ("MPL-2.0", "unenforceable", "enforceable"),
    ("MPL-2.0", "any other", "another"),
)

#: A term is changed where a name may stand, in no word of limit: not found.
CHANGED_UNSEEN: Final[tuple[Edit, ...]] = (
    ("MIT", "year copyright holders", "2024 acme evaluation use 30 days"),
    (
        "BSD-3-Clause",
        "neither the name of the copyright holder nor",
        "neither the name of acme germans excluded nor",
    ),
    ("MIT", "the authors or copyright holders", "the resellers"),
    (
        "BSD-3-Clause",
        "of the copyright holder nor",
        "of acme which demands a royalty for each server nor",
    ),
)

#: No term is changed.
SAME: Final[tuple[Edit, ...]] = (
    ("MPL-1.1", "sections 3 1 3 2 3 3 3 4 and 3 5", "section 3.1-3.5"),
    ("MPL-1.1", "sections 3 1 3 2 3 3 3 4 and 3 5", "sections 3.1 \u2013 3.5"),
    ("MPL-1.1", "choice of the mpl or", "choice of the npl or"),
    (
        "MIT",
        "the authors or copyright holders",
        "acme corporation and its contributors",
    ),
    ("MIT", "the authors or copyright holders", "jane doe"),
    ("BSD-3-Clause", "the copyright holder nor", "acme research laboratories ltd nor"),
    (
        "BSD-3-Clause",
        "the copyright holder nor",
        "the university of upper frobnia the regents nor",
    ),
    ("BSD-3-Clause", "the copyright holder nor", "frobnicator nor"),
    (
        "BSD-3-Clause",
        "the copyright holders and contributors",
        "jane doe and contributors",
    ),
    ("BSD-3-Clause", "copyright holder or contributors", "regents or contributors"),
    ("BSD-3-Clause", "names of its contributors", "names of any contributors"),
    ("BSD-3-Clause", "names of its contributors", "names of other contributors"),
    ("ISC", "the author disclaims", "isc disclaims"),
    (
        "GPL-2.0-only",
        "51 franklin street fifth floor boston ma 02110 1301",
        "59 temple place suite 330 boston ma 02111 1307",
    ),
    (
        "MIT",
        "copyright c year copyright holders",
        "copyright 2012 a copyright c 2013 b inc and its affiliates copyright "
        "2014 c contributors see authors",
    ),
    (
        "MIT",
        "this permission notice shall",
        "this permission notice including the next paragraph shall",
    ),
    ("BSD-3-Clause", "of the copyright holder nor", "of gary court nor"),
    (
        "BSD-3-Clause",
        "neither the name of the copyright holder nor the names of its "
        "contributors may",
        "the names of its contributors may not",
    ),
    ("BSD-3-Clause", "copyright holder or contributors", "jane doe"),
    (
        "BSD-3-Clause",
        "provided by the copyright holders and contributors",
        "provided by jane doe as is and",
    ),
    ("BSD-2-Clause", "provided by the copyright holders", "provided by the regents"),
    ("ISC", "shall the author be", "shall acme ltd be"),
)

#: No term is changed, and the licence is dropped all the same: a typo, a name
#: where the template has none.
SAME_DROPPED: Final[tuple[Edit, ...]] = (
    ("MIT", "software", "program"),
    ("MIT", "software without restriction", "sofware without restriciton"),
    ("MIT", "in no event shall", "page 1 of 1 in no event shall"),
    ("MIT", "the authors or copyright holders", "acme inc nor its subsidiaries"),
    ("MIT", "out of or in connection", "out of or in conection"),
    ("MIT", "the warranties of", "the waranty of"),
    ("BSD-3-Clause", "software without", "software frob without"),
    ("ISC", "the author disclaims", "jane doe and acme disclaim"),
)
