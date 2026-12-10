# Data terms: what Marbles may publish from each source

_The U5 checklist from the [technical plan](mvp-technical-plan.md). Each source's conditions,
how Marbles meets them, and what is still to do. Last reviewed 2026-12-07._

Marbles publishes data in two ways: the **shards** the website loads, and the same files as a
**data release** on GitHub, which the site deploy downloads. Anything in a shard is public.

## Summary

| Source                                     | Terms                                                   | In shards and releases?                       | Status                   |
| ------------------------------------------ | ------------------------------------------------------- | --------------------------------------------- | ------------------------ |
| UN WPP 2024                                | CC BY 3.0 IGO                                           | Yes, with citation                            | Clear                    |
| World Bank PIP (line-up, percentiles)      | CC BY 4.0                                               | Yes, with citation                            | Clear                    |
| World Inequality Database                  | CC BY 4.0                                               | Yes, with citation                            | Clear                    |
| Maddison Project Database 2023             | CC BY 4.0                                               | Yes, with citation                            | Clear                    |
| Natural Earth admin-0 (1:50m)              | Public domain                                           | Yes: simplified outlines for the globe card   | Clear                    |
| geoBoundaries ADM1                         | Per country; 1,468 of 3,282 units share-alike (ODbL/SA) | No: replaced by Natural Earth admin-1 (O4)    | Not used                 |
| Natural Earth admin-1 (1:10m)              | Public domain                                           | Yes: admin-1 ids for survey places            | Clear                    |
| UN WUP 2025 (urban shares, national def.)  | CC BY 3.0 IGO                                           | Yes, with citation                            | Clear                    |
| World Bank Global Bilateral Migration      | CC BY 4.0                                               | Yes: shares abroad 1960-1980, with citation   | Clear                    |
| DHS Program STATcompiler (published rates) | DHS Program terms of use: free, with citation           | Yes, with citation                            | Clear                    |
| Broadbent et al. 2026 (article)            | CC BY 4.0                                               | One published estimate, cited                 | Clear                    |
| UNICEF MICS (registered microdata)         | Per-survey access conditions, below                     | Yes: disclosed shares only, cited per survey  | Clear, with obligations  |
| DHS Program (registered microdata)         | No redistribution of micro-level data in any tool       | Disclosed shares only                         | Files not yet received   |
| World Bank GDIM income database (2025)     | CC BY 4.0                                               | One correlation per country, cited            | Clear                    |
| World Bank GDIM 2023                       | CC BY 4.0                                               | One correlation per country and decade, cited | Clear                    |
| Wittgenstein Centre WIC2023 (Zenodo)       | CC BY 4.0                                               | Yes, with citation                            | Clear                    |
| IHME GBD                                   | Non-commercial user agreement; limits redistribution    | Not yet used                                  | Full text to read        |
| WHO Global Health Estimates (who.int)      | WHO dataset terms: no altering without written consent  | Not used                                      | Needs WHO's permission   |
| Human Mortality Database, causes of death  | CC BY 4.0 for the HMD's own series                      | Not yet used                                  | Clear; free registration |
| National statistics offices' census files  | Per office                                              | Not yet used                                  | Case by case             |
| Photograph of Warren Buffett (Commons)     | Public domain (U.S. government work)                    | Yes: basis of the splash portrait             | Clear                    |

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

## Wittgenstein Centre (WIC2023)

Resolved 2026-12-06. The Data Explorer itself states no license, so Marbles does not read from
it. It reads the two records the Centre's authors publish on Zenodo under **CC BY 4.0**:

- the back-projection 1950-2020, version 2 (doi:10.5281/zenodo.24003895), whose README states
  the license;
- the projections 2020-2100, version V15 (doi:10.5281/zenodo.20447835), the vintage the Data
  Explorer serves.

Every number built on them cites the record it uses, with the citation each record asks for.
(The IIASA SSP database's adapted CC BY 4.0, which forbids reproducing a substantial part of the
data, applies to its own 2025-rebased product, not to these records.)

The fertility ratios by schooling (M8) come from the projections record's
`ASFR_AE_SSPs_V15.csv`, under the same license and citation.

## DHS STATcompiler: children ever born

The children-ever-born distributions of women aged 45-49 (indicators FE_CEBA_W_*) are published
aggregates from the DHS Program API, under the same terms as the mortality rates: free, with
citation. Shards carry only 20 fitted coefficients (one line per parity), not the survey tables.

## DHS STATcompiler: wealth by residence, schooling by wealth

The shares of the urban and rural population in each wealth quintile (HC_WIXQ_P__) and of women
and men by schooling in each wealth quintile (ED_EDUC_W__, ED_EDUC_M_*) are published aggregates
from the DHS Program API, under the same terms as the mortality rates. Shards carry only three
fitted correlations per country, not the survey tables. The two schooling correlations also set
how closely the household as an adult follows the person's schooling; the calibration report
(not a shard) compares the simulation with the schooling tables by wealth quintile.

## DHS STATcompiler: births by wealth

The number of live births by wealth quintile (RH_DELP_C_NUM, the base of each survey's table
of places of delivery) is a published aggregate from the DHS Program API, under the same terms
as the mortality rates. Shards carry one fitted slope per
year and its margin, not the survey tables.

## DHS STATcompiler: child mortality by residence

Infant and child mortality in urban and rural areas (CM_ECMR_C_IMR and CM_ECMR_C_CMR by
residence, ten years before each survey) are published aggregates from the DHS Program API,
under the same terms as the mortality rates by wealth. With the rates by wealth and the wealth
mixes of towns and the countryside, they give each country's under-5 rural ratio and wealth gap
net of residence: shards carry those four fitted numbers and their margins, not the survey
tables. The calibration report also quotes the published rates for the surveys it compares
with.

## WHO Global Health Estimates

Read 2026-12-10. The current edition is GHE 2023 (published 2026): deaths by country, cause, age
and sex for 2000, 2010, 2015 and 2019–2023, one Excel file per year of about 10 MB, with no login.

- **Files on who.int** fall under WHO's terms for data compilations
  (https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions). They allow
  copying, distributing and including the data "in other products for public health purposes", but
  any change beyond matching a publication's style needs WHO's prior written authorization. The
  shares Marbles would publish are such a change, so the files are **not usable without
  permission**. WHO can also end the licence and ask for copies to be destroyed.
- **data.who.int** is different: CC BY 4.0 unless marked otherwise. The full tables by cause, age
  and sex were not found there.
- **The estimates are partly IHME's.** For many causes of death from age 5 in countries without
  good death registration, they use IHME's GBD 2023 results, so a request to WHO has to ask about those too.

## IHME GBD

Not settled. IHME's website refuses automated reading, so its agreement has not been read in full
here. A search on 2026-12-10 returned two statements that do not agree: the download pages say
non-commercial users may share, modify and build on the data, while the non-commercial user
agreement (May 2020) limits copying and redistribution without written consent. Read the current
agreement in a browser before downloading; do not assume CC BY-NC.

## Human Mortality Database: causes of death

Read 2026-12-10 (https://www.mortality.org/Data/UserAgreement). The series the HMD team constructs
are CC BY 4.0, with citation; the input data stay under each national provider's terms and are not
to be republished. Downloads need a free account. The cause-of-death series covers a limited set of
countries with good death registration, so it cannot serve most of the world's births.

## Photograph of Warren Buffett (Wikimedia Commons)

The splash's portrait, `apps/web/static/img/buffett-portrait.webp`, is a watercolor supplied
by the project's owner (2026-12-09), after "Warren Buffett at the 2015 SelectUSA Investment
Summit (cropped).jpg"
(https://commons.wikimedia.org/wiki/File:Warren_Buffett_at_the_2015_SelectUSA_Investment_Summit_(cropped).jpg),
a still from a video of the U.S. International Trade Administration: a work of the U.S.
government, in the public domain. Encoded at 288 × 383 pixels (WebP, 24 KB). The page carries
no credit for the portrait (the photo is in the public domain; the owner's ruling, 2026-12-09)
and says that Warren Buffett has no connection with Marbles: public domain covers the
photograph, not a use of his likeness that would suggest an endorsement.
