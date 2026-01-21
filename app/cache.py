"""Redis cache module for RAG responses"""
import redis
import json
import hashlib
import os
from typing import Optional, Any
import logging

logger = logging.getLogger(__name__)

# Redis configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))  # 1 hour default

# Redis client (singleton)
_redis_client: Optional[redis.Redis] = None


def get_redis_client() -> Optional[redis.Redis]:
    """Get or create Redis client"""
    global _redis_client
    
    if _redis_client is None:
        try:
            _redis_client = redis.Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                db=REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2
            )
            # Test connection
            _redis_client.ping()
            logger.info(f"✅ Redis conectado: {REDIS_HOST}:{REDIS_PORT}")
        except Exception as e:
            logger.warning(f"⚠️  Redis no disponible: {e}")
            _redis_client = None
    
    return _redis_client


def generate_cache_key(user_id: int, question: str, prefix: str = "rag") -> str:
    """Generate cache key from user_id and question"""
    # Normalize question (lowercase, strip whitespace)
    normalized = question.lower().strip()
    
    # Create hash of question
    question_hash = hashlib.md5(normalized.encode()).hexdigest()
    
    return f"{prefix}:user:{user_id}:q:{question_hash}"


def get_cached_response(user_id: int, question: str) -> Optional[dict]:
    """Get cached RAG response"""
    client = get_redis_client()
    if client is None:
        return None
    
    try:
        key = generate_cache_key(user_id, question)
        cached = client.get(key)
        
        if cached:
            logger.info(f"🎯 Cache HIT: {key}")
            return json.loads(cached)
        else:
            logger.info(f"❌ Cache MISS: {key}")
            return None
            
    except Exception as e:
        logger.error(f"❌ Error leyendo cache: {e}")
        return None


def set_cached_response(user_id: int, question: str, response: dict, ttl: int = None) -> bool:
    """Cache RAG response"""
    client = get_redis_client()
    if client is None:
        return False
    
    try:
        key = generate_cache_key(user_id, question)
        ttl = ttl or CACHE_TTL
        
        # Store as JSON
        client.setex(
            key,
            ttl,
            json.dumps(response)
        )
        
        logger.info(f"💾 Cache SET: {key} (TTL: {ttl}s)")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error guardando cache: {e}")
        return False


def invalidate_user_cache(user_id: int) -> int:
    """Invalidate all cache entries for a user"""
    client = get_redis_client()
    if client is None:
        return 0
    
    try:
        pattern = f"rag:user:{user_id}:q:*"
        keys = list(client.scan_iter(match=pattern))
        
        if keys:
            deleted = client.delete(*keys)
            logger.info(f"🗑️  Invalidadas {deleted} entradas de cache para user {user_id}")
            return deleted
        
        return 0
        
    except Exception as e:
        logger.error(f"❌ Error invalidando cache: {e}")
        return 0


def get_cache_stats() -> dict:
    """Get Redis cache statistics"""
    client = get_redis_client()
    if client is None:
        return {"status": "disconnected"}
    
    try:
        info = client.info("stats")
        return {
            "status": "connected",
            "keyspace_hits": info.get("keyspace_hits", 0),
            "keyspace_misses": info.get("keyspace_misses", 0),
            "connected_clients": info.get("connected_clients", 0),
            "used_memory_human": client.info("memory").get("used_memory_human", "N/A")
        }
    except Exception as e:
        logger.error(f"❌ Error obteniendo stats: {e}")
        return {"status": "error", "error": str(e)}
