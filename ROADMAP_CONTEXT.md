# 🚀 Contexto para Implementación Roadmap - Test RAG API

**Fecha:** 11 Enero 2026  
**Proyecto:** test-rag-api (Backend) + test-rag-frontend (Frontend)  
**Objetivo:** Implementar features del roadmap planificado

---

## 📦 Estado Actual del Proyecto

### Stack Técnico Implementado

**Backend (test-rag-api):**
- FastAPI con Python 3.12
- UV como gestor de paquetes
- PostgreSQL 16 (historial de queries)
- Qdrant (base de datos vectorial)
- Ollama + qwen2.5:7b (LLM local con GPU RTX 5070)
- SQLAlchemy (ORM)
- Dockerizado con docker-compose

**Frontend (test-rag-frontend):**
- Vue 3 + Vite
- Axios para HTTP requests
- Interfaz con 3 tabs: Agregar Docs, Preguntar, Historial

**Infraestructura:**
- Docker Compose con 3 servicios: api, postgres, qdrant
- Volúmenes persistentes
- Network bridge interna
- Ollama en host (GPU access)

### Ubicaciones

```
/mnt/c/dev/workspace/
├── ia/
│   └── test-rag-api/              # Backend
│       ├── app/
│       │   ├── __init__.py
│       │   ├── main.py            # FastAPI app + endpoints
│       │   ├── models.py          # SQLAlchemy models
│       │   └── database.py        # DB connection
│       ├── pyproject.toml
│       ├── uv.lock
│       ├── Dockerfile
│       ├── docker-compose.full.yml
│       ├── .env
│       └── README.md
│
└── frontend/
    └── test-rag-frontend/         # Frontend
        ├── src/
        │   ├── App.vue            # Componente principal
        │   └── main.js
        ├── package.json
        └── vite.config.js
```

### Endpoints Actuales

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/` | Info del API |
| GET | `/health` | Health check (postgres, qdrant, ollama) |
| POST | `/documents` | Agregar documento a Qdrant |
| POST | `/query` | Hacer pregunta con RAG |
| GET | `/history?limit=N` | Obtener historial de queries |
| GET | `/history/{id}` | Detalle de query específica |

### Base de Datos

**PostgreSQL - Tabla `query_history`:**
```sql
CREATE TABLE query_history (
    id SERIAL PRIMARY KEY,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources JSON,
    model_used VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Qdrant - Colección `test_docs`:**
- Vector size: 3584 (qwen2.5:7b)
- Distance: Cosine
- Payload: `{"text": "..."}`

### Configuración Docker

**docker-compose.full.yml:**
```yaml
services:
  api:
    build: .
    ports: ["8000:8000"]
    environment:
      - POSTGRES_HOST=postgres
      - QDRANT_HOST=qdrant
      - OLLAMA_HOST=http://host.docker.internal:11434
  
  postgres:
    image: postgres:16-alpine
    ports: ["5433:5432"]
    volumes: [postgres-data:/var/lib/postgresql/data]
  
  qdrant:
    image: qdrant/qdrant:latest
    ports: ["6335:6333"]
    volumes: [qdrant-data:/qdrant/storage]
```

### Variables de Entorno (.env)

```env
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=dev
POSTGRES_PASSWORD=dev123
POSTGRES_DB=test_rag

QDRANT_HOST=localhost
QDRANT_PORT=6333

OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b
```

---

## 🎯 Roadmap - Features a Implementar

### 1 Arreglar RAG con stack actual
**Prioridad:** Alta  
**Complejidad:** Media

**Objetivo:** Corregir el error. La funcionalidad ya implementada de agregar documentos no funciona correctamente ya que despues de añadir un documento (en realidad escribir un texto). Si posteriormente se realiza una pregunta relacionada, el LLM no tiene conocimiento.

**Tareas:**
- Debug del flujo documents → query   
- Verificar embeddings en Qdrant      
- Validar context injection al LLM 

### 2 Migrar a OpenAI-compatible
**Prioridad:** Alta  
**Complejidad:** Media

**Objetivo:** Actualmente se esta usando el API de Ollama. Usar el API de OpenAI ya que hoy en dia se ha convertido en el estandar y funciona con casi todos los LLM (Anthropic, Gemini, Etc)

**Tareas:**
- Usar Ollama con /v1/chat/completions
- Mantener embeddings locales         
- Añadir fallback a OpenAI real 


### 🔐 3. Autenticación JWT
**Prioridad:** Alta  
**Complejidad:** Media

**Objetivo:** Implementar sistema de login con usuarios y tokens JWT.

**Tareas:**
- Crear tabla `users` en PostgreSQL
- Endpoints: `/register`, `/login`, `/me`
- Middleware de autenticación
- Proteger endpoints con `Depends(get_current_user)`
- Hash de passwords con bcrypt
- Generar/validar tokens JWT

**Stack sugerido:**
- `python-jose[cryptography]` - JWT
- `passlib[bcrypt]` - Hashing
- `python-multipart` - Form data

**Consideraciones:**
- Los documentos deben pertenecer a usuarios
- El historial debe ser por usuario
- CORS debe actualizarse para incluir credentials

---

### ⏱️ 4. Rate Limiting
**Prioridad:** Media  
**Complejidad:** Baja

**Objetivo:** Prevenir abuso de API limitando requests por IP/usuario.

**Tareas:**
- Implementar middleware de rate limiting
- Configurar límites: 100 req/min por IP, 1000 req/hora por usuario
- Respuestas 429 con headers `Retry-After`
- Whitelist para IPs internas

**Stack sugerido:**
- `slowapi` - Rate limiting para FastAPI
- Redis opcional para rate limiting distribuido

**Endpoints a limitar:**
- `/query` - 20 req/min (costoso, LLM)
- `/documents` - 50 req/min
- Otros - 100 req/min

---

### 💾 5. Cache con Redis
**Prioridad:** Media  
**Complejidad:** Media

**Objetivo:** Cachear respuestas frecuentes para reducir llamadas a Ollama.

**Tareas:**
- Agregar servicio Redis a docker-compose
- Implementar caching layer
- Cache de embeddings (question → vector)
- Cache de respuestas (question → answer) con TTL 1h
- Invalidar cache cuando se agregan documentos
- Endpoint `/cache/clear` (admin only)

**Stack sugerido:**
- `redis[hiredis]` - Cliente Redis rápido
- `aioredis` - Redis async

**Keys de cache:**
```
embedding:{hash(question)} → [vector]
query:{hash(question)} → {answer, sources, timestamp}
```

---

### 🧪 6. Tests Unitarios
**Prioridad:** Alta  
**Complejidad:** Media

**Objetivo:** Cobertura de tests >80% del código.

**Tareas:**
- Configurar pytest + pytest-asyncio
- Tests de endpoints (TestClient de FastAPI)
- Tests de modelos SQLAlchemy
- Tests de funciones de embeddings
- Mock de Ollama para tests
- GitHub Actions para CI

**Estructura:**
```
tests/
├── test_endpoints.py
├── test_models.py
├── test_rag.py
├── conftest.py  # Fixtures
└── __init__.py
```

**Stack sugerido:**
- `pytest`
- `pytest-asyncio`
- `httpx` (TestClient)
- `pytest-cov` (coverage)

---

### 🚀 7. Deploy en Railway/AWS
**Prioridad:** Baja  
**Complejidad:** Alta

**Objetivo:** Desplegar aplicación en producción.

**Opciones:**

**Opción A - Railway (más fácil):**
- Deploy automático desde GitHub
- PostgreSQL managed
- Variables de entorno en dashboard
- SSL automático

**Opción B - AWS (más control):**
- ECS Fargate para containers
- RDS PostgreSQL
- ALB + Route53
- Secrets Manager
- Terraform para IaC

**Consideraciones:**
- Ollama NO se puede usar en cloud (requiere GPU)
- Alternativa: API de OpenAI/Anthropic para producción
- Environment variable: `USE_OLLAMA=false` → switch a API externa

---

### 📡 8. Streaming Responses
**Prioridad:** Media  
**Complejidad:** Media

**Objetivo:** Respuestas en tiempo real (como ChatGPT).

**Tareas:**
- Endpoint `/query/stream` con `StreamingResponse`
- Ollama streaming: `stream=True` en `/api/generate`
- Frontend: EventSource o fetch con ReadableStream
- Mostrar tokens en tiempo real en Vue

**Implementación FastAPI:**
```python
@app.post("/query/stream")
async def query_stream(query: Query):
    async def generate():
        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_HOST}/api/generate",
                json={"model": MODEL, "prompt": prompt, "stream": True}
            ) as response:
                async for line in response.aiter_lines():
                    yield f"data: {line}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")
```

---

### 👥 9. Multi-tenancy
**Prioridad:** Baja  
**Complejidad:** Alta

**Objetivo:** Múltiples organizaciones/equipos en la misma instancia.

**Tareas:**
- Tabla `organizations` y `memberships`
- User pertenece a N organizaciones
- Cada organización tiene su propia colección en Qdrant
- Row-level security en PostgreSQL
- Endpoint `/organizations` CRUD

**Schema:**
```sql
CREATE TABLE organizations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    created_at TIMESTAMP
);

CREATE TABLE memberships (
    user_id INT REFERENCES users(id),
    org_id INT REFERENCES organizations(id),
    role VARCHAR(20),  -- admin, member
    PRIMARY KEY (user_id, org_id)
);

ALTER TABLE query_history ADD COLUMN org_id INT REFERENCES organizations(id);
```

---

### 📄 10. Document Upload (PDFs)
**Prioridad:** Alta  
**Complejidad:** Media

**Objetivo:** Subir PDFs/documentos y procesarlos automáticamente.

**Tareas:**
- Endpoint `/upload` con `UploadFile`
- Extraer texto de PDFs con PyPDF2/pdfplumber
- Chunking inteligente (max 500 tokens por chunk)
- Generar embeddings de cada chunk
- Almacenar en Qdrant con metadata (filename, page)
- Almacenar file en S3/local storage

**Stack sugerido:**
- `python-multipart` - File uploads
- `pypdf2` o `pdfplumber` - PDF parsing
- `langchain.text_splitter` - Chunking

**Consideraciones:**
- Límite de tamaño: 10MB por archivo
- Formatos soportados: PDF, TXT, MD, DOCX
- Background tasks para procesamiento

---

### 📊 11. Analytics Dashboard
**Prioridad:** Baja  
**Complejidad:** Media

**Objetivo:** Métricas de uso del sistema.

**Métricas a trackear:**
- Queries por día/hora
- Tiempo promedio de respuesta
- Modelos más usados
- Usuarios más activos
- Documentos más referenciados
- Tasa de error

**Endpoints:**
```
GET /analytics/queries?start_date=...&end_date=...
GET /analytics/performance
GET /analytics/top-users
```

**Visualización:**
- Integrar Chart.js en frontend
- Dashboard page separado
- Gráficos de línea (queries/tiempo)
- Gráficos de barras (top sources)

---

### 🔔 12. Webhooks
**Prioridad:** Baja  
**Complejidad:** Media

**Objetivo:** Notificar eventos a URLs externas.

**Eventos:**
- `query.created` - Nueva query realizada
- `document.added` - Documento agregado
- `user.registered` - Nuevo usuario

**Implementación:**
- Tabla `webhooks` con URL + eventos
- Background task para envío
- Retry logic (3 intentos)
- Firma HMAC para seguridad

---

## 🛠️ Entorno de Desarrollo

### Hardware
- **Portátil:** MSI Katana 15 HX B14WGK-086XES
- **CPU:** Intel Core i7-14650HX
- **RAM:** 32GB
- **GPU:** NVIDIA RTX 5070 (8GB VRAM)
- **Storage:** 1TB SSD NVMe

### Software
- **OS:** Windows 11 Home + WSL2 Ubuntu 22.04
- **Docker:** Docker Desktop con WSL2 integration
- **IDEs:** Cursor (principal), VS Code (auxiliar)
- **Terminal:** Zsh con Oh My Zsh
- **Git:** Configurado con SSH keys

### Herramientas Instaladas
- Node.js 22.12.0 (via ASDF)
- Python 3.12.8 (via ASDF)
- UV (gestor de paquetes Python)
- Terraform 1.10.3 (via ASDF)
- Docker + Docker Compose v2
- NVIDIA Container Toolkit

### Servicios Globales en Host
- **Ollama:** Puerto 11434 con modelos:
  - qwen2.5:7b (4.7GB) - General
  - qwen2.5-coder:14b (9GB) - Coding
- **PostgreSQL global:** dev-postgres (puerto 5432)
- **Redis global:** dev-redis (puerto 6379)
- **Qdrant global:** dev-qdrant (puerto 6333)

---

## 📋 Comandos Útiles

### Backend
```bash
# Desarrollo local
cd /mnt/c/dev/workspace/ia/test-rag-api
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Docker
docker compose -f docker-compose.full.yml up -d
docker compose -f docker-compose.full.yml logs -f api

# Tests (cuando se implementen)
uv run pytest
uv run pytest --cov=app --cov-report=html
```

### Frontend
```bash
cd /mnt/c/dev/workspace/frontend/test-rag-frontend
npm run dev
npm run build
```

### Base de datos
```bash
# Conectar a PostgreSQL
docker exec -it test-rag-postgres psql -U dev -d test_rag

# Ver queries
SELECT * FROM query_history ORDER BY created_at DESC LIMIT 10;

# Verificar Qdrant
curl http://localhost:6335/collections/test_docs
```

---

## 🎯 Recomendaciones de Implementación

### Orden Sugerido (Prioridad)
1. **Arreglar RAG con stack actual**
2. **Migrar a OpenAI-compatible**
3. **Autenticación JWT** - Base para multi-user
4. **Tests Unitarios** - Seguridad en cambios
5. **Document Upload** - Feature de alto valor
6. **Cache con Redis** - Performance boost
7. **Rate Limiting** - Protección API
8. **Streaming Responses** - UX mejorada
9. **Analytics Dashboard** - Insights
10. **Deploy en Railway** - Producción simple
11. **Multi-tenancy** - Si se necesita B2B
12. **Webhooks** - Integraciones

### Por Feature: Crear Branch Separado
```bash
git checkout -b feat/01-jwt-auth
git checkout -b feat/02-tests
git checkout -b feat/03-document-upload
```

### Estructura de Commits
```
feat(auth): add JWT authentication
test(auth): add tests for login endpoint
docs(auth): update README with auth info
```

---

## 💡 Notas Importantes

1. **Ollama en Producción:** No es viable en cloud. Usar OpenAI/Anthropic API como fallback.

2. **Postgres vs Qdrant:** Postgres = datos estructurados + historial. Qdrant = vectores + búsqueda semántica.

3. **CORS:** Actualizar origins cuando se agregue frontend en producción.

4. **Environment Variables:** Usar `.env` local, variables de entorno en Docker, secrets en Railway/AWS.

5. **Migrations:** Considerar Alembic cuando el schema crezca.

6. **Logging:** Implementar logging estructurado (loguru) antes de producción.

7. **Monitoring:** Sentry para error tracking en producción.

---

## 📞 Próximos Pasos en Nuevo Chat

**Al iniciar el nuevo chat, adjunta este documento y especifica:**
1. Qué feature del roadmap quieres implementar primero
2. Si prefieres desarrollo incremental (feature por feature) o planificación completa
3. Si necesitas refactoring previo del código actual

**Ejemplo de prompt inicial:**
```
Adjunto contexto completo del proyecto test-rag-api.

Quiero implementar [FEATURE] del roadmap.

Stack actual: FastAPI + PostgreSQL + Qdrant + Ollama + Vue 3

Preferencias:
- Desarrollo incremental con tests
- Documentar cada cambio
- Mantener compatibilidad con frontend actual

¿Empezamos?
```

---

**Documento creado:** 11 Enero 2026  
**Versión:** 1.0  
**Proyecto:** test-rag-api + test-rag-frontend