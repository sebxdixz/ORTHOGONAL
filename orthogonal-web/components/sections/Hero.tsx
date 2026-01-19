'use client'

import { useState } from "react"
import { motion } from "framer-motion"
import { Container, Button, TerminalText, Divider } from "@/components/ui"
import { fadeInUp, staggerContainer } from "@/lib/animations"
import { useTranslation } from "@/context/LanguageContext"

export function Hero() {
  const { t, locale } = useTranslation()
  const [titleComplete, setTitleComplete] = useState(false)
  const [subtitleComplete, setSubtitleComplete] = useState(false)

  return (
    <section className="relative min-h-screen flex items-center justify-center overflow-hidden">
      {/* Grid Pattern Background */}
      <div className="absolute inset-0 grid-pattern pointer-events-none" />
      
      {/* Coordinate Lines */}
      <div className="absolute top-20 left-6 md:left-12 font-mono text-xs text-orthogonal-steel">
        <span>{t('hero.coordinates.lat')}</span>
      </div>
      <div className="absolute top-20 right-6 md:right-12 font-mono text-xs text-orthogonal-steel">
        <span>{t('hero.coordinates.lng')}</span>
      </div>

      <Container className="relative z-10">
        <motion.div
          className="flex flex-col items-center text-center"
          variants={staggerContainer}
          initial="hidden"
          animate="visible"
        >
          {/* Main Title */}
          <motion.h1 
            className="text-4xl md:text-6xl lg:text-8xl font-sans font-bold tracking-tighter mb-6"
            variants={fadeInUp}
          >
            <TerminalText
              key={`title-${locale}`}
              text={t('hero.headline')}
              speed={35}
              delay={500}
              showCursor={!titleComplete}
              onComplete={() => setTitleComplete(true)}
              className="text-orthogonal-white"
            />
          </motion.h1>

          {/* Subtitle */}
          {titleComplete && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.3 }}
            >
              <p className="font-mono text-sm md:text-base text-orthogonal-white/60 tracking-widest mb-12">
                <TerminalText
                  key={`sub-${locale}`}
                  text={t('hero.subheadline')}
                  speed={25}
                  delay={200}
                  showCursor={!subtitleComplete}
                  onComplete={() => setSubtitleComplete(true)}
                />
              </p>
            </motion.div>
          )}

          {/* CTA */}
          {subtitleComplete && (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.2 }}
              className="flex gap-4"
            >
              <Button variant="outline" size="lg">
                {t('hero.cta')}
              </Button>
            </motion.div>
          )}

          {/* Scroll Indicator */}
          {subtitleComplete && (
            <motion.div
              className="absolute bottom-12 left-1/2 -translate-x-1/2"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 1 }}
            >
              <motion.div
                className="flex flex-col items-center gap-2"
                animate={{ y: [0, 8, 0] }}
                transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
              >
                <span className="font-mono text-xs text-orthogonal-steel tracking-widest">
                  {t('hero.scroll')}
                </span>
                <div className="w-px h-8 bg-orthogonal-steel" />
              </motion.div>
            </motion.div>
          )}
        </motion.div>
      </Container>

      {/* Bottom Line */}
      <div className="absolute bottom-0 left-0 right-0">
        <Divider animated />
      </div>
    </section>
  )
}
