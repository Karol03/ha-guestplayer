export type Locale = "en" | "pl";

export function resolveLocale(languages: readonly string[] = [], language?: string): Locale {
  for (const tag of languages.length ? languages : [language]) {
    const primary = tag?.split("-", 1)[0].toLowerCase();
    if (primary === "en" || primary === "pl") return primary;
  }
  return "en";
}

export function getInitialLocale(): Locale {
  return resolveLocale(navigator.languages, navigator.language);
}
