## The family you are born into {#birth-hand}

For some countries, Marbles also draws where in the country the drawn person is born, whether in
a town or city or in a rural area, the household's wealth within the country, and how far the
mother and the father went in school. Together these are the drawn person's **birth hand**.

### Where the figures come from {#birth-hand-sources}

They come from household surveys: in this build, UNICEF's Multiple Indicator Cluster Surveys
(MICS), run with each country's statistics office. A survey asks women aged 15 to 49 about every
child they have given birth to, and lists everyone living in each household with their schooling.
From these answers Marbles builds tables of shares, in this order:

1. **Place:** the share of births in each of the survey's regions, rural and urban.
2. **Household wealth:** within each region, rural or urban, the share of births in each tenth
   of the country's households, from poorest to richest. The survey ranks households by what
   they own and how they live (for example the materials of the home, water, electricity, a
   phone or a car).
3. **Mother's schooling:** within each region, rural or urban, and each fifth of households by
   wealth, the share of mothers who never went to school, or went as far as primary school,
   secondary school, or beyond.
4. **Father's schooling:** for each level of the mother's schooling, rural or urban, and fifth
   of households by wealth, the same shares for fathers. These come from children who live
   with both parents; children who don't are assumed to have fathers like them.

The household's place on the world's income scale is then drawn within its wealth tenth, so a
household in the poorest tenth of its country gets a rank between 0 and 0.1 (see
[The world's income scale](#wealth)).

Schooling means the highest level a parent **attended**, not completed, and each country's own
school levels are grouped into these four. "Urban" follows each country's own definition.

### Which births it covers {#birth-hand-years}

A survey's birth histories reliably cover the 15 years before it, and each mother's place,
household and schooling are taken as she reported them at the interview. So a survey's tables
are used for births from 15 years before the survey up to today. For earlier births, and for
countries without a survey yet, the birth hand is not drawn: the household's place within its
country is drawn at random, and the story says so.

| Country      | Survey    | Births covered | Places in the survey                  |
| ------------ | --------- | -------------- | ------------------------------------- |
| Algeria      | MICS 2019 | 2004–2026      | 7 regions                             |
| Iraq         | MICS 2018 | 2003–2026      | 18 governorates                       |
| Kyrgyzstan   | MICS 2023 | 2008–2026      | 7 regions and the cities Bishkek, Osh |
| Laos         | MICS 2023 | 2008–2026      | 18 provinces                          |
| Mongolia     | MICS 2018 | 2003–2026      | 4 regions and Ulaanbaatar             |
| Tunisia      | MICS 2018 | 2003–2026      | 7 regions                             |
| Turkmenistan | MICS 2019 | 2004–2026      | 5 provinces and Ashgabat              |
| Viet Nam     | MICS 2020 | 2005–2026      | 6 regions                             |

Where a survey's regions group several provinces (Algeria, Mongolia, Tunisia, Viet Nam), the
story names the region, not a province.

### Protecting the people surveyed {#birth-hand-privacy}

Marbles never ships or publishes anyone's survey answers. Only tables of shares leave the
pipeline, and every share rests on at least 25 people. Where a group is smaller (say, the rural
part of a mostly urban province), it takes the shares of the next larger group instead: the same
region without the rural/urban split, then the whole country.

### Margins of error for survey tables {#survey-sampling-v1}

Survey shares are estimates from a sample. Each table records how many independent people its
shares are worth: the number of people behind it, reduced for unequal survey weights, then
halved, because people in the same village or neighbourhood tend to answer alike. In each of
the 200 plausible versions of the data, every share moves by about as much as a fresh survey of
that size would move it. Shares from large groups barely change; shares from small groups
change more.
