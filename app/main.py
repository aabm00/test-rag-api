from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from openai import AsyncOpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv
import logging
from typing import List, Optional

from app.database import get_db, engine
from app.models import Base, QueryHistory

from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Test RAG API - OpenAI Compatible",
    description="RAG API using OpenAI-compatible interface (works with Ollama, OpenAI, Anthropic, etc.)",
    version="0.2.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Configuración desde variables de entorno ===

API_PROVIDER = os.getenv("API_PROVIDER", "ollama")
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:11434/v1")
API_KEY = os.getenv("API_KEY", "not-needed")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:7b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "qwen2.5:7b")
VECTOR_SIZE = int(os.getenv("VECTOR_SIZE", "3584"))
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "test_docs")
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "3"))
RAG_RELEVANCE_THRESHOLD = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.3"))

# === Clientes ===

# OpenAI Client (compatible con Ollama y otros)
openai_client = AsyncOpenAI(
    base_url=API_BASE_URL,
    api_key=API_KEY
)

# Qdrant Client
qdrant = QdrantClient(
    host=os.getenv("QDRANT_HOST", "localhost"),
    port=int(os.getenv("QDRANT_PORT", "6333"))
)

logger.info(f"🚀 API configurada:")
logger.info(f"  Provider: {API_PROVIDER}")
logger.info(f"  Base URL: {API_BASE_URL}")
logger.info(f"  Chat Model: {CHAT_MODEL}")
logger.info(f"  Embedding Model: {EMBEDDING_MODEL}")
logger.info(f"  Vector Size: {VECTOR_SIZE}")

# === Modelos Pydantic ===

class Document(BaseModel):
    text: str

class Query(BaseModel):
    question: str

class HealthResponse(BaseModel):
    api: str
    postgres: str
    qdrant: str
    llm_provider: str
    config: dict

# === Funciones Helper ===

async def get_embedding(text: str) -> List[float]:
    """
    Obtener embedding usando OpenAI-compatible API.
    Funciona con Ollama, OpenAI, y otros providers.
    """
    try:
        response = await openai_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=text
        )
        
        embedding = response.data[0].embedding
        logger.info(f"✅ Embedding generado: {len(embedding)} dimensiones")
        
        if len(embedding) != VECTOR_SIZE:
            logger.warning(
                f"⚠️  Embedding size mismatch: esperado {VECTOR_SIZE}, obtenido {len(embedding)}. "
                f"Actualiza VECTOR_SIZE en .env"
            )
        
        return embedding
        
    except Exception as e:
        logger.error(f"❌ Error generando embedding: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating embedding: {str(e)}"
        )

async def generate_chat_completion(
    messages: List[dict],
    temperature: float = 0.7,
    max_tokens: int = 500
) -> str:
    """
    Generar respuesta usando OpenAI-compatible chat API.
    """
    try:
        response = await openai_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        answer = response.choices[0].message.content
        logger.info(f"💬 Respuesta generada: {len(answer)} caracteres")
        
        return answer
        
    except Exception as e:
        logger.error(f"❌ Error generando respuesta: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error generating response: {str(e)}"
        )

# === Eventos de aplicación ===

@app.on_event("startup")
async def startup():
    """Inicializar base de datos y colección Qdrant"""
    
    # Crear tablas PostgreSQL
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Tablas PostgreSQL creadas/verificadas")
    
    # Configurar Qdrant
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
            logger.info(f"✅ Colección Qdrant '{COLLECTION_NAME}' existe ({collection_info.points_count} docs)")
            
    except Exception as e:
        logger.error(f"❌ Error configurando Qdrant: {e}")

# === Endpoints ===

@app.get("/")
def root():
    """Información del API"""
    return {
        "message": "Test RAG API - OpenAI Compatible",
        "version": "0.2.0",
        "provider": API_PROVIDER,
        "models": {
            "chat": CHAT_MODEL,
            "embedding": EMBEDDING_MODEL
        },
        "vector_size": VECTOR_SIZE,
        "docs": "/docs"
    }

@app.get("/health", response_model=HealthResponse)
async def health(db: Session = Depends(get_db)):
    """Health check completo"""
    health_status = {
        "api": "ok",
        "postgres": "error",
        "qdrant": "error",
        "llm_provider": "error",
        "config": {
            "provider": API_PROVIDER,
            "base_url": API_BASE_URL,
            "chat_model": CHAT_MODEL,
            "embedding_model": EMBEDDING_MODEL
        }
    }
    
    # Test PostgreSQL
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
        health_status["postgres"] = "ok"
    except Exception as e:
        health_status["postgres"] = str(e)
    
    # Test Qdrant
    try:
        qdrant.get_collections()
        health_status["qdrant"] = "ok"
    except Exception as e:
        health_status["qdrant"] = str(e)
    
    # Test LLM Provider
    try:
        # Test simple de embedding
        await get_embedding("health check")
        health_status["llm_provider"] = "ok"
    except Exception as e:
        health_status["llm_provider"] = str(e)
    
    return health_status

@app.post("/documents")
async def add_document(doc: Document):
    """
    Añadir documento a Qdrant.
    El texto se vectoriza usando el embedding model configurado.
    """
    try:
        logger.info(f"📄 Añadiendo documento: '{doc.text[:50]}...'")
        
        # Generar embedding
        embedding = await get_embedding(doc.text)
        
        # Generar ID único
        point_id = abs(hash(doc.text)) % (10 ** 8)
        
        # Guardar en Qdrant
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[PointStruct(
                id=point_id,
                vector=embedding,
                payload={"text": doc.text}
            )]
        )
        
        logger.info(f"✅ Documento guardado con ID: {point_id}")
        
        return {
            "status": "ok",
            "id": point_id,
            "text": doc.text,
            "embedding_size": len(embedding),
            "model_used": EMBEDDING_MODEL
        }
        
    except Exception as e:
        logger.error(f"❌ Error añadiendo documento: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_documents(query: Query, db: Session = Depends(get_db)):
    """
    Realizar query RAG usando chat completion.
    
    Flujo:
    1. Vectorizar pregunta
    2. Buscar documentos relevantes en Qdrant
    3. Construir prompt con contexto
    4. Generar respuesta con LLM
    5. Guardar en PostgreSQL
    """
    try:
        logger.info(f"❓ Query recibida: '{query.question}'")
        
        # 1. Generar embedding de la pregunta
        query_embedding = await get_embedding(query.question)
        
        # 2. Buscar en Qdrant
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            limit=RAG_TOP_K
        ).points
        
        logger.info(f"🔍 Encontrados {len(search_results)} documentos")
        
        # Log de scores
        for i, point in enumerate(search_results):
            logger.info(f"  [{i+1}] Score: {point.score:.4f} - '{point.payload['text'][:50]}...'")
        
        # 3. Decidir si usar RAG o respuesta directa
        use_rag = (
            len(search_results) > 0 and 
            search_results[0].score >= RAG_RELEVANCE_THRESHOLD
        )
        
        if not use_rag:
            logger.info("⚠️  Sin documentos relevantes, respuesta sin contexto")
            
            # Respuesta sin contexto
            messages = [
                {
                    "role": "system",
                    "content": "Eres un asistente útil que responde preguntas de forma concisa."
                },
                {
                    "role": "user",
                    "content": query.question
                }
            ]
            
            answer = await generate_chat_completion(messages)
            sources = []
            
        else:
            logger.info(f"✅ Usando RAG con {len(search_results)} documentos")
            
            # Construir contexto
            context = "\n\n".join([
                f"[Documento {i+1}]:\n{point.payload['text']}"
                for i, point in enumerate(search_results)
            ])
            
            # Prompt con contexto RAG
            messages = [
                {
                    "role": "system",
                    "content": (
                        "Eres un asistente que responde preguntas basándose ÚNICAMENTE en el contexto proporcionado. "
                        "Si el contexto no contiene la información necesaria, di claramente que no tienes esa información. "
                        "Sé conciso y preciso."
                    )
                },
                {
                    "role": "user",
                    "content": f"Contexto:\n{context}\n\nPregunta: {query.question}"
                }
            ]
            
            answer = await generate_chat_completion(messages)
            sources = [point.payload["text"] for point in search_results]
        
        # 4. Guardar en PostgreSQL
        query_record = QueryHistory(
            question=query.question,
            answer=answer,
            sources=sources,
            model_used=CHAT_MODEL
        )
        db.add(query_record)
        db.commit()
        db.refresh(query_record)
        
        logger.info(f"💾 Query guardada en DB con ID: {query_record.id}")
        
        return {
            "id": query_record.id,
            "question": query.question,
            "answer": answer,
            "sources": sources,
            "sources_count": len(sources),
            "model_used": CHAT_MODEL,
            "saved_to_db": True
        }
        
    except Exception as e:
        logger.error(f"❌ Error en query: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history")
def get_history(limit: int = 10, db: Session = Depends(get_db)):
    """Obtener historial de queries"""
    history = db.query(QueryHistory)\
        .order_by(QueryHistory.created_at.desc())\
        .limit(limit)\
        .all()
    
    return {
        "total": len(history),
        "queries": [
            {
                "id": q.id,
                "question": q.question,
                "answer": q.answer,
                "sources_count": len(q.sources) if q.sources else 0,
                "model": q.model_used,
                "created_at": q.created_at.isoformat()
            }
            for q in history
        ]
    }

@app.get("/history/{query_id}")
def get_query_detail(query_id: int, db: Session = Depends(get_db)):
    """Obtener detalle de una query específica"""
    query = db.query(QueryHistory).filter(QueryHistory.id == query_id).first()
    if not query:
        raise HTTPException(status_code=404, detail="Query not found")
    
    return {
        "id": query.id,
        "question": query.question,
        "answer": query.answer,
        "sources": query.sources,
        "model": query.model_used,
        "created_at": query.create_at.isoformat()
    }

# === Endpoints de Debug ===

@app.get("/debug/documents")
async def debug_documents():
    """Ver todos los documentos en Qdrant"""
    try:
        collection_info = qdrant.get_collection(COLLECTION_NAME)
        
        points, _ = qdrant.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            with_payload=True,
            with_vectors=False
        )
        
        return {
            "collection": COLLECTION_NAME,
            "total_points": collection_info.points_count,
            "vector_size": VECTOR_SIZE,
            "documents": [
                {
                    "id": point.id,
                    "text": point.payload.get("text", "")
                }
                for point in points
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/debug/documents")
async def clear_documents():
    """Borrar todos los documentos de Qdrant"""
    try:
        qdrant.delete_collection(COLLECTION_NAME)
        qdrant.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
        )
        logger.info(f"🗑️  Colección '{COLLECTION_NAME}' limpiada y recreada")
        return {
            "status": "ok",
            "message": f"Collection '{COLLECTION_NAME}' cleared and recreated"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/debug/config")
async def debug_config():
    """Ver configuración actual"""
    return {
        "provider": API_PROVIDER,
        "api_base_url": API_BASE_URL,
        "chat_model": CHAT_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "vector_size": VECTOR_SIZE,
        "collection_name": COLLECTION_NAME,
        "rag_top_k": RAG_TOP_K,
        "rag_threshold": RAG_RELEVANCE_THRESHOLD
    }