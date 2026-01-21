from fastapi import FastAPI, HTTPException, Depends, status, UploadFile, File, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv
import logging
from typing import List, AsyncGenerator
from pypdf import PdfReader
import io
import time
import json
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.database import get_db, engine
from app.models import Base, User, QueryHistory, Document
from app.cache import (
    get_cached_response,
    set_cached_response,
    invalidate_user_cache,
    get_cache_stats
)
from app.auth import (
    get_password_hash,
    authenticate_user,
    create_access_token,
    create_refresh_token,
    get_current_user,
    get_current_active_user
)
from app.schemas import (
    UserRegister,
    UserLogin,
    UserResponse,
    Token,
    DocumentCreate,
    DocumentResponse,
    QueryCreate,
    QueryResponse,
    QuerySummary
)

from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Rate Limiter
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="Test RAG API - With Authentication, Rate Limiting & Streaming",
    description="RAG API with JWT authentication, user management, rate limiting, and streaming responses",
    version="0.5.0"
)

# Add rate limiter to app
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Configuración ===

API_PROVIDER = os.getenv("API_PROVIDER", "ollama")
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("API_KEY", "not-needed")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:7b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "qwen2.5:7b")
VECTOR_SIZE = int(os.getenv("VECTOR_SIZE", "3584"))
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "test_docs")
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "3"))
RAG_RELEVANCE_THRESHOLD = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.2"))

# === Clientes ===

openai_client = AsyncOpenAI(base_url=API_BASE_URL, api_key=API_KEY)
qdrant = QdrantClient(
    host=os.getenv("QDRANT_HOST", "localhost"),
    port=int(os.getenv("QDRANT_PORT", "6333"))
)

logger.info(f"🚀 API v0.3.0 configurada con autenticación JWT")
logger.info(f"  Provider: {API_PROVIDER}")
logger.info(f"  Base URL: {API_BASE_URL}")
logger.info(f"  Chat Model: {CHAT_MODEL}")

# === Helper Functions ===

async def get_embedding(text: str) -> List[float]:
    """Generar embedding"""
    try:
        response = await openai_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=text
        )
        embedding = response.data[0].embedding
        logger.info(f"✅ Embedding: {len(embedding)} dims")
        return embedding
    except Exception as e:
        logger.error(f"❌ Error embedding: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating embedding: {str(e)}")


async def generate_chat_completion(
    messages: List[dict],
    temperature: float = 0.7,
    max_tokens: int = 500
) -> str:
    """Generar respuesta con LLM"""
    try:
        response = await openai_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"❌ Error chat: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating response: {str(e)}")


async def generate_chat_completion_stream(
    messages: List[dict],
    temperature: float = 0.7,
    max_tokens: int = 500
) -> AsyncGenerator[str, None]:
    """Generar respuesta con LLM en modo streaming"""
    try:
        stream = await openai_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
                
    except Exception as e:
        logger.error(f"❌ Error streaming: {e}")
        yield f"\n\n[Error: {str(e)}]"

# === Eventos ===

@app.on_event("startup")
async def startup():
    """Inicializar base de datos y Qdrant"""
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Tablas PostgreSQL creadas/verificadas")
    
    try:
        collections = qdrant.get_collections().collections
        collection_exists = any(col.name == COLLECTION_NAME for col in collections)
        
        if not collection_exists:
            qdrant.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            logger.info(f"✅ Colección Qdrant '{COLLECTION_NAME}' creada")
        else:
            collection_info = qdrant.get_collection(COLLECTION_NAME)
            logger.info(f"✅ Colección '{COLLECTION_NAME}' existe ({collection_info.points_count} docs)")
    except Exception as e:
        logger.error(f"❌ Error Qdrant: {e}")

# === Endpoints Públicos ===

@app.get("/")
@limiter.limit("100/minute")
def root(request: Request):
    """Info del API"""
    return {
        "message": "Test RAG API with Authentication & Rate Limiting",
        "version": "0.4.0",
        "features": ["JWT Auth", "RAG", "Multi-user", "Rate Limiting", "Redis Cache"],
        "docs": "/docs"
    }


@app.get("/health")
@limiter.limit("100/minute")
async def health(request: Request, db: Session = Depends(get_db)):
    """Health check"""
    health_status = {
        "api": "ok",
        "postgres": "error",
        "qdrant": "error",
        "llm_provider": "error"
    }
    
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        health_status["postgres"] = "ok"
    except Exception as e:
        health_status["postgres"] = str(e)
    
    try:
        qdrant.get_collections()
        health_status["qdrant"] = "ok"
    except Exception as e:
        health_status["qdrant"] = str(e)
    
    try:
        await get_embedding("health")
        health_status["llm_provider"] = "ok"
    except Exception as e:
        health_status["llm_provider"] = str(e)
    
    return health_status

# === Auth Endpoints ===

@app.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(request: Request, user_data: UserRegister, db: Session = Depends(get_db)):
    """Registrar nuevo usuario"""
    
    # Verificar si el email ya existe
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Verificar si el username ya existe
    if db.query(User).filter(User.username == user_data.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )
    
    # Crear usuario
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        email=user_data.email,
        username=user_data.username,
        hashed_password=hashed_password,
        full_name=user_data.full_name
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    logger.info(f"👤 Nuevo usuario registrado: {new_user.email}")
    
    return new_user


@app.post("/auth/login", response_model=Token)
@limiter.limit("20/minute")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Login con email y password"""
    
    # Autenticar usuario (OAuth2PasswordRequestForm usa 'username' pero nosotros usamos email)
    user = authenticate_user(db, form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Crear tokens (sub must be string for JWT)
    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})
    
    logger.info(f"🔑 Login exitoso: {user.email}")
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


@app.get("/auth/me", response_model=UserResponse)
@limiter.limit("100/minute")
async def get_me(request: Request, current_user: User = Depends(get_current_active_user)):
    """Obtener usuario actual"""
    return current_user

# === Endpoints Protegidos - Documents ===

@app.post("/documents", response_model=DocumentResponse)
@limiter.limit("50/minute")
async def add_document(
    request: Request,
    doc: DocumentCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Añadir documento de texto (requiere autenticación)"""
    try:
        logger.info(f"📄 Usuario {current_user.username} añadiendo documento de texto")
        
        # Generar embedding
        embedding = await get_embedding(doc.text)
        
        # Generar ID único
        qdrant_id = abs(hash(doc.text + str(current_user.id))) % (10 ** 8)
        
        # Guardar en Qdrant con metadata del usuario
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[PointStruct(
                id=qdrant_id,
                vector=embedding,
                payload={
                    "text": doc.text,
                    "user_id": current_user.id,
                    "username": current_user.username,
                    "filename": None
                }
            )]
        )
        
        # Guardar en PostgreSQL
        new_doc = Document(
            user_id=current_user.id,
            qdrant_id=qdrant_id,
            text=doc.text,
            filename=None
        )
        db.add(new_doc)
        db.commit()
        db.refresh(new_doc)
        
        logger.info(f"✅ Documento guardado: ID {new_doc.id} (Qdrant: {qdrant_id})")
        
        # Invalidate user's cache (new document may change RAG results)
        invalidate_user_cache(current_user.id)
        
        return new_doc
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/documents/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("50/minute")
async def upload_pdf_document(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Subir documento PDF y generar embedding (requiere autenticación)"""
    logger.info(f"📄 Usuario {current_user.username} subiendo PDF: {file.filename}")
    
    # Validar que sea PDF
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Solo se permiten archivos PDF"
        )
    
    try:
        # Leer contenido del archivo
        pdf_content = await file.read()
        pdf_file = io.BytesIO(pdf_content)
        
        # Extraer texto del PDF
        pdf_reader = PdfReader(pdf_file)
        text_content = ""
        
        for page_num, page in enumerate(pdf_reader.pages, 1):
            page_text = page.extract_text()
            text_content += page_text + "\n"
        
        if not text_content.strip():
            raise HTTPException(
                status_code=400,
                detail="No se pudo extraer texto del PDF"
            )
        
        logger.info(f"📖 Extraídas {len(pdf_reader.pages)} páginas, {len(text_content)} caracteres")
        
        # Generar embedding del texto extraído (limitar a primeros 10k caracteres)
        text_for_embedding = text_content[:10000]
        embedding = await get_embedding(text_for_embedding)
        
        # Guardar en Qdrant
        qdrant_id = int(time.time() * 1000000)
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[PointStruct(
                id=qdrant_id,
                vector=embedding,
                payload={
                    "text": text_content,
                    "user_id": current_user.id,
                    "username": current_user.username,
                    "filename": file.filename
                }
            )]
        )
        
        # Guardar en PostgreSQL
        new_doc = Document(
            user_id=current_user.id,
            qdrant_id=qdrant_id,
            text=text_content,
            filename=file.filename
        )
        db.add(new_doc)
        db.commit()
        db.refresh(new_doc)
        
        logger.info(f"✅ PDF guardado: ID {new_doc.id}, {len(pdf_reader.pages)} páginas (Qdrant: {qdrant_id})")
        
        # Invalidate user's cache (new document may change RAG results)
        invalidate_user_cache(current_user.id)
        
        return new_doc
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error procesando PDF: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error procesando PDF: {str(e)}")


@app.get("/documents", response_model=List[DocumentResponse])
@limiter.limit("100/minute")
async def list_documents(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 50
):
    """Listar documentos del usuario"""
    docs = db.query(Document)\
        .filter(Document.user_id == current_user.id)\
        .order_by(Document.created_at.desc())\
        .limit(limit)\
        .all()
    
    return docs


@app.delete("/documents/{doc_id}")
@limiter.limit("50/minute")
async def delete_document(
    request: Request,
    doc_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Eliminar documento"""
    doc = db.query(Document)\
        .filter(Document.id == doc_id, Document.user_id == current_user.id)\
        .first()
    
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Eliminar de Qdrant
    try:
        qdrant.delete(
            collection_name=COLLECTION_NAME,
            points_selector=[doc.qdrant_id]
        )
    except Exception as e:
        logger.warning(f"⚠️  Error eliminando de Qdrant: {e}")
    
    # Eliminar de PostgreSQL
    db.delete(doc)
    db.commit()
    
    logger.info(f"🗑️  Documento {doc_id} eliminado por {current_user.username}")
    
    return {"status": "ok", "deleted_id": doc_id}

# === Endpoints Protegidos - Queries ===

@app.post("/query", response_model=QueryResponse)
@limiter.limit("20/minute")  # Most expensive endpoint (LLM + embeddings)
async def query_documents(
    request: Request,
    query: QueryCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Realizar query RAG (solo documentos del usuario) con cache"""
    try:
        logger.info(f"❓ Query de {current_user.username}: '{query.question}'")
        
        # Check cache first
        cached = get_cached_response(current_user.id, query.question)
        if cached:
            logger.info("⚡ Respuesta desde cache")
            # Return cached response (already includes all fields)
            return QueryResponse(**cached)
        
        # Generar embedding
        query_embedding = await get_embedding(query.question)
        
        # Buscar en Qdrant (filtrar por user_id)
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            query_filter={
                "must": [
                    {"key": "user_id", "match": {"value": current_user.id}}
                ]
            },
            limit=RAG_TOP_K
        ).points
        
        logger.info(f"🔍 Encontrados {len(search_results)} documentos del usuario")
        
        # Log scores for debugging
        if len(search_results) > 0:
            for i, result in enumerate(search_results):
                logger.info(f"  Doc {i+1}: score={result.score:.4f}, text='{result.payload['text'][:100]}...'")
        
        # Decidir si usar RAG
        use_rag = len(search_results) > 0 and search_results[0].score >= RAG_RELEVANCE_THRESHOLD
        
        if not use_rag:
            logger.info(f"⚠️  Sin documentos relevantes (threshold={RAG_RELEVANCE_THRESHOLD})")
            messages = [
                {"role": "system", "content": "Eres un asistente útil."},
                {"role": "user", "content": query.question}
            ]
            answer = await generate_chat_completion(messages)
            sources = []
        else:
            logger.info(f"✅ RAG con {len(search_results)} docs")
            context = "\n\n".join([
                f"[Doc {i+1}]:\n{point.payload['text']}"
                for i, point in enumerate(search_results)
            ])
            
            messages = [
                {
                    "role": "system",
                    "content": "Responde basándote en el contexto proporcionado."
                },
                {
                    "role": "user",
                    "content": f"Contexto:\n{context}\n\nPregunta: {query.question}"
                }
            ]
            
            answer = await generate_chat_completion(messages)
            sources = [point.payload["text"] for point in search_results]
        
        # Guardar en PostgreSQL
        query_record = QueryHistory(
            user_id=current_user.id,
            question=query.question,
            answer=answer,
            sources=sources,
            model_used=CHAT_MODEL
        )
        db.add(query_record)
        db.commit()
        db.refresh(query_record)
        
        logger.info(f"💾 Query guardada: ID {query_record.id}")
        
        # Cache the response
        cache_data = {
            "id": query_record.id,
            "user_id": query_record.user_id,
            "question": query_record.question,
            "answer": query_record.answer,
            "sources": query_record.sources,
            "model_used": query_record.model_used,
            "created_at": query_record.created_at.isoformat()
        }
        set_cached_response(current_user.id, query.question, cache_data)
        
        return query_record
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query/stream")
@limiter.limit("20/minute")
async def query_documents_stream(
    request: Request,
    query: QueryCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Realizar query RAG con streaming (respuesta token por token)"""
    
    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate Server-Sent Events"""
        try:
            logger.info(f"🌊 Streaming query de {current_user.username}: '{query.question}'")
            
            # Check cache first
            cached = get_cached_response(current_user.id, query.question)
            if cached:
                logger.info("⚡ Respuesta desde cache (no streaming)")
                # Send cached response as single event
                yield f"data: {json.dumps({'type': 'answer', 'content': cached['answer']})}\n\n"
                yield f"data: {json.dumps({'type': 'sources', 'sources': cached['sources']})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'id': cached['id']})}\n\n"
                return
            
            # Generar embedding
            yield f"data: {json.dumps({'type': 'status', 'message': 'Generando embedding...'})}\n\n"
            query_embedding = await get_embedding(query.question)
            
            # Buscar en Qdrant
            yield f"data: {json.dumps({'type': 'status', 'message': 'Buscando documentos relevantes...'})}\n\n"
            search_results = qdrant.query_points(
                collection_name=COLLECTION_NAME,
                query=query_embedding,
                query_filter={
                    "must": [
                        {"key": "user_id", "match": {"value": current_user.id}}
                    ]
                },
                limit=RAG_TOP_K
            ).points
            
            logger.info(f"🔍 Encontrados {len(search_results)} documentos")
            
            # Decidir si usar RAG
            use_rag = len(search_results) > 0 and search_results[0].score >= RAG_RELEVANCE_THRESHOLD
            
            if not use_rag:
                messages = [
                    {"role": "system", "content": "Eres un asistente útil."},
                    {"role": "user", "content": query.question}
                ]
                sources = []
            else:
                context = "\n\n".join([
                    f"[Doc {i+1}]:\n{point.payload['text']}"
                    for i, point in enumerate(search_results)
                ])
                
                messages = [
                    {
                        "role": "system",
                        "content": "Responde basándote en el contexto proporcionado."
                    },
                    {
                        "role": "user",
                        "content": f"Contexto:\n{context}\n\nPregunta: {query.question}"
                    }
                ]
                sources = [point.payload["text"] for point in search_results]
            
            # Stream the answer
            yield f"data: {json.dumps({'type': 'status', 'message': 'Generando respuesta...'})}\n\n"
            
            full_answer = ""
            async for token in generate_chat_completion_stream(messages):
                full_answer += token
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
            
            # Send sources
            yield f"data: {json.dumps({'type': 'sources', 'sources': sources})}\n\n"
            
            # Save to database
            query_record = QueryHistory(
                user_id=current_user.id,
                question=query.question,
                answer=full_answer,
                sources=sources,
                model_used=CHAT_MODEL
            )
            db.add(query_record)
            db.commit()
            db.refresh(query_record)
            
            logger.info(f"💾 Query guardada: ID {query_record.id}")
            
            # Cache the response
            cache_data = {
                "id": query_record.id,
                "user_id": query_record.user_id,
                "question": query_record.question,
                "answer": query_record.answer,
                "sources": query_record.sources,
                "model_used": query_record.model_used,
                "created_at": query_record.created_at.isoformat()
            }
            set_cached_response(current_user.id, query.question, cache_data)
            
            # Send completion
            yield f"data: {json.dumps({'type': 'done', 'id': query_record.id})}\n\n"
            
        except Exception as e:
            logger.error(f"❌ Streaming error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            db.rollback()
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


@app.get("/history", response_model=List[QuerySummary])
@limiter.limit("100/minute")
async def get_history(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 20
):
    """Obtener historial del usuario"""
    history = db.query(QueryHistory)\
        .filter(QueryHistory.user_id == current_user.id)\
        .order_by(QueryHistory.created_at.desc())\
        .limit(limit)\
        .all()
    
    return [
        QuerySummary(
            id=q.id,
            question=q.question,
            answer=q.answer,
            sources_count=len(q.sources) if q.sources else 0,
            model=q.model_used,
            created_at=q.created_at.isoformat()
        )
        for q in history
    ]


@app.get("/history/{query_id}", response_model=QueryResponse)
@limiter.limit("100/minute")
async def get_query_detail(
    request: Request,
    query_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Obtener detalle de query"""
    query = db.query(QueryHistory)\
        .filter(QueryHistory.id == query_id, QueryHistory.user_id == current_user.id)\
        .first()
    
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")
    
    return query

# === Debug Endpoints (requieren auth) ===

@app.get("/debug/documents")
@limiter.limit("30/minute")
async def debug_documents(request: Request, current_user: User = Depends(get_current_active_user)):
    """Ver documentos del usuario en Qdrant"""
    try:
        points, _ = qdrant.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter={
                "must": [
                    {"key": "user_id", "match": {"value": current_user.id}}
                ]
            },
            limit=100,
            with_payload=True,
            with_vectors=False
        )
        
        return {
            "user": current_user.username,
            "total": len(points),
            "documents": [
                {
                    "id": p.id,
                    "text": p.payload.get("text", "")[:100] + "..."
                }
                for p in points
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/debug/documents")
@limiter.limit("10/minute")
async def clear_user_documents(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Eliminar todos los documentos del usuario"""
    try:
        # Obtener IDs de Qdrant
        docs = db.query(Document).filter(Document.user_id == current_user.id).all()
        qdrant_ids = [doc.qdrant_id for doc in docs]
        
        # Eliminar de Qdrant
        if qdrant_ids:
            qdrant.delete(
                collection_name=COLLECTION_NAME,
                points_selector=qdrant_ids
            )
        
        # Eliminar de PostgreSQL
        db.query(Document).filter(Document.user_id == current_user.id).delete()
        db.commit()
        
        logger.info(f"🗑️  {len(qdrant_ids)} documentos eliminados de {current_user.username}")
        
        return {"status": "ok", "deleted_count": len(qdrant_ids)}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/debug/config")
@limiter.limit("30/minute")
async def debug_config(request: Request):
    """Ver configuración (público)"""
    cache_stats = get_cache_stats()
    return {
        "provider": API_PROVIDER,
        "chat_model": CHAT_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "vector_size": VECTOR_SIZE,
        "rag_top_k": RAG_TOP_K,
        "rag_threshold": RAG_RELEVANCE_THRESHOLD,
        "cache_enabled": cache_stats["status"] == "connected"
    }


@app.get("/cache/stats")
@limiter.limit("30/minute")
def cache_statistics(request: Request, current_user: User = Depends(get_current_active_user)):
    """Obtener estadísticas del cache Redis"""
    return get_cache_stats()


@app.delete("/cache/clear")
@limiter.limit("10/minute")
def clear_my_cache(request: Request, current_user: User = Depends(get_current_active_user)):
    """Limpiar cache del usuario actual"""
    deleted = invalidate_user_cache(current_user.id)
    return {
        "status": "ok",
        "user_id": current_user.id,
        "entries_deleted": deleted
    }