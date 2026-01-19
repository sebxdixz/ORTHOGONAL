# ORTHOGONAL — Design System

> Estética: **STARK ENGINEERING**  
> Sensación: Terminal técnica / Blueprint industrial

---

## 1. PALETA DE COLORES

### Colores Base

| Token | Hex | Uso |
|-------|-----|-----|
| `--bg-primary` | `#050505` | Fondo principal (negro absoluto) |
| `--fg-primary` | `#F0F0F0` | Texto principal (blanco técnico) |
| `--accent-steel` | `#333333` | Bordes, divisores, elementos secundarios |
| `--accent-dim` | `#1A1A1A` | Fondos de tarjetas, hover states |
| `--error-terminal` | `#FF3333` | Alertas, errores, estados críticos |
| `--success-sys` | `#00FF66` | Confirmaciones (opcional, uso mínimo) |

### Aplicación en Tailwind

```js
colors: {
  orthogonal: {
    black: '#050505',
    white: '#F0F0F0',
    steel: '#333333',
    dim: '#1A1A1A',
    error: '#FF3333',
    success: '#00FF66',
  }
}
```

---

## 2. TIPOGRAFÍA

### Jerarquía Tipográfica

| Elemento | Font Family | Weight | Tracking | Uso |
|----------|-------------|--------|----------|-----|
| H1 | Inter | 700 (Bold) | -0.05em | Títulos principales |
| H2 | Inter | 600 (Semibold) | -0.03em | Secciones |
| H3 | Inter | 500 (Medium) | -0.02em | Subsecciones |
| Body | JetBrains Mono | 400 (Regular) | 0 | Texto general |
| Data | Roboto Mono | 400 (Regular) | 0.02em | Números, códigos, logs |
| Label | JetBrains Mono | 500 (Medium) | 0.1em | Etiquetas UI |

### Tamaños Base

```css
--text-xs: 0.75rem;    /* 12px - Labels */
--text-sm: 0.875rem;   /* 14px - Body small */
--text-base: 1rem;     /* 16px - Body */
--text-lg: 1.125rem;   /* 18px - Body large */
--text-xl: 1.25rem;    /* 20px - H3 */
--text-2xl: 1.5rem;    /* 24px - H2 */
--text-4xl: 2.25rem;   /* 36px - H1 mobile */
--text-6xl: 3.75rem;   /* 60px - H1 desktop */
--text-8xl: 6rem;      /* 96px - Hero display */
```

---

## 3. COMPONENTES UI

### 3.1 Botones

```
┌─────────────────────────────┐
│  INICIAR PROTOCOLO          │  ← Sin border-radius
└─────────────────────────────┘
```

**Especificaciones:**
- `border-radius: 0` (rectangular absoluto)
- `border: 1px solid #F0F0F0`
- `padding: 12px 24px`
- `font-family: JetBrains Mono`
- `text-transform: uppercase`
- `letter-spacing: 0.1em`

**Estados:**
- Default: `bg-transparent`, `border-white`, `text-white`
- Hover: `bg-white`, `text-black` (inversión)
- Active: `opacity: 0.8`
- Disabled: `opacity: 0.3`, `cursor: not-allowed`

### 3.2 Divisores

```
────────────────────────────────────────
```

- `height: 1px`
- `background: #333333`
- Sin gradientes, sin blur

### 3.3 Tarjetas / Contenedores

```
┌──────────────────────────────────────┐
│                                      │
│  [ CONTENIDO ]                       │
│                                      │
└──────────────────────────────────────┘
```

- `border: 1px solid #333333`
- `background: #0A0A0A` o `transparent`
- `padding: 24px` o `32px`
- Sin sombras (box-shadow: none)

### 3.4 Inputs

```
┌──────────────────────────────────────┐
│ email@orthogonal.io                  │
└──────────────────────────────────────┘
```

- `border: 1px solid #333333`
- `border-radius: 0`
- Focus: `border-color: #F0F0F0`
- `font-family: JetBrains Mono`

---

## 4. EFECTOS Y ANIMACIONES

### 4.1 Efecto de Revelado Mecánico (Hero)

Texto que aparece carácter por carácter, simulando una terminal:

```
N O N - H U M A N _ O P E R A T I O N S
▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░░░░
```

- Velocidad: 30-50ms por carácter
- Cursor parpadeante: `█` con `animation: blink 1s step-end infinite`

### 4.2 Efecto Glitch (Opcional)

Distorsión sutil en hover sobre elementos importantes:

```css
@keyframes glitch {
  0%, 100% { transform: translate(0); }
  20% { transform: translate(-2px, 2px); }
  40% { transform: translate(2px, -2px); }
  60% { transform: translate(-1px, -1px); }
  80% { transform: translate(1px, 1px); }
}
```

- Duración: 200ms
- Trigger: hover
- Uso: Solo en elementos interactivos principales

### 4.3 Transiciones Base

- `transition-duration: 150ms`
- `transition-timing-function: cubic-bezier(0.4, 0, 0.2, 1)`
- Sin ease-in-out suaves (movimientos más "mecánicos")

---

## 5. GRID Y ESPACIADO

### Sistema de Espaciado

```
4px  → space-1  (micro)
8px  → space-2  (tight)
16px → space-4  (base)
24px → space-6  (comfortable)
32px → space-8  (section)
48px → space-12 (block)
64px → space-16 (major)
96px → space-24 (hero)
```

### Grid Principal

- Container max-width: `1280px`
- Padding lateral: `24px` (mobile) / `48px` (desktop)
- Grid: `12 columnas` con `gap: 24px`

---

## 6. ICONOGRAFÍA

- Estilo: **Línea fina** (stroke-width: 1-1.5px)
- Color: Monocromático (`#F0F0F0`)
- Tamaños: `16px`, `20px`, `24px`, `32px`
- Fuente recomendada: Lucide Icons o diseño custom SVG

---

## 7. REGLAS ABSOLUTAS

| ✓ HACER | ✗ NO HACER |
|---------|------------|
| Bordes de 1px sólido | Sombras difusas (box-shadow blur) |
| Esquinas rectangulares (radius: 0) | Border-radius suaves |
| Colores planos | Gradientes o transparencias |
| Animaciones step/linear | Ease-in-out orgánicos |
| Tipografía monospace para datos | Sans-serif genéricas |
| Alto contraste B/N | Grises intermedios sin propósito |

---

## 8. EJEMPLOS VISUALES

### Header Navigation
```
ORTHOGONAL                    [PROCTOR]  [MANIFESTO]  [CONTACT]
──────────────────────────────────────────────────────────────────
```

### Footer CLI Style
```
──────────────────────────────────────────────────────────────────
> ORTHOGONAL SYSTEMS v2.0.1
> LOCATION: 34.0522° N, 118.2437° W
> CONTACT: ops@orthogonal.io
> STATUS: OPERATIONAL ●
──────────────────────────────────────────────────────────────────
```
