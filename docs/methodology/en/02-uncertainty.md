## Uncertainty {#uncertainty}

Population statistics are estimates. For many countries and years, especially before the
1990s, they rest on few censuses and surveys. Marbles treats that uncertainty in two ways.

**In the draws.** Marbles keeps 200 plausible versions of its data. Each version shifts every
country's figures up or down a little, by an amount drawn at random within the margin of error.
A shift applies to all years of one country together, because the errors in one country's
figures tend to run in the same direction. Each draw first picks one of the 200 versions, then
the drawn person. Over many draws, places and years that are less well known vary more.

**In the numbers you see.** Each number in a story is the estimate from the published data.
Tap it to see its range: the span that covers 90% of the 200 plausible versions (from the 5th
to the 95th percentile).

### Assumed margins of error {#assumed-wpp-v1}

The UN World Population Prospects publishes no margins of error for its estimates of past
years. Until Marbles adds sources that do, it uses these assumed margins, wider for earlier
years and for projected years:

| Years                   | Births (± per one standard deviation) | Chance of dying (logit scale, SD) |
| ----------------------- | ------------------------------------- | --------------------------------- |
| 1950                    | about 10%                             | 0.20                              |
| 1950–1990               | narrowing steadily                    | narrowing steadily                |
| 1990–2023               | about 3%                              | 0.06                              |
| 2024 onward (projected) | about 4%                              | 0.08                              |

On the logit scale, a shift of 0.20 moves a 1-in-7 chance to roughly 1 in 6 or 1 in 8.
These margins are assumptions, not measurements, and are labelled as such wherever a range
uses them.
