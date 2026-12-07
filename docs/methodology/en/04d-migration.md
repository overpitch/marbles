## Moving to another country {#migration}

Some drawn people leave the country they were born in, and some of them come back. Marbles
follows the UN's estimates of how many people born in each country live abroad, and where.

### Where the figures come from {#migration-sources}

The UN's International Migrant Stock counts the people born in each country who live in each
other country, by sex, every five years from 1990 to 2020 and in 2024. For 1960, 1970 and 1980
the World Bank's Global Bilateral Migration Database gives the same counts, built from each
decade's censuses. A separate UN table gives
the ages of everyone born abroad in each destination. From these and the UN's population of
each country by age, Marbles works out, for every country of birth, sex, 5-year age group and
year, the **share of the people born there who live abroad**, and the countries they live in.

The UN publishes migrants' ages by destination, not by country of birth, so the people born in
one country who live in another are given the ages of all that destination's immigrants. Ages
for 2024 follow those of 2020, the latest year with ages, and ages for 1960 to 1980 follow those
of 1990, the earliest. Between the counted years the shares change in a straight line, and
before 1960 the 1960 shares are used. A few places have no migrant figures (Kosovo, Jersey,
Guernsey, Saint Martin and Saint Barthélemy); people born there stay.

### Joining the two sources {#migration-1960}

The two sources count the same people in 1990 within 1%: 142 million living outside the
country they were born in by the World Bank's count, 141 million by the UN's. Country by
country they differ more, partly because some countries count foreign citizens rather than
people born abroad, and partly because the UN adds refugees, whom the World Bank's figures
leave out. For each destination, the World Bank's counts for 1960 to 1980 are multiplied by the
ratio of the UN's 1990 total to the World Bank's, kept between 0.8 and 1.25. The two agree within
that range for about two thirds of the people counted in 1990. The larger gaps are mostly
refugees, and the ratio is not used to carry them back to 1960. The World Bank counts Serbia
and Montenegro, the Netherlands Antilles, Sudan and the Channel Islands as one place each; their
counts are shared among today's countries in the proportions of the UN's 1990 figures.

Counted this way, 90 million people lived outside their country of birth in 1960, 101 million in
1970 and 114 million in 1980.

### How a move is drawn {#migration-moves}

Each year of a drawn person's life, Marbles compares the share of their birth cohort living
abroad at their age now with the share a year later. If the share rises, some of those still at
home leave, just enough to raise it: someone at home leaves with that chance, and goes to a
destination drawn from where people born in their country were moving around that time. If the
share falls, some of those abroad return home, just enough to lower it. Across many draws, the share
of each birth cohort living abroad at each age matches the counted figures.

Where people were moving to is worked out from how much the number living in each destination
grew between two counted years, beyond what deaths would have taken from it, plus a tenth per
decade of the number already there (people replacing those who return home or die). This
matters most for the early decades: in 1960 most people born in Pakistan who lived abroad were
in India, counted at Partition, while those leaving in the 1960s and 1970s went mostly to the
United Kingdom and the Gulf.

After a move, the drawn person's chance of dying follows the life tables of the country where
they live, still adjusted for the household they were born into (see [Who survives](#survival)).
Their expected lifespan uses the projections for where they live today.

This counts where people live, not every journey: someone who leaves and returns between two
birthdays, or moves from one foreign country to another, is not simulated. Moves from rural
areas to towns and cities within a country are not simulated yet.

### Margins of error for migration {#assumed-migration-v2}

Neither the UN nor the World Bank publishes margins of error for its migrant counts. Marbles
shifts each birth country's shares abroad up or down together on the logit scale, with assumed
margins: a standard deviation of 0.15 from 1990 to 2024, 0.20 after 2024, and widening to 0.4 by
1950, because the World Bank's figures for 1960 to 1980 rest on fewer censuses, some of them
estimated, and the years before 1960 reuse the 1960 shares. A shift of 0.15 moves a share of 10%
to roughly 9% or 11%.
