# ORTHOGONAL_WEB

> **"Non-Human Operations"**

Landing page oficial de ORTHOGONAL — Firma de Ingeniería de Automatización Cognitiva.

---

## Stack Tecnológico

| Tecnología | Versión | Propósito |
|------------|---------|-----------|
| Next.js | 14.x | Framework React (App Router) |
| TypeScript | 5.x | Tipado estático |
| Tailwind CSS | 3.x | Sistema de estilos utility-first |
| Framer Motion | 10.x | Animaciones declarativas |

---

## Producto Destacado

**PROCTOR** — Agente de Logística y Abastecimiento  
Sistema autónomo de optimización de cadenas de suministro mediante inteligencia artificial.

---

## Instalación

```bash
# Clonar repositorio
git clone https://github.com/orthogonal/orthogonal-web.git
cd orthogonal-web

# Instalar dependencias
npm install

# Ejecutar en desarrollo
npm run dev

# Build de producción
npm run build
```

---

## Variables de Entorno

Crear archivo `.env.local` en la raíz:

```env
NEXT_PUBLIC_SITE_URL=http://localhost:3000
```

---

## Deploy (Vercel)

### Opción 1: CLI
```bash
# Instalar Vercel CLI
npm i -g vercel

# Deploy
vercel --prod
```

### Opción 2: GitHub Integration
1. Conectar repositorio en [vercel.com](https://vercel.com)
2. Configurar branch `main` para producción
3. Deploy automático en cada push

---

## Estructura del Proyecto

```
orthogonal-web/
├── app/
│   ├── layout.tsx
│   ├── page.tsx
│   └── globals.css
├── components/
│   └── ui/
├── lib/
├── public/
├── tailwind.config.ts
└── package.json
```

---

## Scripts Disponibles

| Comando | Descripción |
|---------|-------------|
| `npm run dev` | Servidor de desarrollo (localhost:3000) |
| `npm run build` | Build de producción |
| `npm run start` | Iniciar build de producción |
| `npm run lint` | Ejecutar ESLint |

---

## Licencia

Propietario © ORTHOGONAL 2026. Todos los derechos reservados.
