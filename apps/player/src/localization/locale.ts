export type Locale = "en" | "pl";

const STORAGE_KEY = "guestplayer.locale";
const isLocale = (value: string | null | undefined): value is Locale => value === "en" || value === "pl";

export function resolveLocale(languages: readonly string[] = [], language?: string, saved?: string | null): Locale {
  if (isLocale(saved)) return saved;
  for (const tag of languages.length ? languages : [language]) {
    const primary = tag?.split("-", 1)[0].toLowerCase();
    if (isLocale(primary)) return primary;
  }
  return "en";
}

export function getInitialLocale(): Locale {
  let saved: string | null = null;
  try {
    saved = window.localStorage?.getItem(STORAGE_KEY) ?? null;
  } catch {
    // Storage can be blocked even when the browser exposes the API.
  }
  return resolveLocale(navigator.languages, navigator.language, saved);
}

export function saveLocale(locale: Locale) {
  try {
    window.localStorage?.setItem(STORAGE_KEY, locale);
  } catch {
    // The active choice still works for the life of this page.
  }
}
