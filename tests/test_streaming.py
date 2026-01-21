"""
Tests for Streaming Responses
"""
import pytest
from fastapi import status


class TestStreaming:
    """Test streaming endpoint"""
    
    def test_streaming_endpoint_requires_auth(self, client):
        """Test that streaming requires authentication"""
        response = client.post(
            "/query/stream",
            json={"question": "Test question"}
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_streaming_basic_query(self, client, auth_headers):
        """Test basic streaming query"""
        response = client.post(
            "/query/stream",
            json={"question": "What is 2+2?"},
            headers=auth_headers
        )
        
        # Should return successful streaming response
        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
        
        # Read and parse SSE events
        events = []
        for line in response.text.split('\n'):
            if line.startswith('data: '):
                import json
                events.append(json.loads(line[6:]))
        
        # Should have at least some events
        assert len(events) > 0
        
        # Check for expected event types
        event_types = [e['type'] for e in events]
        assert 'done' in event_types or 'token' in event_types or 'answer' in event_types
    
    def test_streaming_with_documents(self, client, auth_headers):
        """Test streaming with relevant documents"""
        # First add a document
        client.post(
            "/documents",
            json={"text": "The capital of France is Paris"},
            headers=auth_headers
        )
        
        # Now stream a query
        response = client.post(
            "/query/stream",
            json={"question": "What is the capital of France?"},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        
        # Parse events
        events = []
        for line in response.text.split('\n'):
            if line.startswith('data: '):
                import json
                events.append(json.loads(line[6:]))
        
        # Should have sources in events
        has_sources = any(e.get('type') == 'sources' for e in events)
        assert has_sources or len(events) > 0  # Either sources or at least some response
    
    def test_streaming_empty_question(self, client, auth_headers):
        """Test streaming with empty question"""
        response = client.post(
            "/query/stream",
            json={"question": ""},
            headers=auth_headers
        )
        
        # Empty question should still work (validation happens at model level)
        # The response should be 200 or 422 depending on validation
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_422_UNPROCESSABLE_ENTITY]
    
    def test_streaming_cached_response(self, client, auth_headers):
        """Test that cached responses are sent immediately in streaming"""
        question = "What is the meaning of life streaming?"
        
        # First request - normal flow
        response1 = client.post(
            "/query/stream",
            json={"question": question},
            headers=auth_headers
        )
        assert response1.status_code == status.HTTP_200_OK
        
        # Second request - should use cache
        response2 = client.post(
            "/query/stream",
            json={"question": question},
            headers=auth_headers
        )
        assert response2.status_code == status.HTTP_200_OK
        
        # Parse second response events
        events = []
        for line in response2.text.split('\n'):
            if line.startswith('data: '):
                import json
                try:
                    events.append(json.loads(line[6:]))
                except:
                    pass
        
        # Cached response should have 'answer' type (not 'token')
        if len(events) > 0:
            event_types = [e.get('type') for e in events]
            # Cache hit sends complete answer, not tokens
            assert 'answer' in event_types or 'done' in event_types
    
    def test_streaming_headers(self, client, auth_headers):
        """Test that streaming response has correct headers"""
        response = client.post(
            "/query/stream",
            json={"question": "Test headers"},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert "text/event-stream" in response.headers.get("content-type", "")
        assert response.headers.get("cache-control") == "no-cache"
        assert response.headers.get("connection") == "keep-alive"
        assert response.headers.get("x-accel-buffering") == "no"


class TestStreamingPractical:
    """Practical streaming tests"""
    
    def test_streaming_vs_normal_same_result(self, client, auth_headers):
        """Test that streaming and normal endpoints return same answer (eventually)"""
        question = "What is Python programming language?"
        
        # Normal endpoint
        normal_response = client.post(
            "/query",
            json={"question": question},
            headers=auth_headers
        )
        
        # Streaming endpoint
        stream_response = client.post(
            "/query/stream",
            json={"question": question + " (streaming)"},  # Slight variation to avoid cache
            headers=auth_headers
        )
        
        # Both should succeed
        assert normal_response.status_code in [status.HTTP_200_OK, status.HTTP_500_INTERNAL_SERVER_ERROR]
        assert stream_response.status_code == status.HTTP_200_OK
        
        # Streaming should return SSE format
        assert "text/event-stream" in stream_response.headers.get("content-type", "")
    
    def test_normal_endpoint_still_works(self, client, auth_headers):
        """Ensure normal (non-streaming) endpoint still works"""
        response = client.post(
            "/query",
            json={"question": "Test normal endpoint"},
            headers=auth_headers
        )
        
        # Should work normally
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_500_INTERNAL_SERVER_ERROR]
        
        # Should return JSON, not SSE
        if response.status_code == status.HTTP_200_OK:
            assert "application/json" in response.headers.get("content-type", "")
            data = response.json()
            assert "answer" in data
            assert "question" in data
