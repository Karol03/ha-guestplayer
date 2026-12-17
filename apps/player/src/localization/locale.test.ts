import { getInitialLocale, resolveLocale } from "./locale";

test.each([
  [["fr-FR", "pl-PL", "en-US"], "fr-FR", null, "pl"],
  [["en-GB", "pl"], "en-GB", null, "en"],
  [[], "PL-pl", null, "pl"],
  [["fr-FR"], "pl", null, "en"],
  [[], undefined, null, "en"],
  [["en"], "en", "pl", "pl"],
  [["pl"], "pl", "invalid", "pl"],
] as const)("resolves ranked languages %j, browser language %s and saved choice %s", (languages, language, saved, expected) => {
  expect(resolveLocale(languages, language, saved)).toBe(expected);
});

test("uses browser preferences when storage is blocked", () => {
  const storage = vi.spyOn(window, "localStorage", "get").mockImplementation(() => {
    throw new DOMException("Storage blocked", "SecurityError");
  });
  const languages = vi.spyOn(navigator, "languages", "get").mockReturnValue(["pl-PL"]);
  try {
    expect(getInitialLocale()).toBe("pl");
  } finally {
    storage.mockRestore();
    languages.mockRestore();
  }
});
