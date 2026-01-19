'use client'

import { Container, Divider, LanguageSwitch } from "@/components/ui"
import { motion } from "framer-motion"
import Link from "next/link"
import { useTranslation } from "@/context/LanguageContext"

export function Header() {
  const { t } = useTranslation()

  const navItems = [
    { label: t('nav.products'), href: "#products" },
    { label: t('nav.manifesto'), href: "#manifesto" },
    { label: t('nav.contact'), href: "#contact" },
  ]

  return (
    <motion.header
      className="fixed top-0 left-0 right-0 z-50 bg-orthogonal-black/90 backdrop-blur-sm"
      initial={{ y: -100 }}
      animate={{ y: 0 }}
      transition={{ duration: 0.6, ease: [0.25, 0.46, 0.45, 0.94] }}
    >
      <Container>
        <div className="flex items-center justify-between h-16 md:h-20">
          <Link 
            href="/" 
            className="font-sans font-bold text-lg md:text-xl tracking-tight glitch-hover"
          >
            ORTHOGONAL
          </Link>

          <nav className="hidden md:flex items-center gap-8">
            {navItems.map((item) => (
              <Link
                key={item.label}
                href={item.href}
                className="font-mono text-sm tracking-widest text-orthogonal-white/70 hover:text-orthogonal-white transition-colors duration-150"
              >
                {item.label}
              </Link>
            ))}
            <LanguageSwitch />
          </nav>

          <div className="md:hidden flex items-center gap-4">
            <LanguageSwitch />
            <button className="font-mono text-xs tracking-widest border border-orthogonal-steel px-3 py-2 hover:bg-orthogonal-white hover:text-orthogonal-black transition-colors">
              MENU
            </button>
          </div>
        </div>
      </Container>
      <Divider />
    </motion.header>
  )
}
