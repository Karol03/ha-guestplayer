import { createContext, useContext, useLayoutEffect, useState } from "react";
import type { ReactNode } from "react";
import type { Locale } from "./locale";
import { getInitialLocale } from "./locale";
import { messages } from "./messages";

export const MessagesContext = createContext(messages.en);

export function LocaleProvider({ initialLocale, children }: { initialLocale?: Locale; children: ReactNode }) {
  const [locale] = useState(() => initialLocale ?? getInitialLocale());
  useLayoutEffect(() => { document.documentElement.lang = locale; }, [locale]);

  return <MessagesContext.Provider value={messages[locale]}>{children}</MessagesContext.Provider>;
}

export const useMessages = () => useContext(MessagesContext);
