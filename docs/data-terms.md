# Data terms: what Marbles may publish from each source

_The U5 checklist from the [technical plan](mvp-technical-plan.md). Each source's conditions,
how Marbles meets them, and what is still to do. Last reviewed 2026-12-06._

Marbles publishes data in two ways: the **shards** the website loads, and the same files as a
**data release** on GitHub, which the site deploy downloads. Anything in a shard is public.

## Summary

| Source                                     | Terms                                                                                                                                                                   | In shards and releases?                         | Status                  |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- | ----------------------- |
| UN WPP 2024                                | CC BY 3.0 IGO                                                                                                                                                           | Yes, with citation                              | Clear                   |
| World Bank PIP (line-up, percentiles)      | CC BY 4.0                                                                                                                                                               | Yes, with citation                              | Clear                   |
| World Inequality Database                  | CC BY 4.0                                                                                                                                                               | Yes, with citation                              | Clear                   |
| Maddison Project Database 2023             | CC BY 4.0                                                                                                                                                               | Yes, with citation                              | Clear                   |
| geoBoundaries ADM1                         | Per country; 1,468 of 3,282 units share-alike (ODbL/SA)                                                                                                                 | Not yet shipped                                 | Open question O4        |
| DHS Program STATcompiler (published rates) | DHS Program terms of use: free, with citation                                                                                                                           | Yes, with citation                              | Clear                   |
| Broadbent et al. 2026 (article)            | CC BY 4.0                                                                                                                                                               | One published estimate, cited                   | Clear                   |
| UNICEF MICS (registered microdata)         | Per-survey access conditions, below                                                                                                                                     | Yes: disclosed shares only, cited per survey    | Clear, with obligations |
| DHS Program (registered microdata)         | No redistribution of micro-level data in any tool                                                                                                                       | Disclosed shares only                           | Files not yet received  |
| World Bank GDIM 2023                       | CC BY 4.0                                                                                                                                                               | One correlation per country and decade, cited   | Clear                   |
| Wittgenstein Centre Data Explorer v3       | No license on the explorer; same data in the IIASA SSP database under an adapted CC BY 4.0 (derived tables in visualization tools allowed; no substantial reproduction) | Cohort shares derived from one age group, cited | Derived use; see below  |
| IHME GBD                                   | Non-commercial, CC BY-NC style                                                                                                                                          | Not yet used                                    | To review (M8)          |
| National statistics offices' census files  | Per office                                                                                                                                                              | Not yet used                                    | Case by case            |

## UNICEF MICS

**Where the terms are.** Each survey's download includes a readme with its "Access Conditions".
UNICEF's website blocks automated reading, so these were checked in the readmes of all 11
surveys downloaded on 2026-12-06 (Algeria, Cuba, Iraq, Kyrgyzstan, Lao PDR, Mongolia,
Montenegro, Thailand, Tunisia, Turkmenistan, Viet Nam). The World Bank's catalog copies of MICS
entries add a citation format and, for some surveys, a confidentiality declaration.

**The conditions.** Two versions of the readme text exist, with the same substance:

1. Free use "for legitimate research", after UNICEF receives a description of the project's
   objectives. Newer readmes add: no use for purposes other than those described, and an email
   to mics@unicef.org if the objectives change.
2. "No redistribution or sharing of data in any form" (newer readmes). Older readmes (Algeria,
   Iraq, Mongolia, Tunisia, Turkmenistan) say datasets are distributed only after the
   description is received.
3. Citation of the data in all reports and publications.
4. Copies of all reports and publications sent to the survey's national office and UNICEF
   country office, and in newer readmes UNICEF's Global MICS Programme (mics@unicef.org).
   The contacts are in each survey's readme.
5. From the catalog entries: no attempt to identify, trace or contact anyone in the data, and
   no responsibility of the data producers for any use or interpretation.

**How Marbles meets them.**

| Condition                 | How                                                                                                                                                                                                                                                                                                                                                    |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Described objectives      | The registration described the app, the tables (region of birth, parents' and own education, children, migration) and that "only aggregated, anonymized proportions, each based on at least 25 unweighted respondents, are published with the app and its methodology". Household wealth and child survival are not named: **send an update** (below). |
| No redistribution         | Respondent records never leave the machine (gitignored, guard hook). Shards and releases carry only shares that passed the disclosure stage (≥ 25 respondents each, `disclose.py`), plus effective sample sizes. No counts, ids or rows.                                                                                                               |
| Citation                  | Every survey has its own manifest source (`mics-<SurveyId>`): producer and UNICEF, title, reference id, download URL and date. Every story number built on it lists it, and the methodology page lists all sources.                                                                                                                                    |
| Copies of publications    | At launch (M11), and when a data release first includes a survey, send the site and release links to each survey's contacts.                                                                                                                                                                                                                           |
| No re-identification      | Tables keep few dimensions and the 25-respondent minimum; nothing is linked to other microdata.                                                                                                                                                                                                                                                        |
| Licence of derived tables | The readmes grant no licence to pass on. Release notes say MICS-derived tables are published as results under the MICS access conditions, not under an open licence, and that reusing the underlying data needs one's own MICS registration.                                                                                                           |

**Mortality model (M6).** Besides the birth-hand shares, Marbles fits a child mortality model to
the MICS birth histories (wealth, rural, mother's schooling) and ships its 10 coefficients and
their covariance. These are model estimates over about 124,000 births, not tables of
respondents, and fall under the same conditions. Child survival is one of the objectives the
update to UNICEF will add.

**Verdict.** The MICS conditions allow the shards and the data release to include
MICS-derived shares, as the registration described, provided the obligations above are kept.
Before the first release that includes them: send UNICEF the updated objectives. The data were
approved and downloaded the day of registration, so the update waits until the work has moved
on, with the child-survival tables (M6), and goes out as one considered note rather than a
same-day amendment. Until it is sent, no data release or deploy carries MICS-derived tables;
they stay in local builds. At launch: send the links to each survey's contacts.

## DHS Program

From the approval message: "re-distribution of any DHS micro-level data, either directly or
within any tool/dashboard, is not permitted." Disclosed shares are not micro-level data. The
full terms come with the files; review them when access arrives, before any DHS-derived table
ships.

## Wittgenstein Centre (WCDE v3)

The Data Explorer gives a citation (K.C. et al. 2024) but states no license, and the Zenodo
record of the same projections has none either. The same population and education projections
are distributed in the IIASA SSP database under a license adapted from CC BY 4.0. It allows
producing and sharing adapted material "for scientific research, science communication or
policy consultancy", including online visualization tools and derived tables, but not
reproducing a substantial portion of the data.

Marbles ships derived numbers only: for each country, sex and birth year, the shares of six
schooling levels at ages 30 to 34, interpolated between the 5-yearly tables (one age group of
one indicator, on one scenario). Every number built on it cites the source. If IIASA publishes
a different license for the Data Explorer, revisit this before the next data release.

## IHME GBD

To review before causes of death are added (M8). Expected: non-commercial use with attribution
(compatible with Marbles, which has no ads or paid tier), and a matching licence on
GBD-derived tables.
