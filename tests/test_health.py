"""Tests for health and info endpoints"""
import pytest
from fastapi import status


class TestHealthEndpoints:
    """Test health check and API info endpoints"""
    
    def test_root_endpoint(self, client):
        """Test root endpoint returns API info"""
        response = client.get("/")
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "message" in data or "name" in data
        assert "version" in data
        assert "Test RAG API" in str(data)
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get("/health")
        
        # Health check may fail in test environment (no real services)
        # Just verify endpoint exists
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_503_SERVICE_UNAVAILABLE]
        data = response.json()
        assert "api" in data or "status" in data
