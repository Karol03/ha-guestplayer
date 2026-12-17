import { createContext, useContext, useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import type { Locale } from "./locale";
import { getInitialLocale } from "./locale";
import { messages } from "./messages";

const LocaleContext = createContext<Locale>("en");

export function LocaleProvider({ initialLocale, children }: { initialLocale?: Locale; children: ReactNode }) {
  const [locale] = useState(() => initialLocale ?? getInitialLocale());
  useLayoutEffect(() => { document.documentElement.lang = locale; }, [locale]);

  return <LocaleContext.Provider value={locale}>{children}</LocaleContext.Provider>;
}

export const useMessages = () => messages[useContext(LocaleContext)];
