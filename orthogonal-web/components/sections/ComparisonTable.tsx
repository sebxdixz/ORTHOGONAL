'use client'

import { motion, useInView } from "framer-motion"
import { useRef } from "react"
import { Container, Divider } from "@/components/ui"
import { fadeInUp, staggerContainer } from "@/lib/animations"
import { useTranslation } from "@/context/LanguageContext"

type MetricKey = 'errorRate' | 'latency' | 'cost' | 'adaptability' | 'scalability' | 'availability'

const METRIC_KEYS: MetricKey[] = ['errorRate', 'latency', 'cost', 'adaptability', 'scalability', 'availability']

const STATUS_MAP: Record<MetricKey, { human: string; rpa: string; orthogonal: string }> = {
  errorRate: { human: 'bad', rpa: 'medium', orthogonal: 'good' },
  latency: { human: 'bad', rpa: 'medium', orthogonal: 'good' },
  cost: { human: 'bad', rpa: 'medium', orthogonal: 'good' },
  adaptability: { human: 'good', rpa: 'bad', orthogonal: 'good' },
  scalability: { human: 'medium', rpa: 'good', orthogonal: 'good' },
  availability: { human: 'bad', rpa: 'medium', orthogonal: 'good' },
}

function StatusIndicator({ status }: { status: string }) {
  const colors = {
    good: "bg-orthogonal-success",
    medium: "bg-orthogonal-amber",
    bad: "bg-orthogonal-error",
  }
  
  return (
    <span className={`inline-block w-2 h-2 rounded-full ${colors[status as keyof typeof colors]} mr-2`} />
  )
}

function TableCell({ 
  data, 
  isHeader = false,
  delay = 0 
}: { 
  data: { value: string; status: string; note?: string }; 
  isHeader?: boolean;
  delay?: number;
}) {
  return (
    <motion.td
      className={`px-4 py-4 font-mono text-sm ${isHeader ? 'font-semibold' : ''}`}
      initial={{ opacity: 0 }}
      whileInView={{ opacity: 1 }}
      transition={{ duration: 0.3, delay }}
      viewport={{ once: true }}
    >
      <div className="flex items-center">
        <StatusIndicator status={data.status} />
        <span className={data.status === "good" ? "text-orthogonal-white" : "text-orthogonal-white/60"}>
          {data.value}
        </span>
      </div>
      {data.note && (
        <div className="text-xs text-orthogonal-steel mt-1 ml-4">
          {data.note}
        </div>
      )}
    </motion.td>
  )
}

export function ComparisonTable() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-100px" })
  const { t, dict } = useTranslation()

  const columns = [
    { key: "human", label: t('comparison.columns.human'), icon: "👤" },
    { key: "rpa", label: t('comparison.columns.rpa'), icon: "🤖" },
    { key: "orthogonal", label: t('comparison.columns.orthogonal'), icon: "◈" },
  ]

  const stats = dict.comparison.stats
  const notes = dict.comparison.notes as string[]

  return (
    <section id="comparison" className="py-24 md:py-32 relative bg-orthogonal-dim/30" ref={ref}>
      <Container>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate={isInView ? "visible" : "hidden"}
        >
          {/* Section Header */}
          <motion.div className="mb-16 text-center" variants={fadeInUp}>
            <div className="font-mono text-xs text-orthogonal-steel tracking-widest mb-4">
              {t('comparison.sectionLabel')}
            </div>
            <h2 className="text-3xl md:text-5xl font-sans font-bold tracking-tight mb-4">
              {t('comparison.sectionTitle')}
            </h2>
            <p className="font-mono text-sm md:text-base text-orthogonal-white/60 max-w-2xl mx-auto">
              {t('comparison.sectionDesc')}
            </p>
          </motion.div>

          {/* Comparison Table */}
          <motion.div 
            className="overflow-x-auto"
            variants={fadeInUp}
          >
            <table className="w-full border-collapse">
              {/* Header */}
              <thead>
                <tr className="border-b border-orthogonal-steel">
                  <th className="px-4 py-4 text-left font-mono text-xs text-orthogonal-steel tracking-widest">
                    {t('comparison.columns.metric')}
                  </th>
                  {columns.map((col) => (
                    <th 
                      key={col.key}
                      className={`px-4 py-4 text-left font-mono text-xs tracking-widest ${
                        col.key === "orthogonal" 
                          ? "text-orthogonal-amber" 
                          : "text-orthogonal-steel"
                      }`}
                    >
                      <span className="mr-2">{col.icon}</span>
                      {col.label}
                    </th>
                  ))}
                </tr>
              </thead>

              {/* Body */}
              <tbody>
                {METRIC_KEYS.map((metricKey, rowIndex) => {
                  const metric = dict.comparison.metrics[metricKey]
                  const statuses = STATUS_MAP[metricKey]
                  
                  return (
                    <motion.tr
                      key={metricKey}
                      className="border-b border-orthogonal-steel/30 hover:bg-orthogonal-dim/50 transition-colors"
                      initial={{ opacity: 0, x: -20 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.4, delay: rowIndex * 0.1 }}
                      viewport={{ once: true }}
                    >
                      <td className="px-4 py-4 font-mono text-sm text-orthogonal-white/80 font-semibold">
                        {metric.label}
                      </td>
                      <TableCell 
                        data={{ value: metric.human, status: statuses.human }} 
                        delay={rowIndex * 0.1 + 0.1} 
                      />
                      <TableCell 
                        data={{ 
                          value: metric.rpa, 
                          status: statuses.rpa, 
                          note: (metric as { rpaNote?: string }).rpaNote
                        }} 
                        delay={rowIndex * 0.1 + 0.2} 
                      />
                      <TableCell 
                        data={{ value: metric.orthogonal, status: statuses.orthogonal }} 
                        delay={rowIndex * 0.1 + 0.3} 
                      />
                    </motion.tr>
                  )
                })}
              </tbody>
            </table>
          </motion.div>

          {/* Bottom Stats */}
          <motion.div 
            className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6"
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.5 }}
            viewport={{ once: true }}
          >
            <div className="border border-orthogonal-steel p-6 text-center">
              <div className="font-mono text-3xl md:text-4xl font-bold text-orthogonal-success mb-2">
                {stats.errorReduction.value}
              </div>
              <div className="font-mono text-xs text-orthogonal-steel">
                {stats.errorReduction.label}
              </div>
            </div>
            <div className="border border-orthogonal-steel p-6 text-center">
              <div className="font-mono text-3xl md:text-4xl font-bold text-orthogonal-amber mb-2">
                {stats.speedup.value}
              </div>
              <div className="font-mono text-xs text-orthogonal-steel">
                {stats.speedup.label}
              </div>
            </div>
            <div className="border border-orthogonal-steel p-6 text-center">
              <div className="font-mono text-3xl md:text-4xl font-bold text-orthogonal-cyan mb-2">
                {stats.savings.value}
              </div>
              <div className="font-mono text-xs text-orthogonal-steel">
                {stats.savings.label}
              </div>
            </div>
          </motion.div>

          {/* Terminal-style note */}
          <motion.div
            className="mt-12 font-mono text-xs text-orthogonal-steel"
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            transition={{ delay: 0.8 }}
            viewport={{ once: true }}
          >
            {notes.map((note, i) => (
              <div key={i}>
                <span className="text-orthogonal-success">$</span> {note}
              </div>
            ))}
          </motion.div>
        </motion.div>
      </Container>

      <div className="absolute bottom-0 left-0 right-0">
        <Divider />
      </div>
    </section>
  )
}
