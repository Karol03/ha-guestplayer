import { getInitialLocale, resolveLocale } from "./locale";

test.each([
  [["fr-FR", "pl-PL", "en-US"], "fr-FR", "pl"],
  [["en-GB", "pl"], "en-GB", "en"],
  [[], "PL-pl", "pl"],
  [undefined, "pl-PL", "pl"],
  [["fr-FR"], "pl", "en"],
  [[], undefined, "en"],
] as const)("resolves ranked languages %j and browser language %s to %s", (languages, language, expected) => {
  expect(resolveLocale(languages, language)).toBe(expected);
});

test("detects the browser language without consulting storage", () => {
  const storage = vi.spyOn(window, "localStorage", "get");
  const languages = vi.spyOn(navigator, "languages", "get").mockReturnValue(["pl-PL"]);
  try {
    expect(getInitialLocale()).toBe("pl");
    expect(storage).not.toHaveBeenCalled();
  } finally {
    storage.mockRestore();
    languages.mockRestore();
  }
});
