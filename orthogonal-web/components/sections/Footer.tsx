'use client'

import { motion, useInView } from "framer-motion"
import { useRef, useState, useEffect } from "react"
import { Container, Divider } from "@/components/ui"

function getCurrentTimestamp() {
  const now = new Date()
  return now.toISOString().replace('T', ' ').slice(0, 19) + ' UTC'
}

export function Footer() {
  const ref = useRef(null)
  const isInView = useInView(ref, { once: true })
  const [timestamp, setTimestamp] = useState('')

  useEffect(() => {
    setTimestamp(getCurrentTimestamp())
    const interval = setInterval(() => {
      setTimestamp(getCurrentTimestamp())
    }, 1000)
    return () => clearInterval(interval)
  }, [])

  const cliLines = [
    { prefix: ">", text: "ORTHOGONAL SYSTEMS v2.0.1", delay: 0 },
    { prefix: ">", text: "LOCATION: 34.0522° N, 118.2437° W", delay: 0.1 },
    { prefix: ">", text: "CONTACT: ops@orthogonal.io", delay: 0.2 },
    { prefix: ">", text: `TIMESTAMP: ${timestamp}`, delay: 0.3 },
  ]

  return (
    <footer id="contact" className="py-16 md:py-24" ref={ref}>
      <Divider className="mb-16" />
      
      <Container>
        <div className="grid md:grid-cols-2 gap-12">
          {/* CLI Style Info */}
          <div className="font-mono text-sm space-y-2">
            {cliLines.map((line, index) => (
              <motion.div
                key={index}
                className="flex items-start gap-2"
                initial={{ opacity: 0, x: -20 }}
                animate={isInView ? { opacity: 1, x: 0 } : {}}
                transition={{ delay: line.delay, duration: 0.4 }}
              >
                <span className="text-orthogonal-steel">{line.prefix}</span>
                <span className="text-orthogonal-white/70">{line.text}</span>
              </motion.div>
            ))}

            {/* Status Indicator */}
            <motion.div
              className="flex items-center gap-2 pt-4"
              initial={{ opacity: 0 }}
              animate={isInView ? { opacity: 1 } : {}}
              transition={{ delay: 0.5 }}
            >
              <span className="text-orthogonal-steel">&gt;</span>
              <span className="text-orthogonal-white/70">STATUS:</span>
              <span className="text-orthogonal-success">OPERATIONAL</span>
              <motion.span
                className="w-2 h-2 rounded-full bg-orthogonal-success"
                animate={{ opacity: [1, 0.3, 1] }}
                transition={{ duration: 2, repeat: Infinity }}
              />
            </motion.div>
          </div>

          {/* Links & Info */}
          <div className="flex flex-col md:items-end justify-between">
            <motion.div
              className="space-y-4"
              initial={{ opacity: 0, y: 20 }}
              animate={isInView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: 0.3 }}
            >
              <div className="font-mono text-xs text-orthogonal-steel space-y-2">
                <a 
                  href="mailto:ops@orthogonal.io" 
                  className="block hover:text-orthogonal-white transition-colors"
                >
                  [EMAIL] ops@orthogonal.io
                </a>
                <a 
                  href="#" 
                  className="block hover:text-orthogonal-white transition-colors"
                >
                  [LINKEDIN] /orthogonal-systems
                </a>
                <a 
                  href="#" 
                  className="block hover:text-orthogonal-white transition-colors"
                >
                  [GITHUB] /orthogonal
                </a>
              </div>
            </motion.div>

            <motion.div
              className="mt-8 md:mt-0"
              initial={{ opacity: 0 }}
              animate={isInView ? { opacity: 1 } : {}}
              transition={{ delay: 0.6 }}
            >
              <p className="font-mono text-xs text-orthogonal-steel">
                © {new Date().getFullYear()} ORTHOGONAL SYSTEMS
              </p>
              <p className="font-mono text-xs text-orthogonal-steel/50 mt-1">
                ALL SYSTEMS NOMINAL
              </p>
            </motion.div>
          </div>
        </div>

        {/* Bottom ASCII Art Style */}
        <motion.div
          className="mt-16 pt-8 border-t border-orthogonal-steel"
          initial={{ opacity: 0 }}
          animate={isInView ? { opacity: 1 } : {}}
          transition={{ delay: 0.8 }}
        >
          <pre className="font-mono text-xs text-orthogonal-steel/30 text-center overflow-hidden">
{`╔═══════════════════════════════════════════════════════════════════╗
║                     NON-HUMAN OPERATIONS                          ║
╚═══════════════════════════════════════════════════════════════════╝`}
          </pre>
        </motion.div>
      </Container>
    </footer>
  )
}
