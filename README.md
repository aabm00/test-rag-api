# 🤖 Test RAG API

Sistema de **Retrieval-Augmented Generation (RAG)** completo construido con FastAPI, PostgreSQL, Qdrant, Redis y Ollama con autenticación JWT, rate limiting y streaming responses.

---

## 🚀 Quick Start - How to Run

### Option 1: Run Backend Locally (Using Docker Databases)

**Prerequisites:** Docker running with `dev-postgres`, `dev-qdrant` (and optionally `dev-redis`) containers, Ollama installed on host.

```bash
# Navigate to backend directory
cd /mnt/c/dev/workspace/ia/test-rag-api

# Install dependencies
uv sync

# Configure environment (use localhost for databases)
cp .env.template .env
# Edit .env: POSTGRES_HOST=localhost, QDRANT_HOST=localhost

# IMPORTANT: Configure Ollama URL for local execution
# Edit .env and set:
# API_BASE_URL=http://localhost:11434/v1

# Run the API (before run the containers dev-postgres & dev-qdrant)
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**⚠️ Important:** When running **locally**, set in `.env`:
```bash
API_BASE_URL=http://localhost:11434/v1
```

**Access:** http://localhost:8000  
**Swagger Docs:** http://localhost:8000/docs

### Option 2: Run Backend Fully Dockerized

**Prerequisites:** Docker Desktop running.

```bash
# Navigate to backend directory
cd /mnt/c/dev/workspace/ia/test-rag-api

# IMPORTANT: Configure Ollama URL for Docker execution
# Edit .env and set:
# API_BASE_URL=http://host.docker.internal:11434/v1

# if we have made changes in the code to create a new image of Dockerfile
docker compose -f docker-compose.full.yml up -d --build
# Start all services (API + PostgreSQL + Qdrant)
docker compose -f docker-compose.full.yml up -d

# View logs
docker compose -f docker-compose.full.yml logs -f api

# Stop services
docker compose -f docker-compose.full.yml down
```

**⚠️ Important:** When running in **Docker**, set in `.env`:
```bash
API_BASE_URL=http://host.docker.internal:11434/v1
```

**Access:** http://localhost:8000  
**Swagger Docs:** http://localhost:8000/docs

**Note:** Ollama runs on the host (port 11434) to leverage GPU acceleration.

### 🧪 Run Tests

**Prerequisites:** Backend dependencies installed (`uv sync`).

```bash
# Navigate to backend directory
cd /mnt/c/dev/workspace/ia/test-rag-api

# Run all tests
uv run pytest -v

# Run specific test file
uv run pytest tests/test_auth.py -v
```

**30 tests** covering authentication, documents, queries, and health endpoints.  
📖 **Full testing guide:** See [README_TESTS.md](./README_TESTS.md)

---

## 📑 Tabla de Contenidos

- [Quick Start - How to Run](#🚀-quick-start---how-to-run)
  - [Run Backend Locally](#option-1-run-backend-locally-using-docker-databases)
  - [Run Backend Dockerized](#option-2-run-backend-fully-dockerized)
  - [Run Tests](#🧪-run-tests)
- [Proyectos](#📦-proyectos)
- [Arquitectura](#️🏗️-arquitectura)
- [Tecnologías](#🚀-tecnologías)
- [Prerequisitos](#📋-prerequisitos)
- [Instalación](#️🛠️-instalación)
  - [Backend (Desarrollo local)](#1-backend-desarrollo-local)
  - [Backend (Docker)](#2-backend-docker)
  - [Frontend](#3-frontend)
- [API Endpoints](#📡-api-endpoints)
  - [Salud del sistema](#salud-del-sistema)
  - [Agregar documento (texto)](#agregar-documento-texto)
  - [Subir documento PDF](#subir-documento-pdf)
  - [Hacer pregunta (RAG)](#hacer-pregunta-rag)
  - [Historial de queries](#historial-de-queries)
  - [Detalle de query específica](#detalle-de-query-específica)
  - [Cache Redis](#cache-redis)
  - [Rate Limiting](#rate-limiting)
  - [Streaming Responses](#streaming-responses)
- [Base de Datos](#🗄️-base-de-datos)
- [Docker](#🐳-docker)
- [Workflow RAG](#🎯-workflow-rag)
- [Testing](#🧪-testing)
  - [Unit Tests](#unit-tests)
  - [Integration Testing](#integration-testing-manual)
- [Variables de Entorno](#📝-variables-de-entorno)
- [Roadmap](#🚧-roadmap)
- [Licencia](#📄-licencia)
- [Autor](#👤-autor)

---

## 📦 Proyectos

| Proyecto | Ubicación | Descripción |
|----------|-----------|-------------|
| **test-rag-api** | `/mnt/c/dev/workspace/ia/test-rag-api` | Backend FastAPI con RAG |
| **test-rag-frontend** | `/mnt/c/dev/workspace/frontend/test-rag-frontend` | Frontend Vue 3 |

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🏗️ Arquitectura

```
┌─────────────────────┐
│  test-rag-frontend  │  Vue 3 + Vite
│    (Port 5173)      │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│   test-rag-api      │  FastAPI REST API
│    (Port 8000)      │
└──────────┬──────────┘
           │
           ├──────────────┬──────────────┬──────────────┐
           ▼              ▼              ▼              ▼
    ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
    │PostgreSQL│   │  Qdrant  │   │  Ollama  │   │   GPU    │
    │ (5433)   │   │ (6335)   │   │ (11434)  │   │ RTX 5070 │
    └──────────┘   └──────────┘   └──────────┘   └──────────┘
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🚀 Tecnologías

### Backend (test-rag-api)
- **FastAPI** - Framework web moderno para Python
- **PostgreSQL** - Base de datos relacional (historial de queries, usuarios)
- **Qdrant** - Base de datos vectorial (embeddings)
- **Redis** - Cache de queries RAG para respuestas instantáneas
- **SlowAPI** - Rate limiting por IP/endpoint
- **Ollama** - Ejecución local de LLMs con GPU
- **SQLAlchemy** - ORM para PostgreSQL
- **UV** - Gestor de paquetes Python (10-100x más rápido que pip)

### Frontend (test-rag-frontend)
- **Vue 3** - Framework JavaScript progresivo
- **Vite** - Build tool ultrarrápido
- **Axios** - Cliente HTTP

### Modelos IA
- **qwen2.5:7b** - Modelo general (embeddings + generación)
- **qwen2.5-coder:14b** - Modelo especializado en código

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 📋 Prerequisitos

- Docker Desktop
- WSL2 (Windows) o Linux
- NVIDIA GPU con drivers instalados
- Ollama instalado en host
- Node.js 22+ (para frontend)
- Python 3.12+ (para desarrollo local)
- UV (gestor de paquetes Python)

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🛠️ Instalación

### 1. Backend (Desarrollo local)

```bash
# Navegar al proyecto backend
cd /mnt/c/dev/workspace/ia/test-rag-api

# Instalar dependencias con UV
uv sync

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus configuraciones

# Ejecutar servidor de desarrollo (Before start the container dev-postgres & dev-qdrant)
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Acceso:** http://localhost:8000

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### 2. Backend (Docker)

```bash
# Navegar al proyecto backend
cd /mnt/c/dev/workspace/ia/test-rag-api

# Levantar stack completo (API + PostgreSQL + Qdrant)
# without changes
docker compose -f docker-compose.full.yml up -d
# with changes. built the Dockerfile image
docker compose -f docker-compose.full.yml up -d --build

# Ver logs en tiempo real
docker compose -f docker-compose.full.yml logs -f

# Ver estado de servicios
docker compose -f docker-compose.full.yml ps

# Parar servicios
docker compose -f docker-compose.full.yml down

# Parar y eliminar volúmenes (¡cuidado, borra datos!)
docker compose -f docker-compose.full.yml down -v
```

**Acceso:** http://localhost:8000

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### 3. Frontend

```bash
# Navegar al proyecto frontend
cd /mnt/c/dev/workspace/frontend/test-rag-frontend

# Instalar dependencias
npm install

# Ejecutar servidor de desarrollo
npm run dev

# Build para producción
npm run build
```

**Acceso:** http://localhost:5173

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 📡 API Endpoints

### Salud del sistema

```bash
GET /health
```

**Respuesta:**
```json
{
  "api": "ok",
  "postgres": "ok",
  "qdrant": "ok",
  "ollama": "ok"
}
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Agregar documento (texto)

```bash
POST /documents
Content-Type: application/json
Authorization: Bearer <token>

{
  "text": "FastAPI es un framework moderno de Python para construir APIs."
}
```

**Respuesta:**
```json
{
  "id": 1,
  "user_id": 1,
  "qdrant_id": 76473992,
  "text": "FastAPI es un framework moderno de Python para construir APIs.",
  "filename": null,
  "created_at": "2024-01-15T10:30:00"
}
```

**Ejemplo curl:**
```bash
curl -X POST http://localhost:8000/documents \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"text": "FastAPI es un framework moderno de Python."}'
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Subir documento PDF

```bash
POST /documents/upload
Content-Type: multipart/form-data
Authorization: Bearer <token>
```

**Respuesta:**
```json
{
  "id": 2,
  "user_id": 1,
  "qdrant_id": 789012,
  "text": "Extracted text from PDF document...",
  "filename": "document.pdf",
  "created_at": "2024-01-15T10:35:00"
}
```

**Ejemplo curl:**
```bash
curl -X POST http://localhost:8000/documents/upload \
  -H "Authorization: Bearer <your_token>" \
  -F "file=@/path/to/document.pdf"
```

**Características:**
- ✅ Solo archivos PDF (.pdf)
- ✅ Extracción automática de texto (usando pypdf)
- ✅ Genera embeddings del contenido
- ✅ Almacena texto completo en PostgreSQL
- ✅ Almacena embeddings en Qdrant
- ✅ Guarda nombre del archivo original

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Hacer pregunta (RAG)

```bash
POST /query
Content-Type: application/json

{
  "question": "¿Qué es FastAPI?"
}
```

**Respuesta:**
```json
{
  "id": 1,
  "question": "¿Qué es FastAPI?",
  "answer": "FastAPI es un framework moderno de Python para construir APIs rápidas y fáciles de usar.",
  "sources": [
    "FastAPI es un framework moderno de Python para construir APIs."
  ],
  "saved_to_db": true
}
```

**Ejemplo curl:**
```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Qué es FastAPI?"}'
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Historial de queries

```bash
GET /history?limit=10
```

**Respuesta:**
```json
{
  "total": 1,
  "queries": [
    {
      "id": 1,
      "question": "¿Qué es FastAPI?",
      "answer": "FastAPI es un framework moderno...",
      "sources_count": 1,
      "model": "qwen2.5:7b",
      "created_at": "2026-01-11T16:20:02.662676"
    }
  ]
}
```

**Ejemplo curl:**
```bash
curl http://localhost:8000/history?limit=20
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Detalle de query específica

```bash
GET /history/{query_id}
```

**Respuesta:**
```json
{
  "id": 1,
  "question": "¿Qué es FastAPI?",
  "answer": "FastAPI es un framework moderno de Python...",
  "sources": [
    "FastAPI es un framework moderno de Python."
  ],
  "model": "qwen2.5:7b",
  "created_at": "2026-01-11T16:20:02.662676"
}
```

**Ejemplo curl:**
```bash
curl http://localhost:8000/history/1 \
  -H "Authorization: Bearer <your_token>"
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Cache Redis

**GET /cache/stats** - Estadísticas del cache

```bash
GET /cache/stats
Authorization: Bearer <token>
```

**Respuesta:**
```json
{
  "status": "connected",
  "keyspace_hits": 156,
  "keyspace_misses": 42,
  "connected_clients": 2,
  "used_memory_human": "1.2M"
}
```

**DELETE /cache/clear** - Limpiar cache del usuario actual

```bash
DELETE /cache/clear
Authorization: Bearer <token>
```

**Respuesta:**
```json
{
  "status": "ok",
  "user_id": 1,
  "entries_deleted": 5
}
```

**Características del Cache:**
- ⚡ **Respuestas instantáneas** para queries repetidas
- 🎯 **Por usuario**: Cada usuario tiene su propio cache
- ⏱️ **TTL configurable**: Por defecto 1 hora (3600s)
- 🔄 **Invalidación automática**: Se limpia al agregar nuevos documentos
- 📊 **Estadísticas en tiempo real**: Hits, misses, memoria usada

**Ejemplo curl:**
```bash
# Ver estadísticas
curl http://localhost:8000/cache/stats \
  -H "Authorization: Bearer <your_token>"

# Limpiar mi cache
curl -X DELETE http://localhost:8000/cache/clear \
  -H "Authorization: Bearer <your_token>"
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Rate Limiting

All endpoints are protected with rate limiting to prevent abuse and ensure fair usage.

**Rate Limits by Endpoint:**

| Endpoint | Limit | Reason |
|----------|-------|--------|
| `POST /query` | 20 req/min | Most expensive (LLM + embeddings) |
| `POST /auth/login` | 20 req/min | Prevent brute force attacks |
| `POST /documents` | 50 req/min | Moderate cost (embeddings only) |
| `POST /documents/upload` | 50 req/min | PDF processing |
| `DELETE /documents/{id}` | 50 req/min | Write operations |
| `POST /auth/register` | 10 req/min | Prevent spam accounts |
| `DELETE /cache/clear` | 10 req/min | Destructive operation |
| `DELETE /debug/documents` | 10 req/min | Destructive operation |
| All other endpoints | 100 req/min | General protection |

**Response Headers:**
```
X-RateLimit-Limit: 20
X-RateLimit-Remaining: 19
X-RateLimit-Reset: 1737483600
```

**Rate Limit Exceeded (429):**
```json
{
  "error": "Rate limit exceeded: 20 per 1 minute"
}
```

**Best Practices:**
- ✅ Implement exponential backoff on 429 responses
- ✅ Cache query results on frontend
- ✅ Monitor `X-RateLimit-Remaining` header
- ❌ Don't retry immediately after 429
- ❌ Don't make unnecessary requests

**Testing Rate Limits:**
```bash
# Check current limits
curl http://localhost:8000/ -I | grep X-RateLimit

# Test query limit (20/min)
for i in {1..21}; do
  curl -X POST http://localhost:8000/query \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"question": "test"}' \
    -w "\nStatus: %{http_code}\n"
done
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

### Streaming Responses

Real-time, token-by-token responses (like ChatGPT) using Server-Sent Events (SSE).

**POST /query/stream** - Stream query response in real-time

```bash
POST /query/stream
Authorization: Bearer <token>
Content-Type: application/json
```

**Request:**
```json
{
  "question": "What is FastAPI?"
}
```

**Response (Server-Sent Events):**
```
data: {"type": "status", "message": "Generando embedding..."}

data: {"type": "status", "message": "Buscando documentos relevantes..."}

data: {"type": "status", "message": "Generando respuesta..."}

data: {"type": "token", "content": "FastAPI"}

data: {"type": "token", "content": " is"}

data: {"type": "token", "content": " a"}

data: {"type": "token", "content": " modern"}

...

data: {"type": "sources", "sources": ["Document text..."]}

data: {"type": "done", "id": 123}
```

**Event Types:**

| Type | Description | Fields |
|------|-------------|--------|
| `status` | Status update | `message` |
| `token` | Answer token | `content` |
| `answer` | Complete answer (cached) | `content` |
| `sources` | Source documents | `sources` |
| `done` | Streaming complete | `id` |
| `error` | Error occurred | `message` |

**Features:**
- ⚡ **Real-time streaming** - See responses as they generate
- 💾 **Cache-aware** - Cached responses sent immediately
- 🔄 **Same RAG logic** - Uses same document retrieval
- 📊 **Status updates** - Progress messages during generation
- ⏱️ **Rate limited** - Same 20/min limit as `/query`

**Frontend Example (Fetch API):**
```javascript
const response = await fetch('http://localhost:8000/query/stream', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({ question: 'What is Python?' })
})

const reader = response.body.getReader()
const decoder = new TextDecoder()

while (true) {
  const { done, value } = await reader.read()
  if (done) break
  
  const chunk = decoder.decode(value)
  const lines = chunk.split('\n')
  
  for (const line of lines) {
    if (line.startsWith('data: ')) {
      const data = JSON.parse(line.substring(6))
      
      if (data.type === 'token') {
        // Append token to UI
        answerElement.textContent += data.content
      } else if (data.type === 'done') {
        // Streaming complete
        console.log('Done! Query ID:', data.id)
      }
    }
  }
}
```

**Comparison:**

| Feature | `/query` (Normal) | `/query/stream` (Streaming) |
|---------|-------------------|----------------------------|
| Response Time | Wait for full answer | See tokens immediately |
| UX | Loading spinner | Progressive display |
| Cache | Returns immediately | Returns immediately |
| Rate Limit | 20/min | 20/min |
| Response Format | JSON | Server-Sent Events |
| Use Case | Simple requests | Interactive chat |

**Frontend Toggle:**
The Vue frontend includes a checkbox to enable/disable streaming mode.

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🗄️ Base de datos

### PostgreSQL

**Tabla: query_history**

| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER | Primary key (autoincremental) |
| question | TEXT | Pregunta del usuario |
| answer | TEXT | Respuesta generada por el LLM |
| sources | JSON | Array de documentos fuente utilizados |
| model_used | VARCHAR(100) | Nombre del modelo LLM usado |
| created_at | DATETIME | Timestamp de creación (UTC) |

**Ejemplo de registro:**
```sql
SELECT * FROM query_history WHERE id = 1;
```

### Qdrant

**Colección: test_docs**

- **Vector size:** 3584 dimensiones (qwen2.5:7b embeddings)
- **Distance:** Cosine similarity
- **Payload schema:** 
  ```json
  {
    "text": "Contenido del documento original"
  }
  ```

**Verificar colección:**
```bash
curl http://localhost:6335/collections/test_docs
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🐳 Docker

### Servicios

| Servicio | Imagen | Puerto Host | Puerto Interno | Descripción |
|----------|--------|-------------|----------------|-------------|
| api | test-rag-api | 8000 | 8000 | FastAPI backend |
| postgres | postgres:16-alpine | 5433 | 5432 | PostgreSQL database |
| qdrant | qdrant/qdrant:latest | 6335 | 6333 | Vector database |

### Volúmenes persistentes

| Volumen | Descripción | Ubicación |
|---------|-------------|-----------|
| `postgres-data` | Datos PostgreSQL | Managed by Docker |
| `qdrant-data` | Vectores e índices Qdrant | Managed by Docker |

### Network

- **Nombre:** `rag-network`
- **Driver:** bridge
- **Comunicación interna:** Todos los servicios pueden comunicarse usando nombres de servicio

### Comandos útiles

```bash
# Ver logs de servicio específico
docker compose -f docker-compose.full.yml logs api
docker compose -f docker-compose.full.yml logs postgres
docker compose -f docker-compose.full.yml logs qdrant

# Reiniciar servicio específico
docker compose -f docker-compose.full.yml restart api

# Entrar a contenedor
docker exec -it test-rag-api bash
docker exec -it test-rag-postgres psql -U dev -d test_rag

# Ver uso de recursos
docker stats

# Backup PostgreSQL
docker exec test-rag-postgres pg_dump -U dev test_rag > backup.sql
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🎯 Workflow RAG

```
┌─────────────────────────────────────────────────────────────────┐
│                      FLUJO COMPLETO RAG                         │
└─────────────────────────────────────────────────────────────────┘

1. 📝 Usuario pregunta
   └─> Frontend (test-rag-frontend) envía POST /query

2. 🔢 Generar embedding de la pregunta
   └─> test-rag-api → Ollama: convierte pregunta a vector (3584 dim)

3. 🔍 Búsqueda semántica
   └─> test-rag-api → Qdrant: encuentra top 3 documentos similares
   └─> Usa cosine similarity entre vectores

4. 📋 Construcción de prompt
   └─> Si hay documentos relevantes (score > 0.5):
       ├─> Contexto = documentos encontrados
       └─> Prompt = "Contexto: {docs}\n\nPregunta: {question}"
   └─> Si NO hay documentos relevantes:
       └─> Prompt = "Pregunta: {question}" (respuesta directa)

5. 🤖 Generación de respuesta
   └─> test-rag-api → Ollama: genera respuesta basada en prompt
   └─> Modelo: qwen2.5:7b (local, GPU acelerada)

6. 💾 Persistencia
   └─> test-rag-api → PostgreSQL: guarda query + answer + sources

7. ✅ Respuesta al usuario
   └─> test-rag-api → Frontend: JSON con answer + sources + id

8. 📊 Mostrar resultado
   └─> Frontend muestra respuesta + fuentes utilizadas
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🧪 Testing

### Unit Tests

The project includes comprehensive unit tests (30 tests) covering:
- Authentication (registration, login, JWT validation)
- Document endpoints (add, list, delete)
- Query/RAG functionality
- Health checks

```bash
# Run all tests
uv run pytest -v

# Run with coverage
uv run pytest tests/ -v
```

📖 **Full testing documentation:** [README_TESTS.md](./README_TESTS.md)

### Integration Testing (Manual)

```bash
# 1. Verificar salud del sistema
curl http://localhost:8000/health

# 2. Agregar documentos de prueba
curl -X POST http://localhost:8000/documents \
  -H "Content-Type: application/json" \
  -d '{"text": "Python es un lenguaje de programación interpretado y de alto nivel."}'

curl -X POST http://localhost:8000/documents \
  -H "Content-Type: application/json" \
  -d '{"text": "FastAPI es un framework web moderno para construir APIs con Python."}'

curl -X POST http://localhost:8000/documents \
  -H "Content-Type: application/json" \
  -d '{"text": "Qdrant es una base de datos vectorial open source escrita en Rust."}'

# 3. Hacer pregunta relacionada (debe usar RAG)
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Qué es FastAPI?"}'

# 4. Hacer pregunta general (respuesta directa)
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cómo te llamas?"}'

# 5. Ver historial completo
curl http://localhost:8000/history

# 6. Ver detalle de una query específica
curl http://localhost:8000/history/1
```

### Verificar base de datos

```bash
# PostgreSQL
docker exec -it test-rag-postgres psql -U dev -d test_rag -c "SELECT * FROM query_history;"

# Qdrant
curl http://localhost:6335/collections/test_docs
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 📝 Variables de Entorno

### Archivo `.env` (desarrollo local)

```env
# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=dev
POSTGRES_PASSWORD=dev123
POSTGRES_DB=test_rag

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333

# Redis Cache (opcional)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
CACHE_TTL=3600

# OpenAI-compatible API
API_PROVIDER=ollama
API_BASE_URL=http://localhost:11434/v1
API_KEY=not-needed
CHAT_MODEL=qwen2.5:7b
EMBEDDING_MODEL=qwen2.5:7b
VECTOR_SIZE=3584

# JWT Auth
SECRET_KEY=your-secret-key-here-change-in-production
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# RAG Configuration
RAG_TOP_K=3
RAG_RELEVANCE_THRESHOLD=0.2
QDRANT_COLLECTION=test_docs
```

### Archivo `.env.docker` (contenedores)

```env
# Database
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER=dev
POSTGRES_PASSWORD=dev123
POSTGRES_DB=test_rag

# Qdrant
QDRANT_HOST=qdrant
QDRANT_PORT=6333

# Ollama (host)
OLLAMA_HOST=http://host.docker.internal:11434
OLLAMA_MODEL=qwen2.5:7b
```

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 🚧 Roadmap

### Features planeados

- [ ] **Autenticación JWT** - Login de usuarios
- [ ] **Rate limiting** - Prevenir abuso de API
- [ ] **Cache con Redis** - Respuestas frecuentes
- [ ] **Tests unitarios** - Pytest + coverage
- [ ] **Tests de integración** - End-to-end testing
- [ ] **CI/CD pipeline** - GitHub Actions
- [ ] **Deploy AWS/Railway** - Producción
- [ ] **Streaming responses** - Respuestas en tiempo real
- [ ] **Multi-tenancy** - Múltiples usuarios/organizaciones
- [ ] **Vector search filters** - Filtros por metadata
- [ ] **Document upload** - Subir PDFs/documentos
- [ ] **Export/Import** - Backup de vectores
- [ ] **Analytics dashboard** - Métricas de uso
- [ ] **Webhooks** - Notificaciones de eventos

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 📄 Licencia

MIT License

Copyright (c) 2026 Toni Benitez

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)

---

## 👤 Autor

**Toni Benitez**

📍 Barcelona, Catalonia, España  
🏢 Fullstack Developer + IA  
💻 Stack: JavaScript/TypeScript (Vue, React, NestJS) + Python (FastAPI, RAG)

### Stack del proyecto

**Backend:** FastAPI + PostgreSQL + Qdrant + Ollama  
**Frontend:** Vue 3 + Vite  
**Infrastructure:** Docker + WSL2  

---

**Proyecto creado como validación del entorno de desarrollo completo para desarrollo Fullstack + IA.**

[⬆️ Volver al inicio](#📑-tabla-de-contenidos)