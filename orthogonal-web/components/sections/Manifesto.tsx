'use client'

import { motion, useInView } from "framer-motion"
import { useRef } from "react"
import { Container, Divider } from "@/components/ui"
import { fadeInUp, staggerContainer } from "@/lib/animations"

const manifestoContent = {
  title: "THE ELIMINATION OF HUMAN ERROR",
  subtitle: "A declaration of operational perfection",
  paragraphs: [
    "El error humano no es una falla del individuo. Es una limitación inherente al sistema biológico. Fatiga, distracción, sesgo cognitivo — variables impredecibles en procesos que exigen precisión absoluta.",
    "ORTHOGONAL no reemplaza trabajadores. Reemplazamos las condiciones que generan errores. Automatización cognitiva significa delegar decisiones críticas a sistemas que no duermen, no se distraen, no asumen.",
    "Cada milisegundo de latencia humana es un vector de riesgo. Cada decisión manual es una variable no controlada. Nuestros sistemas procesan, analizan y ejecutan mientras el pensamiento humano aún formula la pregunta.",
  ],
  quote: {
    text: "La perfección operacional no es la ausencia de humanos. Es la ausencia de limitaciones humanas.",
    author: "ORTHOGONAL SYSTEMS",
  },
  stats: [
    { value: "99.97%", label: "PRECISION RATE" },
    { value: "0.003ms", label: "AVG LATENCY" },
    { value: "0", label: "HUMAN ERRORS" },
  ],
}

export function Manifesto() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-100px" })

  return (
    <section id="manifesto" className="py-24 md:py-32 relative" ref={ref}>
      <Container>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate={isInView ? "visible" : "hidden"}
        >
          {/* Two Column Layout */}
          <div className="grid md:grid-cols-2 gap-12 md:gap-24">
            {/* Left Column - Title */}
            <motion.div variants={fadeInUp}>
              <div className="sticky top-32">
                <span className="font-mono text-xs text-orthogonal-steel tracking-widest block mb-4">
                  003 / MANIFESTO
                </span>
                <h2 className="text-3xl md:text-4xl lg:text-5xl font-sans font-bold tracking-tight mb-6 leading-tight">
                  {manifestoContent.title}
                </h2>
                <p className="font-mono text-sm text-orthogonal-white/50">
                  {manifestoContent.subtitle}
                </p>

                {/* Stats */}
                <div className="grid grid-cols-3 gap-4 mt-12 pt-8 border-t border-orthogonal-steel">
                  {manifestoContent.stats.map((stat, index) => (
                    <motion.div
                      key={stat.label}
                      initial={{ opacity: 0, y: 20 }}
                      whileInView={{ opacity: 1, y: 0 }}
                      transition={{ delay: 0.4 + index * 0.1 }}
                      viewport={{ once: true }}
                    >
                      <div className="text-2xl md:text-3xl font-sans font-bold mb-1">
                        {stat.value}
                      </div>
                      <div className="font-mono text-xs text-orthogonal-steel">
                        {stat.label}
                      </div>
                    </motion.div>
                  ))}
                </div>
              </div>
            </motion.div>

            {/* Right Column - Content */}
            <motion.div className="space-y-8" variants={fadeInUp}>
              {manifestoContent.paragraphs.map((paragraph, index) => (
                <motion.p
                  key={index}
                  className="font-mono text-sm md:text-base text-orthogonal-white/70 leading-relaxed"
                  initial={{ opacity: 0, y: 20 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.15 }}
                  viewport={{ once: true }}
                >
                  {paragraph}
                </motion.p>
              ))}

              {/* Quote Block */}
              <motion.blockquote
                className="border-l-2 border-orthogonal-white pl-6 py-4 mt-12"
                initial={{ opacity: 0, x: -20 }}
                whileInView={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.5 }}
                viewport={{ once: true }}
              >
                <p className="font-sans text-lg md:text-xl font-medium mb-4 leading-relaxed">
                  &ldquo;{manifestoContent.quote.text}&rdquo;
                </p>
                <cite className="font-mono text-xs text-orthogonal-steel not-italic tracking-widest">
                  — {manifestoContent.quote.author}
                </cite>
              </motion.blockquote>
            </motion.div>
          </div>
        </motion.div>
      </Container>

      <div className="absolute bottom-0 left-0 right-0">
        <Divider />
      </div>
    </section>
  )
}
