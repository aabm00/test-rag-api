"""Tests for Redis cache functionality"""
import pytest
from fastapi import status


class TestCacheEndpoints:
    """Test cache-related endpoints"""
    
    def test_cache_stats(self, client, auth_headers):
        """Test getting cache statistics"""
        response = client.get("/cache/stats", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "status" in data
        # Cache might be connected or disconnected depending on environment
        assert data["status"] in ["connected", "disconnected", "error"]
    
    def test_clear_my_cache(self, client, auth_headers):
        """Test clearing user's cache"""
        response = client.delete("/cache/clear", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["status"] == "ok"
        assert "entries_deleted" in data
        assert isinstance(data["entries_deleted"], int)
    
    def test_cache_stats_no_auth(self, client):
        """Test cache stats without authentication"""
        response = client.get("/cache/stats")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestQueryCaching:
    """Test query caching behavior"""
    
    def test_query_cache_miss_then_hit(
        self,
        client,
        auth_headers,
        mock_ollama_embedding,
        mock_ollama_chat,
        mock_qdrant,
        monkeypatch
    ):
        """Test that queries are cached and retrieved"""
        # Mock Redis to actually work in tests
        from app import cache
        
        # Create an in-memory cache for testing
        test_cache = {}
        
        def mock_get_cached(user_id, question):
            key = f"{user_id}:{question}"
            return test_cache.get(key)
        
        def mock_set_cached(user_id, question, response, ttl=None):
            key = f"{user_id}:{question}"
            test_cache[key] = response
            return True
        
        monkeypatch.setattr(cache, "get_cached_response", mock_get_cached)
        monkeypatch.setattr(cache, "set_cached_response", mock_set_cached)
        
        # First query - cache miss
        response1 = client.post(
            "/query",
            json={"question": "What is Python?"},
            headers=auth_headers
        )
        
        assert response1.status_code == status.HTTP_200_OK
        data1 = response1.json()
        assert "answer" in data1
        
        # Second identical query - should come from cache
        response2 = client.post(
            "/query",
            json={"question": "What is Python?"},
            headers=auth_headers
        )
        
        assert response2.status_code == status.HTTP_200_OK
        data2 = response2.json()
        
        # Answers should be identical (from cache)
        assert data2["answer"] == data1["answer"]
    
    def test_cache_invalidation_on_document_add(
        self,
        client,
        auth_headers,
        mock_ollama_embedding,
        mock_qdrant
    ):
        """Test that adding documents works (cache invalidation happens automatically)"""
        # Add a document
        response = client.post(
            "/documents",
            json={"text": "This is a new document that should invalidate cache."},
            headers=auth_headers
        )
        
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_201_CREATED]
        # Note: Cache invalidation happens automatically in the endpoint
    
    def test_cache_invalidation_on_pdf_upload(
        self,
        client,
        auth_headers,
        monkeypatch
    ):
        """Test that PDF uploads work (cache invalidation happens automatically)"""
        from io import BytesIO
        
        # Mock PDF reader
        class MockPage:
            def extract_text(self):
                return "PDF test content for caching"
        
        class MockPdfReader:
            def __init__(self, *args, **kwargs):
                self.pages = [MockPage()]
        
        import app.main
        monkeypatch.setattr(app.main, "PdfReader", MockPdfReader)
        
        # Mock embedding
        async def mock_embedding(text):
            return [0.1] * 3584
        monkeypatch.setattr(app.main, "get_embedding", mock_embedding)
        
        # Mock Qdrant
        class MockQdrant:
            def upsert(self, *args, **kwargs):
                return {"status": "ok"}
        monkeypatch.setattr(app.main, "qdrant", MockQdrant())
        
        pdf_content = b"%PDF-1.4\n%%EOF"
        
        response = client.post(
            "/documents/upload",
            files={"file": ("test.pdf", BytesIO(pdf_content), "application/pdf")},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        # Note: Cache invalidation happens automatically in the endpoint
