# ORTHOGONAL — Guía de Despliegue

> **"Write Once, Run Anywhere"**  
> El entregable final NO es código fuente, es una **Imagen Docker**.

---

## Tabla de Contenidos

1. [Requisitos Previos](#requisitos-previos)
2. [Local Quickstart](#1-local-quickstart)
3. [On-Premise Delivery](#2-on-premise-delivery)
4. [Cloud Deploy (Railway)](#3-cloud-deploy-railway)
5. [Variables de Entorno](#variables-de-entorno)
6. [Troubleshooting](#troubleshooting)

---

## Requisitos Previos

| Herramienta | Versión Mínima | Verificar |
|-------------|----------------|-----------|
| Docker | 24.0+ | `docker --version` |
| Docker Compose | 2.20+ | `docker compose version` |
| Git | 2.40+ | `git --version` |

---

## 1. Local Quickstart

### Paso 1: Clonar el repositorio

```bash
git clone https://github.com/orthogonal-systems/orthogonal.git
cd orthogonal
```

### Paso 2: Configurar variables de entorno

```bash
cp .env.example .env
```

Editar `.env` con tus API keys:

```env
# Mínimo requerido para desarrollo
DEEPSEEK_API_KEY=sk-your-deepseek-key
OPENAI_API_KEY=sk-your-openai-key
POSTGRES_PASSWORD=your_secure_password
```

### Paso 3: Levantar todo el ecosistema

```bash
docker compose up -d
```

### Paso 4: Verificar servicios

```bash
# Ver estado de todos los servicios
docker compose ps

# Ver logs en tiempo real
docker compose logs -f

# Verificar health de la API
curl http://localhost:8000/v1/health
```

### Acceso a servicios

| Servicio | URL | Descripción |
|----------|-----|-------------|
| **Web** | http://localhost:3000 | Frontend Next.js |
| **API** | http://localhost:8000 | Backend FastAPI |
| **API Docs** | http://localhost:8000/docs | Swagger UI |
| **Database** | localhost:5432 | PostgreSQL |
| **Redis** | localhost:6379 | Cache |

### Comandos útiles

```bash
# Detener todos los servicios
docker compose down

# Detener y eliminar volúmenes (⚠️ borra datos)
docker compose down -v

# Reconstruir imágenes
docker compose build --no-cache

# Ver logs de un servicio específico
docker compose logs -f orthogonal-api

# Ejecutar migraciones
docker compose exec orthogonal-api python -m app.db.migrate
```

---

## 2. On-Premise Delivery

Para servidores **sin acceso a internet**, seguir este proceso de "Docker Air-Gap".

### En la máquina de desarrollo (con internet)

#### Paso 1: Construir las imágenes

```bash
cd orthogonal
docker compose build
```

#### Paso 2: Etiquetar las imágenes

```bash
docker tag orthogonal-orthogonal-api:latest orthogonal/api:v1.0.0
docker tag orthogonal-orthogonal-web:latest orthogonal/web:v1.0.0
```

#### Paso 3: Exportar imágenes a archivos .tar

```bash
# Crear directorio de entrega
mkdir -p delivery/images

# Exportar imágenes de la aplicación
docker save orthogonal/api:v1.0.0 | gzip > delivery/images/orthogonal-api-v1.0.0.tar.gz
docker save orthogonal/web:v1.0.0 | gzip > delivery/images/orthogonal-web-v1.0.0.tar.gz

# Exportar imágenes base (dependencias)
docker save postgres:16-alpine | gzip > delivery/images/postgres-16-alpine.tar.gz
docker save redis:7-alpine | gzip > delivery/images/redis-7-alpine.tar.gz
```

#### Paso 4: Preparar paquete de entrega

```bash
# Copiar archivos de configuración
cp docker-compose.yml delivery/
cp .env.example delivery/.env.example

# Crear script de instalación
cat > delivery/install.sh << 'EOF'
#!/bin/bash
set -e

echo "=== ORTHOGONAL On-Premise Installation ==="

# Cargar imágenes
echo "[1/4] Cargando imágenes Docker..."
for img in images/*.tar.gz; do
    echo "  Loading: $img"
    gunzip -c "$img" | docker load
done

# Retaggear para compose
echo "[2/4] Configurando tags..."
docker tag orthogonal/api:v1.0.0 orthogonal-orthogonal-api:latest
docker tag orthogonal/web:v1.0.0 orthogonal-orthogonal-web:latest

# Configurar environment
echo "[3/4] Configurando environment..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "  ⚠️  Edita .env con tus credenciales antes de continuar"
    exit 1
fi

# Levantar servicios
echo "[4/4] Iniciando servicios..."
docker compose up -d

echo "=== Instalación completada ==="
echo "Web:  http://localhost:3000"
echo "API:  http://localhost:8000"
EOF

chmod +x delivery/install.sh

# Crear archivo de verificación
echo "v1.0.0 - $(date -Iseconds)" > delivery/VERSION
```

#### Paso 5: Transferir al servidor on-premise

```bash
# Comprimir paquete completo
tar -czvf orthogonal-delivery-v1.0.0.tar.gz delivery/

# Transferir via SCP, USB, o medio físico
scp orthogonal-delivery-v1.0.0.tar.gz user@server:/opt/
```

### En el servidor on-premise (sin internet)

```bash
# Extraer paquete
cd /opt
tar -xzvf orthogonal-delivery-v1.0.0.tar.gz
cd delivery

# Configurar credenciales
cp .env.example .env
nano .env  # Editar con credenciales de producción

# Instalar
./install.sh
```

---

## 3. Cloud Deploy (Railway)

### Opción A: Monorepo (Recomendado)

Railway detecta automáticamente los `railway.json` en cada subcarpeta.

#### Paso 1: Conectar repositorio

1. Ir a [railway.app](https://railway.app)
2. "New Project" → "Deploy from GitHub repo"
3. Seleccionar `orthogonal-systems/orthogonal`

#### Paso 2: Configurar servicios

Railway creará automáticamente los servicios basándose en la estructura:

```
orthogonal/
├── proctor-core/     → Service: orthogonal-api
│   └── railway.json
├── orthogonal-web/   → Service: orthogonal-web
│   └── railway.json
└── railway.json      → (Config raíz)
```

#### Paso 3: Agregar PostgreSQL

1. En el proyecto Railway, click "New"
2. Seleccionar "Database" → "PostgreSQL"
3. Railway generará automáticamente `DATABASE_URL`

#### Paso 4: Agregar Redis

1. Click "New" → "Database" → "Redis"
2. Railway generará `REDIS_URL`

#### Paso 5: Configurar variables de entorno

En el panel de Railway, ir a cada servicio y configurar:

**orthogonal-api:**
```
DATABASE_URL         → (auto-linked desde PostgreSQL)
REDIS_URL           → (auto-linked desde Redis)
DEEPSEEK_API_KEY    → sk-xxx
MISTRAL_API_KEY     → xxx
GOOGLE_API_KEY      → xxx
OPENAI_API_KEY      → sk-xxx
ADMIN_API_KEY       → pk_admin_xxx
ENCRYPTION_KEY      → xxx
PROCTOR_ENV         → production
```

**orthogonal-web:**
```
NEXT_PUBLIC_API_URL → https://orthogonal-api-production.up.railway.app
```

#### Paso 6: Configurar dominios

1. En cada servicio, ir a "Settings" → "Networking"
2. Generar dominio público o conectar dominio custom

### Opción B: Servicios separados

Si prefieres deployar cada servicio por separado:

```bash
# Backend
cd proctor-core
railway link
railway up

# Frontend
cd ../orthogonal-web
railway link
railway up
```

---

## Variables de Entorno

### Críticas (Requeridas)

| Variable | Descripción | Ejemplo |
|----------|-------------|---------|
| `DATABASE_URL` | Connection string PostgreSQL | `postgresql+asyncpg://user:pass@host:5432/db` |
| `REDIS_URL` | Connection string Redis | `redis://host:6379/0` |
| `DEEPSEEK_API_KEY` | API key de DeepSeek | `sk-xxx` |
| `ADMIN_API_KEY` | Key para endpoints admin | `pk_admin_xxx` |
| `ENCRYPTION_KEY` | Fernet key para encriptación | (base64 string) |

### Opcionales

| Variable | Default | Descripción |
|----------|---------|-------------|
| `PROCTOR_ENV` | `production` | Entorno de ejecución |
| `PROCTOR_LOG_LEVEL` | `INFO` | Nivel de logging |
| `MISTRAL_API_KEY` | - | Para Vision Tier (OCR) |
| `GOOGLE_API_KEY` | - | Para Elite Tier |
| `OPENAI_API_KEY` | - | Fallback (USA residency) |

### Generar ENCRYPTION_KEY

```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

---

## Troubleshooting

### Container no arranca

```bash
# Ver logs detallados
docker compose logs orthogonal-api

# Verificar healthcheck
docker inspect orthogonal-api --format='{{json .State.Health}}'
```

### Error de conexión a base de datos

```bash
# Verificar que postgres está healthy
docker compose ps orthogonal-db

# Conectar manualmente
docker compose exec orthogonal-db psql -U orthogonal -d orthogonal
```

### Imagen muy pesada

```bash
# Ver tamaño de imágenes
docker images | grep orthogonal

# Tamaños esperados:
# - orthogonal-api: ~180MB
# - orthogonal-web: ~100MB
```

### Limpiar todo y empezar de cero

```bash
# ⚠️ ESTO BORRA TODOS LOS DATOS
docker compose down -v
docker system prune -af
docker compose up -d --build
```

---

## Arquitectura de Contenedores

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ORTHOGONAL STACK                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐     │
│  │  orthogonal-web │      │ orthogonal-api  │      │orthogonal-worker│     │
│  │   (Next.js)     │─────▶│   (FastAPI)     │◀────▶│   (Celery)      │     │
│  │   Port: 3000    │      │   Port: 8000    │      │                 │     │
│  └─────────────────┘      └────────┬────────┘      └────────┬────────┘     │
│                                    │                        │              │
│                           ┌────────┴────────┐               │              │
│                           ▼                 ▼               ▼              │
│                   ┌───────────────┐  ┌─────────────────────────────┐       │
│                   │ orthogonal-db │  │     orthogonal-redis        │       │
│                   │  (Postgres)   │  │        (Cache)              │       │
│                   │  Port: 5432   │  │      Port: 6379             │       │
│                   └───────────────┘  └─────────────────────────────┘       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Contacto

- **Issues:** https://github.com/orthogonal-systems/orthogonal/issues
- **Docs:** https://docs.orthogonal.systems

---

*ORTHOGONAL Systems © 2026 — Autonomous Operational Integrity*
