# ORTHOGONAL_WEB — Backlog de Desarrollo

> Ejecutar en orden secuencial. Marcar [x] al completar.

---

## FASE 0: DOCUMENTACIÓN ✓

- [x] Crear README.md
- [x] Crear ESTETICA.md (Design System)
- [x] Crear ARCHITECTURE.md
- [x] Crear BACKLOG.md

---

## FASE 1: CONFIGURACIÓN INICIAL ✓

- [x] **1.1** Inicializar proyecto Next.js 14 con TypeScript
  ```bash
  npx create-next-app@latest orthogonal-web --typescript --tailwind --eslint --app --src-dir=false
  ```

- [x] **1.2** Instalar dependencias adicionales
  ```bash
  npm install framer-motion clsx tailwind-merge
  ```

- [x] **1.3** Configurar fuentes (Inter + JetBrains Mono)
  - Crear `/lib/fonts.ts`
  - Aplicar en `layout.tsx`

- [x] **1.4** Configurar Tailwind con Design System
  - Colores ORTHOGONAL en `globals.css` (@theme)
  - Configurar font families
  - Definir espaciados custom

- [x] **1.5** Crear estilos globales base
  - Variables CSS en @theme
  - Animaciones (blink, glitch, scanline)
  - Clases utilitarias (grid-pattern, cursor-blink)

---

## FASE 2: COMPONENTES UI (ÁTOMOS) ✓

- [x] **2.1** Crear componente `Button`
  - Variantes: `default`, `outline`, `ghost`
  - Estados: hover, active, disabled
  - Sin border-radius

- [x] **2.2** Crear componente `Divider`
  - Línea horizontal 1px animada
  - Color: steel (#333333)

- [x] **2.3** Crear componente `Container`
  - Max-width responsive (narrow, default, wide)
  - Padding responsive

- [x] **2.4** Crear componente `TerminalText`
  - Efecto typewriter carácter por carácter
  - Cursor parpadeante
  - Configurable: velocidad, delay inicial, onComplete

- [x] **2.5** Crear utilidad `cn()` para clases
  - Merge de clases con clsx + tailwind-merge

- [x] **2.6** Crear componente `GlitchText`
  - Efecto glitch en hover

---

## FASE 3: LAYOUT BASE ✓

- [x] **3.1** Crear `Header`
  - Logo "ORTHOGONAL" (texto) con glitch hover
  - Navegación: PROCTOR | MANIFESTO | CONTACT
  - Línea divisoria inferior animada
  - Animación de entrada desde arriba

- [x] **3.2** Configurar `layout.tsx` raíz
  - Metadata SEO completa (Open Graph)
  - Fuentes Inter + JetBrains Mono aplicadas
  - Estructura HTML base con clases Tailwind

---

## FASE 4: HERO SECTION ✓

- [x] **4.1** Estructura del Hero
  - Altura: 100vh
  - Centrado vertical con Flexbox

- [x] **4.2** Título principal animado
  - Texto: "NON-HUMAN OPERATIONS"
  - Efecto typewriter con cursor parpadeante
  - Tipografía: Inter Bold, tracking tight

- [x] **4.3** Subtítulo
  - Texto: "COGNITIVE AUTOMATION ENGINEERING"
  - Font: JetBrains Mono
  - Aparición secuencial después del título

- [x] **4.4** CTA Button
  - Texto: "INITIALIZE PROTOCOL"
  - Animación de entrada con Framer Motion

- [x] **4.5** Elementos decorativos
  - Grid pattern de fondo (líneas 50px)
  - Coordenadas en esquinas (34.0522° N, 118.2437° W)
  - Indicador de scroll animado

---

## FASE 5: SECTION PROCTOR ✓

- [x] **5.1** Título de sección
  - "PROCTOR" con badge "v2.0" estilo terminal
  - Descripción en español

- [x] **5.2** Demo visual interactiva
  - SVG con grafo de 7 nodos y 9 conexiones
  - Animación de datos fluyendo entre nodos
  - Labels: ORIGIN, DESTINATION
  - Stats: NODES, ACTIVE ROUTES, LATENCY

- [x] **5.3** Lista de capacidades
  - AUTONOMOUS PROCUREMENT
  - PREDICTIVE LOGISTICS
  - ZERO-LATENCY DECISIONS
  - Numeración estilo terminal (01, 02, 03)

- [x] **5.4** CTA secundario
  - Botón "REQUEST ACCESS"

---

## FASE 6: SECTION MANIFESTO ✓

- [x] **6.1** Estructura a dos columnas
  - Desktop: 50/50 split con gap 24
  - Mobile: stack vertical
  - Columna izquierda sticky

- [x] **6.2** Columna izquierda
  - Label: "003 / MANIFESTO"
  - Título: "THE ELIMINATION OF HUMAN ERROR"
  - Subtítulo: "A declaration of operational perfection"
  - Stats: 99.97% | 0.003ms | 0 HUMAN ERRORS

- [x] **6.3** Columna derecha
  - 3 párrafos de texto en español
  - Tipografía JetBrains Mono
  - Animaciones de entrada escalonadas

- [x] **6.4** Cita destacada
  - Bloque con borde izquierdo 2px blanco
  - Quote del manifesto + autor

---

## FASE 7: FOOTER ✓

- [x] **7.1** Estilo CLI (Command Line Interface)
  - Prompt style: `> ORTHOGONAL SYSTEMS v2.0.1`
  - Comandos con prefijo `>`

- [x] **7.2** Información de contacto
  - Email: `ops@orthogonal.io`
  - Coordenadas: 34.0522° N, 118.2437° W
  - Links: EMAIL, LINKEDIN, GITHUB

- [x] **7.3** Status indicator
  - "STATUS: OPERATIONAL" con punto verde animado
  - Timestamp en tiempo real (actualiza cada segundo)

- [x] **7.4** Copyright y ASCII art
  - Año dinámico (2026)
  - "ALL SYSTEMS NOMINAL"
  - ASCII box art decorativo

---

## FASE 7.5: PRODUCT SUITE UPDATE (ARBITER) [P0]

> Actualización de la Landing para incluir ARBITER como segundo producto.

- [ ] **7.5.1** Actualizar Hero Section
  - Nuevo tagline: "AUTONOMOUS OPERATIONAL INTEGRITY"
  - Nuevo subtítulo: "Deploy Non-Human Agents for Finance & Retail Operations"

- [ ] **7.5.2** Agregar colores ARBITER al Design System
  - `--color-orthogonal-amber`: #FF9500 (Warning/Retail)
  - `--color-orthogonal-amber-dim`: #CC7700
  - Mantener PROCTOR en Azul Acero/Gris

- [ ] **7.5.3** Crear sección `ProductShowcase`
  - Grid 2 columnas con tarjetas de alta densidad
  - **PROCTOR (The Auditor)**: 3-Way Match, Finance, Azul/Gris
  - **ARBITER (The Judge)**: Price Integrity, Retail, Amber/Naranja
  - Cada tarjeta con: Icono, Headline, Value Prop, Visual Key, Target

- [ ] **7.5.4** Crear sección `ComparisonTable` (Why Agents?)
  - Tabla comparativa: Humanos vs RPA vs ORTHOGONAL
  - Métricas: Error Rate, Latencia, Costo
  - Estética terminal/CLI

- [ ] **7.5.5** Actualizar navegación Header
  - Agregar: PRODUCTS (con dropdown o scroll a ProductShowcase)

- [ ] **7.5.6** Integrar nuevas secciones en page.tsx
  - Orden: Hero → ProductShowcase → ComparisonTable → Manifesto → Footer

---

## FASE 8: ANIMACIONES Y POLISH

- [ ] **8.1** Scroll animations
  - Fade in de secciones con Framer Motion
  - Stagger en listas

- [ ] **8.2** Hover effects
  - Glitch sutil en elementos interactivos
  - Inversión de colores en botones

- [ ] **8.3** Loading state (opcional)
  - Pantalla de "INITIALIZING..." al cargar

- [ ] **8.4** Responsive final
  - Testing en mobile, tablet, desktop
  - Ajustes de tipografía

---

## FASE 9: OPTIMIZACIÓN Y DEPLOY

- [ ] **9.1** Performance audit
  - Lighthouse score > 90
  - Core Web Vitals

- [ ] **9.2** SEO
  - Meta tags completos
  - Open Graph images
  - Structured data

- [ ] **9.3** Deploy a Vercel
  - Configurar dominio (si aplica)
  - Variables de entorno

- [ ] **9.4** Testing final
  - Cross-browser
  - Verificar animaciones

---

## NOTAS TÉCNICAS

### Prioridades
1. **P0**: Hero funcional con animación
2. **P1**: Navegación + Footer
3. **P2**: Secciones de contenido
4. **P3**: Polish y animaciones secundarias

### Dependencias Críticas
- Framer Motion para animaciones
- next/font para tipografía optimizada
- Tailwind para estilos

### Riesgos
- Performance de animaciones en móvil
- Compatibilidad del efecto glitch en Safari

---

## FASE 10: MODEL SERVING LAYER ✓

> Implementación de Model Cascading Strategy para optimización de costos LLM.

- [x] **10.1** Crear `app/core/llm_factory.py`
  - ModelRouter con routing inteligente por agente+tarea
  - Clientes: AnthropicClient, OpenAIClient, GroqClient, NativeClient
  - Model Registry con costos y capacidades
  - Fallback chain automático

- [x] **10.2** Implementar `app/core/semantic_cache.py`
  - Cache PostgreSQL para respuestas LLM
  - Normalización de queries (A vs B == B vs A)
  - TTL configurable (default 30 días)
  - Hit rate tracking

- [x] **10.3** Crear `app/services/arbiter/math_engine.py`
  - 🚫 NO LLM - Python puro con Decimal
  - Validación de márgenes, descuentos, totales
  - Detección de discrepancias con severidad
  - Recálculo de totales

- [x] **10.4** Crear `app/services/arbiter/fuzzy_matcher.py`
  - Matching semántico vía Groq LLaMA 70B
  - Quick match determinístico antes de LLM
  - Integración con SemanticCache

- [x] **10.5** Crear `src/tools/vision_ocr.py`
  - OCR con Claude 3.5 Sonnet exclusivamente
  - Soporte PDF e imágenes
  - JSON estructurado de facturas

- [x] **10.6** Crear `src/tools/extraction_llm.py`
  - Extracción JSON con GPT-4o-mini
  - Normalización de vendors
  - Clasificación de discrepancias

- [x] **10.7** Documentar en `docs/ARCHITECTURE_MODELS.md`
  - Diagrama de routing
  - Cost analysis por transacción
  - Configuración de API keys

---

## FASE 11: INTEGRACIÓN COMPLETA (Pendiente)

- [ ] **11.1** Actualizar nodo `ocr_node` de PROCTOR
  - Cambiar MockOCRProcessor → VisionOCRProcessor
  - Agregar cost tracking

- [ ] **11.2** Actualizar nodo `reasoning_node` de PROCTOR
  - Usar ExtractionLLM para clasificación
  - Integrar ArbiterMathEngine para validación numérica

- [ ] **11.3** Tests de integración del Model Router
  - Test routing por agente/tarea
  - Test fallback chain
  - Test semantic cache hit/miss

- [ ] **11.4** Configurar métricas de monitoreo
  - Costo por factura
  - Latencia por modelo
  - Cache hit rate

- [ ] **11.5** Actualizar `requirements.txt`
  - anthropic>=0.18.0
  - openai>=1.12.0
  - groq>=0.4.0

---

*Última actualización: 2026-01-19*
