/** Minimal ICU MessageFormat translator. Formatters are compiled once per key. */

import { IntlMessageFormat } from 'intl-messageformat';

export type Messages = Record<string, string>;
export type Values = Record<string, string | number>;
export type Translate = (key: string, values?: Values) => string;

export function createTranslator(locale: string, messages: Messages): Translate {
  const compiled = new Map<string, IntlMessageFormat>();
  return (key, values) => {
    let fmt = compiled.get(key);
    if (!fmt) {
      const msg = messages[key];
      if (msg === undefined) throw new Error(`missing message: ${key}`);
      fmt = new IntlMessageFormat(msg, locale);
      compiled.set(key, fmt);
    }
    const out = fmt.format(values);
    if (typeof out !== 'string') throw new Error(`message ${key} did not format to a string`);
    return out;
  };
}
