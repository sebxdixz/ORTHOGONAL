'use client'

import { motion } from 'framer-motion'
import { useLanguage } from '@/context/LanguageContext'

export function LanguageSwitch() {
  const { locale, setLocale } = useLanguage()

  return (
    <div className="flex items-center gap-1 font-mono text-xs">
      <span className="text-orthogonal-steel mr-1">LANG:</span>
      <div className="flex border border-orthogonal-steel">
        <button
          onClick={() => setLocale('en')}
          className={`relative px-2 py-1 transition-colors duration-150 ${
            locale === 'en'
              ? 'text-orthogonal-black bg-orthogonal-white'
              : 'text-orthogonal-white/60 hover:text-orthogonal-white hover:bg-orthogonal-dim'
          }`}
        >
          {locale === 'en' && (
            <motion.div
              layoutId="locale-indicator"
              className="absolute inset-0 bg-orthogonal-white"
              initial={false}
              transition={{ type: 'spring', stiffness: 500, damping: 30 }}
            />
          )}
          <span className="relative z-10">EN</span>
        </button>
        <div className="w-px bg-orthogonal-steel" />
        <button
          onClick={() => setLocale('es')}
          className={`relative px-2 py-1 transition-colors duration-150 ${
            locale === 'es'
              ? 'text-orthogonal-black bg-orthogonal-white'
              : 'text-orthogonal-white/60 hover:text-orthogonal-white hover:bg-orthogonal-dim'
          }`}
        >
          {locale === 'es' && (
            <motion.div
              layoutId="locale-indicator"
              className="absolute inset-0 bg-orthogonal-white"
              initial={false}
              transition={{ type: 'spring', stiffness: 500, damping: 30 }}
            />
          )}
          <span className="relative z-10">ES</span>
        </button>
      </div>
    </div>
  )
}
