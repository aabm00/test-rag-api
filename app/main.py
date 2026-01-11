from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sqlalchemy.orm import Session
import os
from dotenv import load_dotenv

from app.database import get_db, engine
from app.models import Base, QueryHistory

from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

app = FastAPI(title="Test RAG API with PostgreSQL")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Puerto default de Vite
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

@app.on_event("startup")
async def startup():
    # Crear tablas en PostgreSQL
    Base.metadata.create_all(bind=engine)
    print("✅ Tablas PostgreSQL creadas/verificadas")
    
    # Configurar Qdrant
    try:
        collections = qdrant.get_collections().collections
        collection_exists = any(col.name == COLLECTION_NAME for col in collections)
        
        if not collection_exists:
            qdrant.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            print(f"✅ Colección Qdrant '{COLLECTION_NAME}' creada")
        else:
            print(f"✅ Colección Qdrant '{COLLECTION_NAME}' ya existe")
    except Exception as e:
        print(f"❌ Error configurando Qdrant: {e}")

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
    
    # Test Ollama
    try:
        response = httpx.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        if response.status_code == 200:
            health_status["ollama"] = "ok"
    except Exception as e:
        health_status["ollama"] = str(e)
    
    return health_status

@app.post("/documents")
async def add_document(doc: Document):
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/embed",
                json={"model": OLLAMA_MODEL, "input": doc.text},
                timeout=30
            )
            result = response.json()
            embedding = result["embeddings"][0] if "embeddings" in result else result["embedding"]
        
        if len(embedding) != VECTOR_SIZE:
            raise HTTPException(
                status_code=500,
                detail=f"Embedding size mismatch: expected {VECTOR_SIZE}, got {len(embedding)}"
            )
        
        point_id = hash(doc.text) % (10 ** 8)
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[PointStruct(id=point_id, vector=embedding, payload={"text": doc.text})]
        )
        
        return {"status": "ok", "id": point_id, "text": doc.text, "embedding_size": len(embedding)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_documents(query: Query, db: Session = Depends(get_db)):
    try:
        # Generar embedding
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/embeddings",
                json={"model": OLLAMA_MODEL, "prompt": query.question},
            )
            result = response.json()
            query_embedding = result["embeddings"][0] if "embeddings" in result else result["embedding"]
        
        # Buscar en Qdrant
        from qdrant_client.models import SearchRequest
        
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            limit=3
        ).points
        
        # MEJORA: Si no hay documentos relevantes, responder directamente
        if not search_results or (search_results and search_results[0].score < 0.5):
            # Respuesta directa sin contexto
            prompt = f"Pregunta: {query.question}\n\nRespuesta breve:"
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OLLAMA_HOST}/api/generate",
                    json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                )
                answer = response.json()["response"]
            
            sources = []
        else:
            # RAG con contexto
            context = "\n".join([point.payload["text"] for point in search_results])
            prompt = f"Contexto:\n{context}\n\nPregunta: {query.question}\n\nRespuesta breve basada en el contexto:"
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{OLLAMA_HOST}/api/generate",
                    json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                )
                answer = response.json()["response"]
            
            sources = [point.payload["text"] for point in search_results]
        
        # Guardar en PostgreSQL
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
            "saved_to_db": True
        }
    except Exception as e:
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

# endpoint de test temporal

@app.get("/test-ollama")
async def test_ollama():
    """Test para ver qué responde Ollama exactamente"""
    async with httpx.AsyncClient(timeout=120.0) as client:  # 2 minutos
        # Test /api/embeddings (API correcta de Ollama)
        response = await client.post(
            f"{OLLAMA_HOST}/api/embeddings",
            json={"model": OLLAMA_MODEL, "prompt": "test"},
        )
        
        return {
            "embeddings_response": response.json()
        }