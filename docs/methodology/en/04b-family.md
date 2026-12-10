## The family you are born into {#birth-hand}

Besides the household's place on the income scale, Marbles draws whether the drawn person's
family lived in a town or city or in a rural area, and how far the mother and the father went in
school. Where a household survey covers the birth, it also draws the region of the country.
Together these are the drawn person's **birth hand**. They come from household surveys where a
survey covers the country and birth year, and from published tables everywhere else (see
[Where no survey covers the birth](#family-tables)).

**In this build every birth hand comes from the published tables.** The method for household
surveys, described first, is ready for eight countries but not in use yet.

### Where the figures come from {#birth-hand-sources}

For the eight countries they come from UNICEF's Multiple Indicator Cluster Surveys (MICS), run
with each country's statistics office. A survey asks women aged 15 to 49 about every child they
have given birth to, and lists everyone living in each household with their schooling.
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
are used for births from 15 years before the survey up to today. Earlier births, and countries
without a survey, use published tables. These are the surveys prepared so far:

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

### Where no survey covers the birth {#family-tables}

Everywhere else, the household's place in its country is drawn first, at random, and the family
follows it through three published sources:

- **Town or country:** the UN's _World Urbanization Prospects 2025_ gives, for every country
  and year since 1950, the share of people living in urban areas as the country itself defines
  them. Marbles uses the birth year's share for births too (an assumption: in many countries
  rural families have more children, so slightly more births than people are rural).
- **The parents' schooling:** the mothers of a year's births were born in different years. The
  UN's _World Population Prospects 2024_ gives the share of each year's births to mothers in each
  5-year age group, and the Wittgenstein Centre gives the schooling of the women born in each
  year (for women born before 1918, as it was in 1950). Within each group of women, births are
  weighted by how many children women at each level have, as in [Children](#children). In India,
  for example, about 85 of every 100 babies born in 1960 had a mother who had never been to
  school, and about 52 of every 100 born in 2000. Fathers are taken to be 4 years older than
  mothers (an assumption), with the men's schooling weighted the same way.
- **How these follow the household:** families with more income are more often urban, and their
  parents more often went further in school. The DHS Program publishes, for each of its surveys,
  the share of the urban and of the rural population in each fifth of households by wealth, and
  the schooling of women and of men aged 15 to 49 in each fifth. From these Marbles fits one
  correlation for each: between the household's wealth and living in a town (typically about
  0.8), the mother's schooling (about 0.55) and the father's schooling (about 0.5). A country
  with several surveys takes their average; a country without one takes the average of its
  region. The surveys reach countries with household incomes up to about Brazil's, and rank
  households by what they own, which separates town from country more sharply than income does.
  Countries richer than any surveyed country take assumed, weaker correlations instead: 0.25 for
  living in a town and 0.4 for each parent's schooling. The correlation between the mother's and
  the father's schooling is assumed to be 0.6.

Schooling here means the highest level a parent **completed**, in the Wittgenstein Centre's
levels, so the story says, for example, that a mother had finished primary school. The parents'
schooling then shapes the drawn person's own (see [Schooling](#schooling)), and the
correlations fitted for women and for men also tie the drawn person's own schooling to their
household as an adult (see [Income as an adult](#adult-wealth-schooling)).

After the area and after the parents' schooling, the story says how common each was: the share
of the country's people living in towns and cities, or in rural areas, in the birth year, and
the share of that year's babies whose mother, and whose father, had gone as far in school as the
drawn person's or further (for a parent who never went to school, the share whose parent never
went either). Both come from the shares above, with ranges from the margins below. The first is
a share of people, not of births, as the UN publishes it. Where a household survey covers the
birth, the story gives neither figure.

The story tells only whether the family lived in a town or a rural area, not the region: no
published table ties regions to household wealth and schooling for every country.

### Margins of error for family tables {#family-v1}

- **Urban share:** the UN publishes no margins. Each country's share moves on the logit scale
  with an assumed standard deviation of 0.3 for 1950, narrowing to 0.1 by 1990, and 0.15 from
  2025, which are projections.
- **Parents' schooling:** the shares move together toward more or less schooling, with the same
  assumed margins as the schooling of the mothers' own birth cohort (see
  [Margins of error for schooling](#schooling-v1)), plus 0.4 where a country takes its region's
  shares.
- **Correlations:** a fitted correlation moves with the spread between the country's surveys,
  at least 0.05; a region's average with the spread between its countries; the assumed ones by
  0.15, and the correlation between the parents by 0.1.
