'use client'

import { createContext, useContext, useState, useCallback, ReactNode } from 'react'
import en from '@/locales/en.json'
import es from '@/locales/es.json'

type Locale = 'en' | 'es'
type Translations = typeof en

const dictionaries: Record<Locale, Translations> = { en, es }

interface LanguageContextType {
  locale: Locale
  setLocale: (locale: Locale) => void
  t: (key: string) => string
  dict: Translations
}

const LanguageContext = createContext<LanguageContextType | null>(null)

function getNestedValue(obj: Record<string, unknown>, path: string): string {
  const keys = path.split('.')
  let current: unknown = obj

  for (const key of keys) {
    if (current && typeof current === 'object' && key in current) {
      current = (current as Record<string, unknown>)[key]
    } else {
      console.warn(`[i18n] Missing key: ${path}`)
      return path
    }
  }

  if (typeof current === 'string') {
    return current
  }

  console.warn(`[i18n] Key "${path}" is not a string`)
  return path
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>('en')

  const setLocale = useCallback((newLocale: Locale) => {
    setLocaleState(newLocale)
    if (typeof window !== 'undefined') {
      localStorage.setItem('orthogonal-locale', newLocale)
      document.documentElement.lang = newLocale
    }
  }, [])

  const t = useCallback(
    (key: string): string => {
      return getNestedValue(dictionaries[locale] as Record<string, unknown>, key)
    },
    [locale]
  )

  const dict = dictionaries[locale]

  return (
    <LanguageContext.Provider value={{ locale, setLocale, t, dict }}>
      {children}
    </LanguageContext.Provider>
  )
}

export function useLanguage(): LanguageContextType {
  const context = useContext(LanguageContext)
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider')
  }
  return context
}

export function useTranslation() {
  const { t, locale, dict } = useLanguage()
  return { t, locale, dict }
}
