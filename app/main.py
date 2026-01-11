from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Test RAG API")

# Clientes
qdrant = QdrantClient(host=os.getenv("QDRANT_HOST"), port=int(os.getenv("QDRANT_PORT")))
OLLAMA_HOST = os.getenv("OLLAMA_HOST")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL")

COLLECTION_NAME = "test_docs"
VECTOR_SIZE = 3584  # qwen2.5:7b dimension

class Document(BaseModel):
    text: str

class Query(BaseModel):
    question: str

@app.on_event("startup")
async def startup():
    try:
        collections = qdrant.get_collections().collections
        collection_exists = any(col.name == COLLECTION_NAME for col in collections)
        
        if collection_exists:
            # Eliminar colección existente con dimensión incorrecta
            qdrant.delete_collection(collection_name=COLLECTION_NAME)
            print(f"🗑️ Colección '{COLLECTION_NAME}' eliminada (dimensión incorrecta)")
        
        # Crear colección nueva
        qdrant.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
        )
        print(f"✅ Colección '{COLLECTION_NAME}' creada con dimensión {VECTOR_SIZE}")
    except Exception as e:
        print(f"❌ Error en startup: {e}")

@app.get("/")
def root():
    return {
        "message": "Test RAG API funcionando",
        "stack": "FastAPI + Qdrant + Ollama",
        "model": OLLAMA_MODEL,
        "vector_size": VECTOR_SIZE
    }

@app.get("/health")
def health():
    health_status = {"api": "ok", "qdrant": "error", "ollama": "error"}
    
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
    try:
        # Generar embedding
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/embeddings",
                json={"model": OLLAMA_MODEL, "prompt": doc.text},
                timeout=30
            )
            embedding = response.json()["embedding"]
        
        # Verificar dimensión
        if len(embedding) != VECTOR_SIZE:
            raise HTTPException(
                status_code=500,
                detail=f"Embedding size mismatch: expected {VECTOR_SIZE}, got {len(embedding)}"
            )
        
        # Guardar en Qdrant
        point_id = hash(doc.text) % (10 ** 8)
        qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[PointStruct(id=point_id, vector=embedding, payload={"text": doc.text})]
        )
        
        return {"status": "ok", "id": point_id, "text": doc.text, "embedding_size": len(embedding)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/query")
async def query_documents(query: Query):
    try:
        # Generar embedding de la pregunta
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/embeddings",
                json={"model": OLLAMA_MODEL, "prompt": query.question},
                timeout=30
            )
            query_embedding = response.json()["embedding"]
        
        # Buscar en Qdrant (método correcto)
        from qdrant_client.models import SearchRequest
        
        search_results = qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            limit=3
        ).points
        
        if not search_results:
            return {
                "question": query.question,
                "answer": "No hay documentos en la base de datos.",
                "sources": []
            }
        
        # Extraer contexto
        context = "\n".join([point.payload["text"] for point in search_results])
        prompt = f"Contexto:\n{context}\n\nPregunta: {query.question}\n\nRespuesta breve y directa:"
        
        # Generar respuesta con Ollama
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{OLLAMA_HOST}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                timeout=60
            )
            answer = response.json()["response"]
        
        return {
            "question": query.question,
            "answer": answer,
            "sources": [point.payload["text"] for point in search_results]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))