import type { Locale } from "./localization/locale";
import { LocaleProvider } from "./localization/LocaleProvider";
import { PlayerPage } from "./pages/PlayerPage";

export function App({ initialLocale }: { initialLocale?: Locale }) {
  return <LocaleProvider initialLocale={initialLocale}><PlayerPage /></LocaleProvider>;
}
