'use client'

import { cn } from "@/lib/utils"
import { motion } from "framer-motion"
import { lineReveal } from "@/lib/animations"

interface DividerProps {
  className?: string
  animated?: boolean
}

export function Divider({ className, animated = false }: DividerProps) {
  if (animated) {
    return (
      <motion.div
        className={cn("h-px bg-orthogonal-steel origin-left", className)}
        variants={lineReveal}
        initial="hidden"
        whileInView="visible"
        viewport={{ once: true }}
      />
    )
  }

  return (
    <div className={cn("h-px bg-orthogonal-steel", className)} />
  )
}
