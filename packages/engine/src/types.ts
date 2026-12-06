/**
 * Shard schema: the JSON the Python pipeline writes and the engine reads.
 * Bump SCHEMA_VERSION on any breaking change, in both places.
 */

export const SCHEMA_VERSION = 3;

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
  /** "published": the source's own interval; "assumed": a documented default margin. */
  kind: 'assumed' | 'published';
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
  shards: Record<string, { bytes: number; sha256: string }>;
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
  /** SD of the logit-scale uncertainty shock on this country's mortality, per year. */
  qLogitSd: number[];
  qUncertainty: UncertaintyBasis;
  wealth: WealthScale;
  src: { srb: string[]; q: string[] };
}

export interface DataSource {
  manifest(): Promise<Manifest>;
  core(): Promise<CoreShard>;
  country(iso3: string): Promise<CountryShard>;
}

export type Sex = 'female' | 'male';

export interface BirthWealth {
  /** Within-country rank of the household the drawn person is born into (0–1). */
  rank: number;
  /** Global percentile of that household in the birth year (0–100). */
  globalPercentile: number;
  basis: WealthBasis;
}

export type LifeOutcome =
  { status: 'alive'; ageToday: number } | { status: 'dead'; deathYear: number; ageAtDeath: number };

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
  };
  life: LifeOutcome;
  /** Source ids used for this draw, in the order they matter to the narrative. */
  sources: string[];
}
