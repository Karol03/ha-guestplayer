import { createContext, useContext, useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import type { Locale } from "./locale";
import { getInitialLocale, saveLocale } from "./locale";
import { messages } from "./messages";

interface LocaleContextValue {
  locale: Locale;
  chooseLocale: (locale: Locale) => void;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

export function LocaleProvider({ initialLocale, children }: { initialLocale?: Locale; children: ReactNode }) {
  const [locale, setLocale] = useState(() => initialLocale ?? getInitialLocale());
  useLayoutEffect(() => { document.documentElement.lang = locale; }, [locale]);

  function chooseLocale(next: Locale) {
    setLocale(next);
    saveLocale(next);
  }

  return <LocaleContext.Provider value={{ locale, chooseLocale }}>{children}</LocaleContext.Provider>;
}

export const usePlayerLocale = () => useContext(LocaleContext);
export const useMessages = () => messages[usePlayerLocale()?.locale ?? "en"];
