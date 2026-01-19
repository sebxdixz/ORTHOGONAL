'use client'

import { cn } from "@/lib/utils"
import { motion, HTMLMotionProps } from "framer-motion"
import { forwardRef } from "react"

interface ButtonProps extends HTMLMotionProps<"button"> {
  variant?: "default" | "outline" | "ghost"
  size?: "sm" | "md" | "lg"
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", size = "md", children, ...props }, ref) => {
    const baseStyles = "relative font-mono uppercase tracking-widest border transition-all duration-150 disabled:opacity-30 disabled:cursor-not-allowed"
    
    const variants = {
      default: "bg-orthogonal-white text-orthogonal-black border-orthogonal-white hover:bg-transparent hover:text-orthogonal-white",
      outline: "bg-transparent text-orthogonal-white border-orthogonal-white hover:bg-orthogonal-white hover:text-orthogonal-black",
      ghost: "bg-transparent text-orthogonal-white border-transparent hover:border-orthogonal-steel",
    }
    
    const sizes = {
      sm: "px-4 py-2 text-xs",
      md: "px-6 py-3 text-sm",
      lg: "px-8 py-4 text-base",
    }

    return (
      <motion.button
        ref={ref}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        {...props}
      >
        {children}
      </motion.button>
    )
  }
)

Button.displayName = "Button"

export { Button }
