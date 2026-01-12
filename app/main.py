from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv
import logging

from app.database import get_db, engine
from app.models import Base, QueryHistory

from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Test RAG API with PostgreSQL")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Clientes
qdrant = QdrantClient(host=os.getenv("QDRANT_HOST"), port=int(os.getenv("QDRANT_PORT")))
OLLAMA_HOST = os.getenv("OLLAMA_HOST")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL")

COLLECTION_NAME = "test_docs"
VECTOR_SIZE = 3584

class Document(BaseModel):
    text: str

class Query(BaseModel):
    question: str

async def get_embedding(text: str) -> list[float]:
    """
    Función helper para obtener embeddings de Ollama de forma consistente.
    Usa /api/embed que es el endpoint correcto.
    """
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/embed",
                json={"model": OLLAMA_MODEL, "input": text}
            )
            response.raise_for_status()
            result = response.json()
            
            # Ollama devuelve {"embeddings": [[vector]]}
            if "embeddings" in result and len(result["embeddings"]) > 0:
                embedding = result["embeddings"][0]
                logger.info(f"✅ Embedding generado: {len(embedding)} dimensiones")
                return embedding
            else:
                raise ValueError(f"Respuesta inesperada de Ollama: {result}")
    except Exception as e:
        logger.error(f"❌ Error generando embedding: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating embedding: {str(e)}")

@app.on_event("startup")
async def startup():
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
            logger.info(f"✅ Colección Qdrant '{COLLECTION_NAME}' ya existe")
            
            # Verificar cantidad de documentos
            collection_info = qdrant.get_collection(COLLECTION_NAME)
            logger.info(f"📊 Documentos en Qdrant: {collection_info.points_count}")
    except Exception as e:
        logger.error(f"❌ Error configurando Qdrant: {e}")

@app.get("/")
def root():
    return {
        "message": "Test RAG API con PostgreSQL",
        "stack": "FastAPI + PostgreSQL + Qdrant + Ollama",
        "model": OLLAMA_MODEL,
        "vector_size": VECTOR_SIZE
    }

@app.get("/health")
def health(db: Session = Depends(get_db)):
    health_status = {"api": "ok", "postgres": "error", "qdrant": "error", "ollama": "error"}
    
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
        response = httpx.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        if response.status_code == 200:
            health_status["ollama"] = "ok"
    except Exception as e:
        health_status["ollama"] = str(e)
    
    return health_status

@app.post("/documents")
async def add_document(doc: Document):
    """
    Añadir documento a Qdrant.
    Ahora usa get_embedding() consistentemente.
    """
    try:
        logger.info(f"📄 Añadiendo documento: '{doc.text[:50]}...'")
        
        # Generar embedding usando función helper
        embedding = await get_embedding(doc.text)
        
        if len(embedding) != VECTOR_SIZE:
            raise HTTPException(
                status_code=500,
                detail=f"Embedding size mismatch: expected {VECTOR_SIZE}, got {len(embedding)}"
            )
        
        # Generar ID único basado en el contenido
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
            "embedding_size": len(embedding)
        }
    except Exception as e:
        logger.error(f"❌ Error añadiendo documento: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_documents(query: Query, db: Session = Depends(get_db)):
    """
    Realizar query RAG.
    Mejorado con:
    - Embedding consistente
    - Mejor threshold de relevancia
    - Logging detallado
    """
    try:
        logger.info(f"❓ Query recibida: '{query.question}'")
        
        # 1. Generar embedding de la pregunta
        query_embedding = await get_embedding(query.question)
        logger.info(f"✅ Embedding de query generado: {len(query_embedding)} dims")
        
        # 2. Buscar en Qdrant
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            limit=3
        ).points
        
        logger.info(f"🔍 Resultados encontrados: {len(search_results)}")
        
        # Log de scores
        for i, point in enumerate(search_results):
            logger.info(f"  [{i+1}] Score: {point.score:.4f} - Text: '{point.payload['text'][:50]}...'")
        
        # 3. Decidir si usar RAG o respuesta directa
        RELEVANCE_THRESHOLD = 0.3  # Ajustado: 0.3 es más permisivo
        
        if not search_results or (search_results and search_results[0].score < RELEVANCE_THRESHOLD):
            logger.info("⚠️  No hay documentos relevantes, respuesta sin contexto")
            
            # Respuesta directa sin contexto
            prompt = f"Pregunta: {query.question}\n\nRespuesta breve:"
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OLLAMA_HOST}/api/generate",
                    json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
                )
                answer = response.json()["response"]
            
            sources = []
        else:
            logger.info(f"✅ Usando RAG con {len(search_results)} documentos")
            
            # RAG con contexto
            context = "\n\n".join([
                f"[Documento {i+1}]:\n{point.payload['text']}"
                for i, point in enumerate(search_results)
            ])
            
            prompt = f"""Contexto relevante:
{context}

Pregunta: {query.question}

Instrucciones: Responde basándote ÚNICAMENTE en el contexto proporcionado. Si el contexto no contiene la información, di "No tengo información sobre eso en los documentos proporcionados."

Respuesta:"""
            
            logger.info(f"📝 Prompt enviado a Ollama:\n{prompt[:200]}...")
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OLLAMA_HOST}/api/generate",
                    json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
                )
                answer = response.json()["response"]
            
            sources = [point.payload["text"] for point in search_results]
        
        logger.info(f"💬 Respuesta generada: '{answer[:100]}...'")
        
        # 4. Guardar en PostgreSQL
        query_record = QueryHistory(
            question=query.question,
            answer=answer,
            sources=sources,
            model_used=OLLAMA_MODEL
        )
        db.add(query_record)
        db.commit()
        db.refresh(query_record)
        
        return {
            "id": query_record.id,
            "question": query.question,
            "answer": answer,
            "sources": sources,
            "sources_count": len(sources),
            "saved_to_db": True
        }
    except Exception as e:
        logger.error(f"❌ Error en query: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history")
def get_history(limit: int = 10, db: Session = Depends(get_db)):
    """Obtener historial de queries"""
    history = db.query(QueryHistory).order_by(QueryHistory.created_at.desc()).limit(limit).all()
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
        "created_at": query.created_at.isoformat()
    }

# 🧪 Endpoints de debug/testing

@app.get("/debug/documents")
def debug_documents():
    """Ver todos los documentos en Qdrant"""
    try:
        collection_info = qdrant.get_collection(COLLECTION_NAME)
        
        # Scroll para obtener todos los puntos
        points, _ = qdrant.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            with_payload=True,
            with_vectors=False
        )
        
        return {
            "collection": COLLECTION_NAME,
            "total_points": collection_info.points_count,
            "documents": [
                {
                    "id": point.id,
                    "text": point.payload.get("text", "")[:100] + "..."
                }
                for point in points
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/debug/documents")
def clear_documents():
    """Borrar todos los documentos de Qdrant (útil para testing)"""
    try:
        qdrant.delete_collection(COLLECTION_NAME)
        qdrant.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
        )
        logger.info("🗑️  Colección limpiada y recreada")
        return {"status": "ok", "message": "Collection cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/test-ollama")
async def test_ollama():
    """Test para verificar endpoints de Ollama"""
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            # Test /api/embed
            embed_response = await client.post(
                f"{OLLAMA_HOST}/api/embed",
                json={"model": OLLAMA_MODEL, "input": "test embedding"}
            )
            
            # Test /api/generate
            gen_response = await client.post(
                f"{OLLAMA_HOST}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": "Say hello", "stream": False}
            )
            
            return {
                "embed_endpoint": {
                    "status": embed_response.status_code,
                    "response": embed_response.json()
                },
                "generate_endpoint": {
                    "status": gen_response.status_code,
                    "response": gen_response.json()
                }
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))