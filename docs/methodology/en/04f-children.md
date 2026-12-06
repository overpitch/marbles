## Children {#children}

Marbles tells how many children a drawn person has had: for everyone who reached the age of 25,
and for younger people once they have had a child. Three things decide it: how many children
the women born in the same country and year had on average, how that number differs with
schooling, and how children are spread across women with the same average, from none to ten or
more.

### How many children a birth cohort has {#children-mean}

The UN's World Population Prospects 2024 gives, for every country and every year from 1950, the
number of births per woman in each 5-year age group of mothers (10 to 14, 15 to 19, up to 50 to
54), estimated to 2023 and projected from 2024. A woman born in 1960 was 25 in 1985, so Marbles
adds up the rate for women aged 25 to 29 in 1985, the rate for that age group in 1986 at age 26,
and so on, across her whole childbearing life. The total is the average number of children the
women born that year had, or, for women who have not yet reached 50, are expected to have on
the UN's medium projection. The same rates give when in life those children were born.

These averages count every birth, including children who later died.

### Schooling and the number of children {#children-schooling}

Women with more schooling have fewer children, on average, in nearly every country. The
Wittgenstein Centre projects fertility by the mother's level of schooling; its base period,
2020 to 2025, gives for each country how many children women at each level have relative to
women with lower secondary schooling. In Nigeria, for example, women with no schooling have about
a third more children than women with lower secondary schooling, and women with a college or
university course about a third fewer.

Marbles applies these ratios to every birth cohort, also those born long before 2020 (an
assumption), and scales them so that, across the cohort's schooling levels (see
[Schooling](#schooling)), the cohort's average stays as the UN gives it. A drawn person's own
average is the one for their own level of schooling. For 37 small places without a table, the
ratios are the average of their region's countries.

### From an average to a number of children {#children-number}

Two cohorts with the same average can differ: in one, nearly every woman has two or three
children; in another, more women have none and more have many. Demographic and Health Surveys
publish, for women aged 45 to 49 (who have nearly all finished having children), the share with
0, 1, 2, up to 9 and 10 or more children. Marbles uses 366 of these tables, from 86 countries,
with averages from 2.4 to 8.8 children.

For each number of children k, the surveys give the share of women with k children who went on
to have another (a _parity progression ratio_). Across the surveys, each of these ratios follows
the survey's average closely, and Marbles fits that relation for k from 0 to 9. For any average,
the fitted ratios give a full distribution; all are then shifted together so the distribution's
average matches exactly. Beyond 9 children, the ratio for 9 is kept. Fitted this way, the share
of women with no children is within about 2 percentage points of the surveys' shares.

The surveys cover cohorts with two or more children on average. For averages below that, as in
much of Europe and East Asia, the distribution is extended from the fitted relation.

The drawn person's number of children is drawn from this distribution. Each child's birth is
placed at an age drawn from the cohort's ages at childbearing, and only children born before
the drawn person's death, or before the current year, are counted.

### Men {#children-men}

The UN counts births by the age of the mother only. Men are given the distribution of the women
born in the same country and year at the same level of schooling, with each birth 4 years later
in life (both assumptions). The average shown next to a man's number of children is the women's.

### Margins of error for children {#fertility-v1}

- **Cohort average:** for the years the UN estimates, an assumed margin on the log scale: a
  standard deviation of 0.10 for cohorts aged 30 in 1950, narrowing to 0.04 by 1990. For the
  years it projects, the UN publishes 80% intervals; adding up the rates at the lower and upper
  ends gives an interval for the cohort, used as published. This treats a cohort's projected
  years as moving together, which makes the interval wider than the UN's own for a single year.
- **Schooling:** the log of each ratio is scaled by a factor with a standard deviation of 0.25
  (assumed), so the gaps between levels can be smaller or larger.
- **Distribution:** the share of women with no children is shifted on the logit scale by the
  spread of the surveys around the fitted relation (a standard deviation of about 0.6), with the
  other ratios adjusting so the average is unchanged.
