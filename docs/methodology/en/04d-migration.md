## Moving to another country {#migration}

Some drawn people leave the country they were born in, and some of them come back. Marbles
follows the UN's estimates of how many people born in each country live abroad, and where.

### Where the figures come from {#migration-sources}

The UN's International Migrant Stock counts the people born in each country who live in each
other country, by sex, every five years from 1990 to 2020 and in 2024. A separate table gives
the ages of everyone born abroad in each destination. From these and the UN's population of
each country by age, Marbles works out, for every country of birth, sex, 5-year age group and
year, the **share of the people born there who live abroad**, and the countries they live in.

The UN publishes migrants' ages by destination, not by country of birth, so the people born in
one country who live in another are given the ages of all that destination's immigrants. Ages
for 2024 follow those of 2020, the latest year with ages. For years before 1990, the 1990
shares are used. A few places have no migrant figures (Kosovo, Jersey, Guernsey, Saint Martin
and Saint Barthélemy); people born there stay.

### How a move is drawn {#migration-moves}

Each year of a drawn person's life, Marbles compares the share of their birth cohort living
abroad at their age now with the share a year later. If the share rises, some of those still at
home leave, just enough to raise it: someone at home leaves with that chance, and goes to a
destination drawn from where people born in their country lived abroad that year. If the share
falls, some of those abroad return home, just enough to lower it. Across many draws, the share
of each birth cohort living abroad at each age matches the UN's figures.

After a move, the drawn person's chance of dying follows the life tables of the country where
they live, still adjusted for the household they were born into (see [Who survives](#survival)).
Their expected lifespan uses the projections for where they live today.

This counts where people live, not every journey: someone who leaves and returns between two
birthdays, or moves from one foreign country to another, is not simulated. Moves from rural
areas to towns and cities within a country are not simulated yet.

### Margins of error for migration {#assumed-migration-v1}

The UN publishes no margins of error for its migrant stock. Marbles shifts each birth country's
shares abroad up or down together on the logit scale, with assumed margins: a standard
deviation of 0.15 from 1990 to 2024, 0.20 after 2024, and widening to 0.5 by 1950, because the
earlier years reuse the 1990 shares. A shift of 0.15 moves a share of 10% to roughly 9% or 11%.
