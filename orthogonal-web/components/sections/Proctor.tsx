'use client'

import { motion, useInView } from "framer-motion"
import { useRef } from "react"
import { Container, Button, Divider } from "@/components/ui"
import { fadeInUp, staggerContainer } from "@/lib/animations"

const features = [
  {
    id: "01",
    title: "AUTONOMOUS PROCUREMENT",
    description: "Sistema de adquisición autónomo que analiza y ejecuta decisiones de compra en tiempo real.",
  },
  {
    id: "02", 
    title: "PREDICTIVE LOGISTICS",
    description: "Algoritmos predictivos que optimizan rutas y tiempos de entrega antes de que ocurran disrupciones.",
  },
  {
    id: "03",
    title: "ZERO-LATENCY DECISIONS",
    description: "Procesamiento de decisiones en milisegundos. Sin intervención humana. Sin errores humanos.",
  },
]

function NetworkGraph() {
  const nodes = [
    { cx: 100, cy: 80, delay: 0 },
    { cx: 200, cy: 50, delay: 0.1 },
    { cx: 300, cy: 90, delay: 0.2 },
    { cx: 150, cy: 150, delay: 0.3 },
    { cx: 250, cy: 140, delay: 0.4 },
    { cx: 350, cy: 160, delay: 0.5 },
    { cx: 50, cy: 140, delay: 0.6 },
  ]

  const connections = [
    { x1: 100, y1: 80, x2: 200, y2: 50 },
    { x1: 200, y1: 50, x2: 300, y2: 90 },
    { x1: 100, y1: 80, x2: 150, y2: 150 },
    { x1: 200, y1: 50, x2: 250, y2: 140 },
    { x1: 300, y1: 90, x2: 350, y2: 160 },
    { x1: 150, y1: 150, x2: 250, y2: 140 },
    { x1: 50, y1: 140, x2: 100, y2: 80 },
    { x1: 50, y1: 140, x2: 150, y2: 150 },
    { x1: 250, y1: 140, x2: 350, y2: 160 },
  ]

  return (
    <svg viewBox="0 0 400 220" className="w-full h-auto">
      {/* Connections */}
      {connections.map((conn, i) => (
        <motion.line
          key={i}
          x1={conn.x1}
          y1={conn.y1}
          x2={conn.x2}
          y2={conn.y2}
          stroke="#333333"
          strokeWidth="1"
          initial={{ pathLength: 0, opacity: 0 }}
          whileInView={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 0.8, delay: i * 0.1 }}
          viewport={{ once: true }}
        />
      ))}

      {/* Data Flow Animation */}
      {connections.slice(0, 5).map((conn, i) => (
        <motion.circle
          key={`flow-${i}`}
          r="3"
          fill="#F0F0F0"
          initial={{ opacity: 0 }}
          animate={{
            opacity: [0, 1, 1, 0],
            cx: [conn.x1, conn.x2],
            cy: [conn.y1, conn.y2],
          }}
          transition={{
            duration: 2,
            delay: i * 0.5,
            repeat: Infinity,
            repeatDelay: 3,
          }}
        />
      ))}

      {/* Nodes */}
      {nodes.map((node, i) => (
        <motion.g key={i}>
          <motion.circle
            cx={node.cx}
            cy={node.cy}
            r="8"
            fill="transparent"
            stroke="#F0F0F0"
            strokeWidth="1"
            initial={{ scale: 0, opacity: 0 }}
            whileInView={{ scale: 1, opacity: 1 }}
            transition={{ duration: 0.5, delay: node.delay }}
            viewport={{ once: true }}
          />
          <motion.circle
            cx={node.cx}
            cy={node.cy}
            r="3"
            fill="#F0F0F0"
            initial={{ scale: 0, opacity: 0 }}
            whileInView={{ scale: 1, opacity: 1 }}
            transition={{ duration: 0.5, delay: node.delay + 0.2 }}
            viewport={{ once: true }}
          />
        </motion.g>
      ))}

      {/* Labels */}
      <motion.text
        x="50"
        y="175"
        fill="#333333"
        fontSize="8"
        fontFamily="monospace"
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        transition={{ delay: 1 }}
        viewport={{ once: true }}
      >
        ORIGIN
      </motion.text>
      <motion.text
        x="330"
        y="190"
        fill="#333333"
        fontSize="8"
        fontFamily="monospace"
        initial={{ opacity: 0 }}
        whileInView={{ opacity: 1 }}
        transition={{ delay: 1.2 }}
        viewport={{ once: true }}
      >
        DESTINATION
      </motion.text>
    </svg>
  )
}

export function Proctor() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true, margin: "-100px" })

  return (
    <section id="proctor" className="py-24 md:py-32 relative" ref={ref}>
      <Container>
        <motion.div
          variants={staggerContainer}
          initial="hidden"
          animate={isInView ? "visible" : "hidden"}
        >
          {/* Section Header */}
          <motion.div className="mb-16" variants={fadeInUp}>
            <div className="flex items-center gap-4 mb-4">
              <h2 className="text-3xl md:text-5xl font-sans font-bold tracking-tight">
                PROCTOR
              </h2>
              <span className="font-mono text-xs text-orthogonal-steel border border-orthogonal-steel px-2 py-1">
                v2.0
              </span>
            </div>
            <p className="font-mono text-sm md:text-base text-orthogonal-white/60 max-w-xl">
              Agente autónomo de logística y abastecimiento. Procesamiento cognitivo 
              para cadenas de suministro sin intervención humana.
            </p>
          </motion.div>

          {/* Content Grid */}
          <div className="grid md:grid-cols-2 gap-12 md:gap-16">
            {/* Network Visualization */}
            <motion.div
              className="border border-orthogonal-steel p-6 md:p-8"
              variants={fadeInUp}
            >
              <div className="font-mono text-xs text-orthogonal-steel mb-4">
                NETWORK TOPOLOGY
              </div>
              <NetworkGraph />
              <div className="mt-4 flex justify-between font-mono text-xs text-orthogonal-steel">
                <span>NODES: 7</span>
                <span>ACTIVE ROUTES: 9</span>
                <span>LATENCY: 0.003ms</span>
              </div>
            </motion.div>

            {/* Features */}
            <motion.div className="space-y-8" variants={fadeInUp}>
              {features.map((feature, index) => (
                <motion.div
                  key={feature.id}
                  className="group"
                  initial={{ opacity: 0, x: 20 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  transition={{ delay: index * 0.15 }}
                  viewport={{ once: true }}
                >
                  <div className="flex gap-4">
                    <span className="font-mono text-xs text-orthogonal-steel">
                      {feature.id}
                    </span>
                    <div>
                      <h3 className="font-sans font-semibold text-lg mb-2 group-hover:text-orthogonal-white/80 transition-colors">
                        {feature.title}
                      </h3>
                      <p className="font-mono text-sm text-orthogonal-white/50">
                        {feature.description}
                      </p>
                    </div>
                  </div>
                </motion.div>
              ))}

              <motion.div
                className="pt-4"
                initial={{ opacity: 0 }}
                whileInView={{ opacity: 1 }}
                transition={{ delay: 0.6 }}
                viewport={{ once: true }}
              >
                <Button variant="outline" size="md">
                  REQUEST ACCESS
                </Button>
              </motion.div>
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
