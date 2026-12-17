import { useMessages, usePlayerLocale } from "../localization/LocaleProvider";

export function LanguageSelector() {
  const preference = usePlayerLocale();
  const text = useMessages();
  if (!preference) return null;

  return <label className="language-selector">
    {text.language}
    <select value={preference.locale} onChange={event => {
      const { value } = event.currentTarget;
      if (value === "en" || value === "pl") preference.chooseLocale(value);
    }}>
      <option value="en" lang="en">English</option>
      <option value="pl" lang="pl">Polski</option>
    </select>
  </label>;
}
