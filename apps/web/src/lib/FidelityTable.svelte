<script lang="ts">
  import type { CoreCountry, FidelityEntry, FidelityGrade, Manifest } from '@marbles/engine';
  import { t } from '#lib/i18n.ts';

  let { manifest, countries }: { manifest: Manifest; countries: CoreCountry[] } = $props();

  const rows = $derived(
    countries
      .filter((c) => manifest.fidelity?.[c.iso3])
      .map((c) => ({ c, f: manifest.fidelity![c.iso3]! }))
      .sort((a, b) => a.c.name.localeCompare(b.c.name, 'en')),
  );
  const surveyed = $derived(rows.filter((r) => r.f.hand !== null).length);

  const grade = (g: FidelityGrade | null) =>
    t('methods.fidelity.grade', { grade: g === 'base-year' ? 'baseYear' : (g ?? 'none') });

  function hand(f: FidelityEntry): string {
    return f.hand === null
      ? t('methods.fidelity.handTables')
      : t('methods.fidelity.handSurvey', { year: String(f.hand) });
  }

  function wealth(f: FidelityEntry): string {
    if (f.wealth === 'modeled') return t('methods.fidelity.wealthModeled');
    if (f.wealth === 'donor') return t('methods.fidelity.wealthDonor');
    const [first, last] = f.wealth;
    return t('methods.fidelity.wealthSurveys', { first: String(first), last: String(last) });
  }

  function migration(f: FidelityEntry): string {
    if (!f.migration) return t('methods.fidelity.none');
    const [first, last] = f.migration;
    return t('methods.fidelity.migrationYears', { first: String(first), last: String(last) });
  }
</script>

{#if rows.length}
  <p>{t('methods.fidelity.intro', { build: manifest.build, survey: surveyed })}</p>
  <details>
    <summary>{t('methods.fidelity.summary', { count: rows.length })}</summary>
    <!-- Scrolls sideways on narrow screens, so it takes keyboard focus. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div
      class="scroll"
      role="region"
      aria-label={t('methods.fidelity.summary', { count: rows.length })}
      tabindex="0"
    >
      <table>
        <thead>
          <tr>
            <th scope="col">{t('methods.fidelity.country')}</th>
            <th scope="col">{t('methods.fidelity.hand')}</th>
            <th scope="col">{t('methods.fidelity.wealth')}</th>
            <th scope="col">{t('methods.fidelity.births')}</th>
            <th scope="col">{t('methods.fidelity.survival')}</th>
            <th scope="col">{t('methods.fidelity.schooling')}</th>
            <th scope="col">{t('methods.fidelity.family')}</th>
            <th scope="col">{t('methods.fidelity.children')}</th>
            <th scope="col">{t('methods.fidelity.adult')}</th>
            <th scope="col">{t('methods.fidelity.migration')}</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as { c, f } (c.iso3)}
            <tr>
              <th scope="row">{c.name}</th>
              <td>{hand(f)}</td>
              <td>{wealth(f)}</td>
              <td>{grade(f.births ?? null)}</td>
              <td>{grade(f.survival)}</td>
              <td>{grade(f.schooling)}</td>
              <td>{grade(f.family)}</td>
              <td>{grade(f.children)}</td>
              <td>{grade(f.adult)}</td>
              <td>{migration(f)}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </details>
{/if}

<style>
  details {
    margin: 1rem 0;
  }
  summary {
    cursor: pointer;
    color: var(--accent);
  }
  .scroll {
    overflow-x: auto;
    margin-top: 0.75rem;
  }
  .scroll:focus-visible {
    outline: 2px solid var(--accent);
  }
  table {
    border-collapse: collapse;
    width: 100%;
    font-size: 0.85rem;
  }
  th,
  td {
    border-bottom: 1px solid var(--line);
    padding: 0.35rem 0.5rem;
    text-align: left;
    vertical-align: top;
  }
  thead th {
    position: sticky;
    top: 0;
    background: var(--bg, Canvas);
  }
  tbody th {
    font-weight: 500;
    white-space: nowrap;
  }
</style>
