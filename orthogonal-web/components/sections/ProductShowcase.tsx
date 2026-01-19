'use client'

import { motion, useInView } from "framer-motion"
import { useRef } from "react"
import { Container, Button, Divider } from "@/components/ui"
import { fadeInUp, staggerContainer } from "@/lib/animations"
import { useTranslation } from "@/context/LanguageContext"

const CODE_SNIPPETS = {
  proctor: `def validate_invoice(invoice, po, receipt):
    if invoice.total != po.total:
        return REJECT("Amount mismatch")
    if receipt.qty < po.qty:
        return HOLD("Partial delivery")
    return APPROVE()`,
  arbiter: `def audit_price(sku, new_price, cost):
    if new_price < cost:
        return BLOCK("Negative margin")
    if is_anomaly(new_price, sku.history):
        return REVIEW("Price anomaly")
    return APPROVE()`,
}

function ProductIcon({ type, color }: { type: string; color: string }) {
  const colorClass = color === "amber" 
    ? "stroke-orthogonal-amber" 
    : "stroke-orthogonal-cyan"

  if (type === "proctor") {
    return (
      <svg viewBox="0 0 48 48" className={`w-12 h-12 ${colorClass}`} fill="none" strokeWidth="1.5">
        <circle cx="24" cy="24" r="18" />
        <circle cx="24" cy="24" r="8" />
        <line x1="24" y1="6" x2="24" y2="12" />
        <line x1="24" y1="36" x2="24" y2="42" />
        <line x1="6" y1="24" x2="12" y2="24" />
        <line x1="36" y1="24" x2="42" y2="24" />
        <motion.circle
          cx="24"
          cy="24"
          r="3"
          className="fill-current"
          animate={{ scale: [1, 1.2, 1] }}
          transition={{ duration: 2, repeat: Infinity }}
        />
      </svg>
    )
  }

  return (
    <svg viewBox="0 0 48 48" className={`w-12 h-12 ${colorClass}`} fill="none" strokeWidth="1.5">
      <path d="M24 6 L42 18 L42 36 L24 42 L6 36 L6 18 Z" />
      <line x1="24" y1="6" x2="24" y2="42" />
      <line x1="6" y1="18" x2="42" y2="18" />
      <motion.path
        d="M16 28 L22 34 L32 20"
        strokeWidth="2"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1, repeat: Infinity, repeatDelay: 2 }}
      />
    </svg>
  )
}

function AnomalyGraph() {
  return (
    <svg viewBox="0 0 200 60" className="w-full h-16">
      <path
        d="M0 45 L20 45 L40 42 L60 44 L80 43 L100 20 L120 44 L140 43 L160 45 L180 44 L200 45"
        fill="none"
        stroke="#333333"
        strokeWidth="1"
      />
      <motion.circle
        cx="100"
        cy="20"
        r="4"
        className="fill-orthogonal-amber"
        animate={{ scale: [1, 1.3, 1], opacity: [1, 0.7, 1] }}
        transition={{ duration: 1.5, repeat: Infinity }}
      />
      <motion.line
        x1="100"
        y1="25"
        x2="100"
        y2="55"
        stroke="#FF3333"
        strokeWidth="2"
        strokeDasharray="4 2"
        initial={{ opacity: 0 }}
        animate={{ opacity: [0, 1, 0] }}
        transition={{ duration: 2, repeat: Infinity }}
      />
      <text x="90" y="58" fill="#FF3333" fontSize="6" fontFamily="monospace">BLOCK</text>
    </svg>
  )
}

interface ProductData {
  id: 'proctor' | 'arbiter'
  version: string
  accentColor: 'cyan' | 'amber'
}

const PRODUCTS_CONFIG: ProductData[] = [
  { id: 'proctor', version: 'v2.0', accentColor: 'cyan' },
  { id: 'arbiter', version: 'v1.0', accentColor: 'amber' },
]

function ProductCard({ product, index }: { product: ProductData; index: number }) {
  const { t, dict } = useTranslation()
  const productData = dict.products[product.id]

  const borderColor = product.accentColor === "amber" 
    ? "border-orthogonal-amber/30 hover:border-orthogonal-amber/60" 
    : "border-orthogonal-cyan/30 hover:border-orthogonal-cyan/60"
  
  const accentText = product.accentColor === "amber"
    ? "text-orthogonal-amber"
    : "text-orthogonal-cyan"

  const accentBg = product.accentColor === "amber"
    ? "bg-orthogonal-amber/10 border-orthogonal-amber/30"
    : "bg-orthogonal-cyan/10 border-orthogonal-cyan/30"

  const stats = Object.values(productData.stats) as { value: string; label: string }[]
  const targets = productData.targets as string[]

  return (
    <motion.div
      className={`border ${borderColor} p-6 md:p-8 transition-colors duration-300`}
      initial={{ opacity: 0, y: 30 }}
      whileInView={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, delay: index * 0.2 }}
      viewport={{ once: true }}
    >
      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-4">
          <ProductIcon type={product.id} color={product.accentColor} />
          <div>
            <div className="flex items-center gap-3">
              <h3 className={`text-2xl md:text-3xl font-sans font-bold ${accentText}`}>
                {productData.name}
              </h3>
              <span className={`font-mono text-xs border px-2 py-0.5 ${accentBg}`}>
                {product.version}
              </span>
            </div>
            <p className="font-mono text-xs text-orthogonal-steel mt-1">
              {productData.role}
            </p>
          </div>
        </div>
      </div>

      {/* Headline */}
      <h4 className="text-lg md:text-xl font-sans font-semibold mb-3">
        {productData.headline}
      </h4>

      {/* Value Prop */}
      <p className="font-mono text-sm text-orthogonal-white/60 mb-6 leading-relaxed">
        {productData.valueProp}
      </p>

      {/* Visual Key */}
      <div className="bg-orthogonal-dim border border-orthogonal-steel p-4 mb-6">
        <div className="font-mono text-xs text-orthogonal-steel mb-2">
          {productData.visualLabel}
        </div>
        {product.id === "arbiter" ? (
          <AnomalyGraph />
        ) : (
          <pre className="font-mono text-xs text-orthogonal-white/80 overflow-x-auto">
            <code>{CODE_SNIPPETS[product.id]}</code>
          </pre>
        )}
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        {stats.map((stat) => (
          <div key={stat.label} className="text-center">
            <div className={`font-mono text-lg md:text-xl font-bold ${accentText}`}>
              {stat.value}
            </div>
            <div className="font-mono text-xs text-orthogonal-steel">
              {stat.label}
            </div>
          </div>
        ))}
      </div>

      {/* Target */}
      <div className="flex flex-wrap gap-2 mb-6">
        {targets.map((target) => (
          <span
            key={target}
            className="font-mono text-xs border border-orthogonal-steel px-2 py-1 text-orthogonal-white/60"
          >
            {target}
          </span>
        ))}
      </div>

      {/* CTA */}
      <Button variant="outline" size="md" className="w-full">
        {t('products.cta')}
      </Button>
    </motion.div>
  )
}

export function ProductShowcase() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-100px" })
  const { t } = useTranslation()

  return (
    <section id="products" className="py-24 md:py-32 relative" ref={ref}>
      <Container>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate={isInView ? "visible" : "hidden"}
        >
          {/* Section Header */}
          <motion.div className="mb-16 text-center" variants={fadeInUp}>
            <div className="font-mono text-xs text-orthogonal-steel tracking-widest mb-4">
              {t('products.sectionLabel')}
            </div>
            <h2 className="text-3xl md:text-5xl font-sans font-bold tracking-tight mb-4">
              {t('products.sectionTitle')}
            </h2>
            <p className="font-mono text-sm md:text-base text-orthogonal-white/60 max-w-2xl mx-auto">
              {t('products.sectionDesc')}
            </p>
          </motion.div>

          {/* Product Grid */}
          <div className="grid md:grid-cols-2 gap-8">
            {PRODUCTS_CONFIG.map((product, index) => (
              <ProductCard key={product.id} product={product} index={index} />
            ))}
          </div>
        </motion.div>
      </Container>

      <div className="absolute bottom-0 left-0 right-0">
        <Divider />
      </div>
    </section>
  )
}
