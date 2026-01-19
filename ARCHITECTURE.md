# ORTHOGONAL_WEB — Arquitectura Técnica

---

## 1. ESTRUCTURA DE CARPETAS

```
orthogonal-web/
│
├── app/                          # Next.js 14 App Router
│   ├── layout.tsx                # Layout raíz (fonts, metadata)
│   ├── page.tsx                  # Landing page principal
│   ├── globals.css               # Estilos globales + Tailwind
│   └── (sections)/               # Route groups (opcional)
│
├── components/
│   ├── ui/                       # Componentes atómicos
│   │   ├── Button.tsx
│   │   ├── Divider.tsx
│   │   ├── Input.tsx
│   │   ├── Card.tsx
│   │   └── TerminalText.tsx
│   │
│   ├── sections/                 # Secciones de la landing
│   │   ├── Hero.tsx
│   │   ├── Proctor.tsx
│   │   ├── Manifesto.tsx
│   │   └── Footer.tsx
│   │
│   └── layout/                   # Componentes de layout
│       ├── Header.tsx
│       ├── Container.tsx
│       └── Grid.tsx
│
├── lib/                          # Utilidades y helpers
│   ├── utils.ts                  # Funciones helper (cn, etc.)
│   ├── fonts.ts                  # Configuración de fuentes
│   └── animations.ts             # Variantes de Framer Motion
│
├── public/                       # Assets estáticos
│   ├── fonts/
│   └── images/
│
├── styles/                       # (Opcional) CSS adicional
│
├── tailwind.config.ts            # Configuración Tailwind
├── tsconfig.json                 # Configuración TypeScript
├── next.config.js                # Configuración Next.js
└── package.json
```

---

## 2. ESTRATEGIA DE COMPONENTES (ATOMIC DESIGN)

### Nivel 1: Átomos (`/components/ui/`)

Componentes primitivos sin lógica de negocio:

| Componente | Props | Descripción |
|------------|-------|-------------|
| `Button` | `variant`, `size`, `disabled` | Botón rectangular stark |
| `Divider` | `orientation`, `className` | Línea divisoria 1px |
| `Input` | `type`, `placeholder`, `error` | Campo de entrada CLI |
| `Card` | `bordered`, `className` | Contenedor con borde |
| `TerminalText` | `text`, `speed`, `cursor` | Texto con efecto typewriter |
| `GlitchText` | `text`, `intensity` | Texto con efecto glitch |

### Nivel 2: Moléculas (`/components/layout/`)

Composición de átomos:

| Componente | Composición | Descripción |
|------------|-------------|-------------|
| `Header` | Logo + Nav + Button | Navegación principal |
| `Container` | Wrapper | Contenedor con max-width |
| `Grid` | CSS Grid wrapper | Sistema de columnas |

### Nivel 3: Organismos (`/components/sections/`)

Secciones completas de la página:

| Sección | Contenido |
|---------|-----------|
| `Hero` | Título animado + Subtítulo + CTA |
| `Proctor` | Demo interactiva del producto |
| `Manifesto` | Texto filosófico a 2 columnas |
| `Footer` | Info estilo CLI |

---

## 3. RENDERING STRATEGY

### Server Components (Por Defecto)

```tsx
// app/page.tsx - Server Component
import { Hero } from '@/components/sections/Hero'
import { Proctor } from '@/components/sections/Proctor'
import { Manifesto } from '@/components/sections/Manifesto'
import { Footer } from '@/components/sections/Footer'

export default function Home() {
  return (
    <main>
      <Hero />
      <Proctor />
      <Manifesto />
      <Footer />
    </main>
  )
}
```

### Client Components (Solo cuando necesario)

Usar `'use client'` únicamente para:
- Componentes con interactividad (onClick, onChange)
- Componentes con animaciones Framer Motion
- Hooks de React (useState, useEffect)

```tsx
// components/ui/TerminalText.tsx
'use client'

import { motion } from 'framer-motion'
// ...
```

---

## 4. PERFORMANCE OPTIMIZATIONS

### 4.1 Fonts

```tsx
// lib/fonts.ts
import { Inter, JetBrains_Mono } from 'next/font/google'

export const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
})

export const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  variable: '--font-mono',
  display: 'swap',
})
```

### 4.2 Images

- Usar `next/image` para optimización automática
- Formatos: WebP/AVIF con fallback
- Lazy loading por defecto

### 4.3 Bundle Size

- Dynamic imports para componentes pesados
- Tree-shaking de Framer Motion (importar solo lo necesario)

```tsx
// ✓ Correcto
import { motion } from 'framer-motion'

// ✗ Evitar
import * as framerMotion from 'framer-motion'
```

---

## 5. ESTADO Y DATA FETCHING

### Estado Local
- `useState` para UI state simple
- Sin estado global complejo (landing page estática)

### Data
- Contenido hardcodeado o desde constantes
- Sin CMS en fase inicial
- Preparado para futura integración con Sanity/Contentful

```tsx
// lib/content.ts
export const MANIFESTO_CONTENT = {
  title: "ELIMINACIÓN DEL ERROR HUMANO",
  paragraphs: [...]
}
```

---

## 6. CONFIGURACIÓN TAILWIND

```ts
// tailwind.config.ts
import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './app/**/*.{ts,tsx}',
    './components/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        orthogonal: {
          black: '#050505',
          white: '#F0F0F0',
          steel: '#333333',
          dim: '#1A1A1A',
          error: '#FF3333',
        },
      },
      fontFamily: {
        sans: ['var(--font-inter)'],
        mono: ['var(--font-mono)'],
      },
      borderRadius: {
        none: '0',
      },
    },
  },
  plugins: [],
}

export default config
```

---

## 7. CONVENCIONES DE CÓDIGO

### Nomenclatura

| Tipo | Convención | Ejemplo |
|------|------------|---------|
| Componentes | PascalCase | `TerminalText.tsx` |
| Hooks | camelCase con "use" | `useTypewriter.ts` |
| Utilidades | camelCase | `formatDate.ts` |
| Constantes | UPPER_SNAKE | `MAX_SPEED` |
| CSS Classes | kebab-case | `hero-section` |

### Imports

```tsx
// 1. React/Next
import { useState } from 'react'
import Image from 'next/image'

// 2. Third-party
import { motion } from 'framer-motion'

// 3. Internal - absolute
import { Button } from '@/components/ui/Button'
import { cn } from '@/lib/utils'

// 4. Types
import type { ButtonProps } from '@/types'
```

### TypeScript

- Strict mode activado
- Props tipadas con `interface`
- Evitar `any`

```tsx
interface HeroProps {
  title: string
  subtitle?: string
}

export function Hero({ title, subtitle }: HeroProps) {
  // ...
}
```

---

## 8. TESTING (FUTURO)

Preparado para:
- **Unit**: Vitest + React Testing Library
- **E2E**: Playwright
- **Visual**: Chromatic (Storybook)

---

## 9. CI/CD

```yaml
# .github/workflows/deploy.yml (futuro)
- Lint check
- Type check
- Build
- Deploy to Vercel
```
