/**
 * Shard schema: the JSON the Python pipeline writes and the engine reads.
 * Bump SCHEMA_VERSION on any breaking change, in both places.
 */

export const SCHEMA_VERSION = 15;

export interface SourceRef {
  id: string;
  title: string;
  publisher: string;
  edition: string;
  url: string;
  license: string;
  citation: string;
  /** First calendar year whose figures are projections rather than estimates, if any. */
  projectedFrom?: number;
}

/** Where a table's uncertainty comes from. */
export interface UncertaintyBasis {
  /**
   * "published": the source's own interval; "assumed": a documented default margin; "mixed":
   * published intervals for some parts and assumed margins for others.
   */
  kind: 'assumed' | 'published' | 'mixed';
  /** Methodology anchor that documents it, e.g. "assumed-wpp-v1". */
  basis: string;
}

export interface Manifest {
  schema: number;
  build: string;
  referenceYear: number;
  /** Earliest birth year the app supports in this build. */
  minBirthYear: number;
  /** Number of parameter replicates ("plausible worlds") for uncertainty propagation. */
  replicates: number;
  sources: SourceRef[];
  /** Every file of the build: path → bytes. SHA-256 checksums are in SHA256SUMS beside it. */
  shards: Record<string, number>;
  /** What each country's figures rest on, by ISO3 (requirements §10.3; methodology page). */
  fidelity?: Record<string, FidelityEntry>;
}

/** How directly a part of the model was fitted for a country. */
export type FidelityGrade = 'country' | 'region' | 'pooled' | 'base-year' | 'assumed';

export interface FidelityEntry {
  /** First birth year a survey covers (later ones are covered too); null: published tables. */
  hand: number | null;
  /** [first, last] year resting on PIP's surveys, or how the distribution was made without. */
  wealth: [number, number] | 'modeled' | 'donor';
  /** How births lean to poorer households (absent from builds before it). */
  births?: FidelityGrade;
  survival: FidelityGrade;
  schooling: FidelityGrade;
  /** Weakest of the urban and parents' correlations with household wealth. */
  family: FidelityGrade | null;
  children: FidelityGrade;
  /** Weakest of the income persistence and the schooling correlations. */
  adult: FidelityGrade;
  /** [first, last] migrant stock year; null where people born there stay. */
  migration: [number, number] | null;
}

export interface CoreCountry {
  iso3: string;
  /** Short display name, e.g. "United States". */
  name: string;
  /** Name as used after "in", e.g. "the United States". */
  nameIn: string;
  /** Live births per calendar year, startYear..endYear. */
  births: number[];
  src: string[];
}

export interface CoreShard {
  schema: number;
  startYear: number;
  endYear: number;
  /** SD of the multiplicative (log-scale) uncertainty on births, per year. */
  birthsLogSd: number[];
  birthsUncertainty: UncertaintyBasis;
  countries: CoreCountry[];
}

export interface LifeTables {
  /** Probabilities are stored as integers; divide by scale. */
  scale: number;
  /** Last age row; its probability of dying is 1 (open age interval). */
  maxAge: number;
  /** [yearIndex][age] probability of dying between exact age x and x+1 (scaled). */
  female: number[][];
  male: number[][];
}

/** Life tables projected beyond endYear (WPP medium variant), stored every few years. */
export interface ProjectedLifeTables {
  years: number[];
  /** [yearIndex][age], same scale as LifeTables. */
  female: number[][];
  male: number[][];
}

/**
 * How death risk varies with the household a drawn person is born into. Gradients are log
 * relative indexes of inequality (RII): log RR = g × (0.5 − rank), rank 0 poorest, 1 richest.
 */
export interface MortalityGradients {
  /** Lower age bound of each band, ascending from 0. */
  bands: number[];
  wealth: {
    /** Log RII per band. */
    g: number[];
    /** SD of g per band across plausible worlds. */
    sd: number[];
    /** Where each band's gradient comes from. */
    basis: ('country' | 'region' | 'pooled' | 'literature' | 'assumed')[];
    /** Shock group per band; bands sharing a group move together. */
    shock: string[];
  };
  /**
   * Joint model under age 5 where the country has survey birth hands: one coefficient row per
   * band (infant, 1–4) over `terms` (wealth as log RII, rural, mother's primary, secondary,
   * higher vs none), and the lower-triangular factor of each row's covariance.
   */
  hand: { terms: string[]; coef: number[][]; chol: number[][][]; src: string[] } | null;
  /**
   * Under 5 (the first two bands), for families from the published tables: the wealth gradient
   * net of urban or rural residence (log RII) and the log rate ratio of rural to urban at the
   * same wealth, from DHS rates by wealth and by residence. Null in older builds.
   */
  rural: {
    beta: number[];
    betaSd: number[];
    rho: number[];
    rhoSd: number[];
    basis: ('country' | 'region' | 'pooled')[];
    /** Shock group of each band's rural ratio (the net gradient moves with the wealth one). */
    shock: string[];
    src: string[];
  } | null;
  uncertainty: UncertaintyBasis;
  src: string[];
}

/**
 * Where people born in a country live: the share living abroad by sex, age and year, and their
 * destinations (UN International Migrant Stock).
 */
export interface MigrationTables {
  /** Stock years, ascending. */
  years: number[];
  /** Midpoint of each age group (the last is the open 75+ group). */
  ageMid: number[];
  /** [yearIndex][group] share of people born here living abroad. */
  female: number[][];
  male: number[][];
  /** Destinations of people born here living abroad: [yearIndex][dest] shares. */
  dest: { iso3: string[]; share: number[][] };
  /** SD of the logit-scale shock on the shares abroad, per calendar year startYear..endYear. */
  logitSd: number[];
  uncertainty: UncertaintyBasis;
  src: string[];
}

/** How a country-year's welfare level was obtained (methodology: global wealth scale). */
export type WealthBasis =
  'survey' | 'interpolation' | 'extrapolation' | 'modeled' | 'backcast' | 'donor';

/**
 * Within-country rank → global percentile, by year. A rank is the share of the country's people
 * living on less (0 = poorest, 1 = richest); the global percentile is the share of everyone alive
 * that year, worldwide, living on less (0–100).
 */
export interface WealthScale {
  /** Within-country ranks at which the scale is stored, ascending from 0 to 1. */
  ranks: number[];
  /** [yearIndex][rankIndex] global percentile. */
  gp: number[][];
  /** [yearIndex][rankIndex] SD of the global percentile across plausible worlds. */
  gpSd: number[][];
  basis: WealthBasis[];
  uncertainty: UncertaintyBasis;
  src: string[];
}

/**
 * Births across the country's wealth fifths (births.ts): births in fifth q are in proportion to
 * exp(β·c_q), c_q = +0.4 (poorest) to −0.4 (richest).
 */
export interface BirthsByWealth {
  /** [yearIndex] slope β (DHS fertility by wealth quintile, read at the year's TFR). */
  beta: number[];
  /** SD of the shock on β. */
  betaSd: number;
  /** "country": the country's own surveys shift the pooled curve; "pooled": the curve alone. */
  basis: 'country' | 'pooled';
  src: string[];
}

export const EDU_LEVELS = ['none', 'primary', 'secondary', 'higher'] as const;
/** Highest level of schooling attended (DHS/MICS basis). */
export type EduLevel = (typeof EDU_LEVELS)[number];

/** A distribution over categories, with the effective sample size behind it. */
export interface Dist {
  p: number[];
  /** Effective sample size: how many independent respondents the shares are worth. */
  ess: number;
}

export interface HandPlace {
  name: string;
  /** As used after "in"/"of", e.g. "the Red River Delta". */
  nameIn: string;
  /** Stable admin-1 id where the survey region is one admin-1 unit, else null. */
  admin1: string | null;
}

/**
 * Birth hand estimated from one survey: a chain of conditional distributions.
 * Indexes: place p, urban u (0 rural, 1 urban), wealth quintile q (0–4), mother's level m.
 */
export interface HandSurvey {
  id: string;
  source: string;
  year: number;
  /** First birth year the hand applies to; it applies through the reference year. */
  fromYear: number;
  places: HandPlace[];
  /** Over cells place × 2 + urban. */
  place: Dist;
  /** [p][u] over wealth deciles 1–10. */
  wealth: Dist[][];
  /** [p][u][q] over EDU_LEVELS. */
  motherEdu: Dist[][][];
  /** [u][q][m] over EDU_LEVELS. */
  fatherEdu: Dist[][][];
}

export interface BirthHands {
  surveys: HandSurvey[];
  uncertainty: UncertaintyBasis;
  src: string[];
}

export const SCHOOL_LEVELS = [
  'none',
  'somePrimary',
  'primary',
  'lowerSecondary',
  'upperSecondary',
  'postSecondary',
] as const;
/** Highest level of schooling completed (WCDE basis), or some primary school for somePrimary. */
export type SchoolLevel = (typeof SCHOOL_LEVELS)[number];

/**
 * Schooling a birth cohort completes, and how strongly it follows the parents'. Indexed by birth
 * year (yearIndex = birthYear − startYear).
 */
export interface SchoolingTables {
  /** Shares are those of residents aged 30–34 in birth year + readOffset. */
  readOffset: number;
  /** First birth year whose shares come from projected years. */
  firstProjected: number;
  /** [yearIndex] over SCHOOL_LEVELS. */
  female: number[][];
  male: number[][];
  /** [yearIndex] SD of the logit-scale shock on the cumulative shares. */
  logitSd: number[];
  /** [yearIndex] correlation of parents' and child's positions (polychoric), and its SD. */
  rho: number[];
  rhoSd: number[];
  basis: { shares: 'country' | 'region' | 'base-year'; rho: 'country' | 'region' | 'pooled' };
  /** Margins of the draw: assumed for the shares, estimated for the correlation. */
  uncertainty: UncertaintyBasis;
  /** Margins of the cohort shares alone (assumed). */
  sharesUncertainty: UncertaintyBasis;
  /** Sources of the shares read before 2020 (reconstruction) and from 2020 (projection). */
  src: { reconstruction: string[]; projection: string[]; rho: string[] };
}

/**
 * Income as an adult: the household's position among the country's households follows the
 * parents' household (correlation r, from GDIM's income elasticity) and the drawn person's own
 * schooling position (correlation kappa: FamilyTables.motherRho for women, fatherRho for men,
 * fitted to DHS schooling by wealth quintile; adult-wealth.ts).
 */
export interface AdultWealthTables {
  r: number;
  rSd: number;
  basis: 'country' | 'region' | 'pooled';
  uncertainty: UncertaintyBasis;
  src: string[];
}

/**
 * Children ever born. A birth cohort's mean (WPP, women) is scaled by relative fertility at each
 * level of schooling (WIC2023), and the number of children is drawn from a distribution with
 * that mean (parity progression ratios fitted to DHS distributions of women aged 45-49).
 */
export interface FertilityTables {
  /** [yearIndex] completed fertility of women born that year (births per woman). */
  mean: number[];
  /** [yearIndex] SD of the log-scale shock on the mean. */
  logSd: number[];
  /** [yearIndex] share of the cohort's births in WPP's projected years. */
  projected: number[];
  /** Youngest age of the profile's first group; groups are 5 years wide. */
  minAge: number;
  /** Last year WPP estimates (later years are projections). */
  lastEstimate: number;
  /** [yearIndex] share of the cohort's births by 5-year age group of mother, from minAge. */
  profile: number[][];
  /** Log of total fertility at each level of SCHOOL_LEVELS relative to lower secondary. */
  logRelative: number[];
  /** SD of the scale on logRelative (1 + gradientSd · z). */
  gradientSd: number;
  /** logit PPR_k = a[k] + b[k] · log(mean) + shift, k = 0..9; p0Sd: SD of a shock on PPR_0. */
  ppr: { a: number[]; b: number[]; p0Sd: number };
  basis: { relative: 'country' | 'region' };
  /** Margins of the draw (mixed: WPP's intervals, assumed elsewhere). */
  uncertainty: UncertaintyBasis;
  /** Margins of the cohort mean alone. */
  meanUncertainty: UncertaintyBasis;
  src: { mean: string[]; relative: string[]; shape: string[] };
}

/**
 * The family a drawn person is born into where no survey hand applies, from published tables:
 * urban or rural (WUP's urban share) and each parent's schooling (shares of the mothers and of
 * the fathers of the year's births, from WCDE cohorts and WPP births by mother's age). Each is a
 * standard normal position tied to the household's wealth position by a correlation (fitted to
 * DHS published tables, or assumed). Indexed by birth year (yearIndex = birthYear − startYear).
 */
export interface FamilyTables {
  /** [yearIndex] share of the population living in urban areas. */
  urban: number[];
  /** [yearIndex] SD of the logit-scale shock on the urban share. */
  urbanLogitSd: number[];
  urbanRho: number;
  urbanRhoSd: number;
  /** [yearIndex] over SCHOOL_LEVELS: the mothers, and the fathers, of the year's births. */
  mothers: number[][];
  fathers: number[][];
  /** [yearIndex] SD of the logit-scale shock on the parents' cumulative shares. */
  parentsLogitSd: number[];
  motherRho: number;
  motherRhoSd: number;
  fatherRho: number;
  fatherRhoSd: number;
  /** Correlation of the mother's and the father's positions (assumed). */
  parentsRho: number;
  parentsRhoSd: number;
  basis: {
    urban: 'country' | 'region';
    parents: 'country' | 'region';
    urbanRho: RhoBasis;
    motherRho: RhoBasis;
    fatherRho: RhoBasis;
  };
  uncertainty: UncertaintyBasis;
  src: { urban: string[]; parents: string[]; rho: string[] };
}

export type RhoBasis = 'country' | 'region' | 'pooled' | 'assumed';

export interface CountryShard {
  schema: number;
  iso3: string;
  name: string;
  nameIn: string;
  startYear: number;
  endYear: number;
  /** Sex ratio at birth (males per 100 females), per year. */
  srb: number[];
  q: LifeTables;
  qProj: ProjectedLifeTables;
  /** SD of the logit-scale uncertainty shock on this country's mortality, per year. */
  qLogitSd: number[];
  qUncertainty: UncertaintyBasis;
  wealth: WealthScale;
  birthsByWealth: BirthsByWealth;
  /** Birth hands from household surveys, or null where none is available yet. */
  hands: BirthHands | null;
  mortality: MortalityGradients;
  /** Null where the UN publishes no migrant stock for people born here. */
  migration: MigrationTables | null;
  schooling: SchoolingTables;
  fertility: FertilityTables;
  family: FamilyTables;
  adultWealth: AdultWealthTables;
  src: { srb: string[]; q: string[] };
}

/**
 * The 100-marble trade's bank for one birth year: N drawn persons, the i-th from seed
 * bankSeed(birthYear, i), stored as their four axis values only.
 */
export interface TradeBank {
  schema: number;
  build: string;
  birthYear: number;
  n: number;
  /** Age at death, or expected age at death for those alive, in tenths of a year. */
  lifespan: number[];
  /** '1' where the lifespan is expected (alive), '0' where it is the age at death. */
  expected: string;
  /** Global income percentile today or at death, in tenths. */
  wealth: number[];
  schoolYears: number[];
  /** Per record: '1' reached age 5, '0' died before 5, '2' alive and not yet 5. */
  reached5: string;
}

export interface DataSource {
  manifest(): Promise<Manifest>;
  core(): Promise<CoreShard>;
  country(iso3: string): Promise<CountryShard>;
  /** The trade bank for a birth year (absent from builds without banks). */
  trade?(birthYear: number): Promise<TradeBank>;
}

export type Sex = 'female' | 'male';

export interface BirthWealth {
  /** Within-country rank of the household the drawn person is born into (0–1). */
  rank: number;
  /**
   * The birth's position among the year's births in the country (0–1, poorest first), which
   * differs from the rank because poorer households have more births (births.ts).
   */
  position: number;
  /** Global percentile of that household in the birth year (0–100). */
  globalPercentile: number;
  basis: WealthBasis;
}

/**
 * The circumstances a drawn person is born into. "survey": drawn from a household survey's
 * tables; "tables": drawn from published tables (FamilyTables) where no survey applies; "none":
 * neither (shards without family tables).
 */
export type BirthHand =
  | { tier: 'none' }
  | {
      tier: 'tables';
      urban: boolean;
      /** Highest level each parent completed (WCDE basis). */
      motherLevel: SchoolLevel;
      fatherLevel: SchoolLevel;
      /** The parents' position among the cohort's parents, on the standard normal scale. */
      parentsZ: number;
    }
  | {
      tier: 'survey';
      survey: string;
      surveyYear: number;
      place: HandPlace;
      urban: boolean;
      /** Household wealth decile within the country (1 = poorest tenth). */
      wealthDecile: number;
      motherEdu: EduLevel;
      fatherEdu: EduLevel;
    };

export type LifeOutcome =
  | {
      status: 'alive';
      ageToday: number;
      /** Expected age at death from today's age, on projected life tables (years, unrounded). */
      expectedAgeAtDeath: number;
    }
  | { status: 'dead'; deathYear: number; ageAtDeath: number };

export interface Place {
  iso3: string;
  name: string;
  nameIn: string;
}

/** A move between countries during the year the drawn person was `age`. */
export interface Move {
  year: number;
  age: number;
  /** "abroad": from the birth country; "home": back to it. */
  kind: 'abroad' | 'home';
  to: Place;
}

export interface DrawnPerson {
  seed: number;
  replicate: number;
  build: string;
  referenceYear: number;
  birthYear: number;
  birth: {
    iso3: string;
    countryName: string;
    countryNameIn: string;
    sex: Sex;
    wealth: BirthWealth;
    hand: BirthHand;
  };
  life: LifeOutcome;
  /** Moves between countries, in order. */
  moves: Move[];
  /** Where the drawn person lives in the reference year, or lived when they died. */
  residence: Place;
  /** Schooling completed, for a drawn person who reached SCHOOLING_MIN_AGE; else null. */
  schooling: { level: SchoolLevel } | null;
  /** Children born by the reference year (or death), for a drawn person who reached
   * CHILDREN_MIN_AGE or had a child; else null. */
  children: { count: number } | null;
  /**
   * The drawn person's household as an adult, for one who reached ADULT_MIN_AGE: its rank among
   * the households of the country they live in (0-1), held over adult life, and its place on
   * the world's income scale in `year` (the reference year, or the year of death).
   */
  adultWealth: { rank: number; year: number; iso3: string; globalPercentile: number } | null;
  /**
   * The household's place on the world's income scale in the reference year, or the year of
   * death: the adult household where there is one, else the household the drawn person was
   * born into, in the country they live in.
   */
  endWealth: { year: number; globalPercentile: number };
  /** Years of schooling completed by the reference year or death (approximate, by level). */
  schoolYears: number;
  /** Source ids used for this draw, in the order they matter to the narrative. */
  sources: string[];
}
