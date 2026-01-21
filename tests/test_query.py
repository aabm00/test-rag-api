"""Tests for query/RAG endpoints"""
import pytest
from fastapi import status


class TestQueryEndpoints:
    """Test query and RAG functionality"""
    
    def test_query_success(self, client, auth_headers, mock_ollama_embedding, mock_ollama_chat, mock_qdrant):
        """Test successful query with RAG"""
        response = client.post(
            "/query",
            json={"question": "What is Python?"},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "id" in data
        assert "question" in data
        assert "answer" in data
        assert data["question"] == "What is Python?"
        assert isinstance(data["answer"], str)
        assert len(data["answer"]) > 0
    
    def test_query_no_auth(self, client):
        """Test query without authentication"""
        response = client.post(
            "/query",
            json={"question": "What is Python?"}
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_query_empty_question(self, client, auth_headers):
        """Test query with empty question"""
        response = client.post(
            "/query",
            json={"question": ""},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_query_short_question(self, client, auth_headers):
        """Test query with question too short"""
        response = client.post(
            "/query",
            json={"question": "Hi"},  # Less than 3 characters
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_get_history(self, client, auth_headers, db_session):
        """Test getting query history"""
        # Add a query to history
        from app.models import QueryHistory, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        query = QueryHistory(
            user_id=user.id,
            question="Test question?",
            answer="Test answer",
            sources=["source1", "source2"],
            model_used="qwen2.5:7b"
        )
        db_session.add(query)
        db_session.commit()
        
        response = client.get("/history", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert data[0]["question"] == "Test question?"
        assert data[0]["answer"] == "Test answer"
    
    def test_get_history_with_limit(self, client, auth_headers, db_session):
        """Test getting history with limit parameter"""
        # Add multiple queries
        from app.models import QueryHistory, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        for i in range(5):
            query = QueryHistory(
                user_id=user.id,
                question=f"Question {i}?",
                answer=f"Answer {i}",
                sources=[],
                model_used="qwen2.5:7b"
            )
            db_session.add(query)
        db_session.commit()
        
        response = client.get("/history?limit=3", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert len(data) == 3
    
    def test_get_history_no_auth(self, client):
        """Test getting history without authentication"""
        response = client.get("/history")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_get_query_detail(self, client, auth_headers, db_session):
        """Test getting specific query detail"""
        # Add a query
        from app.models import QueryHistory, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        query = QueryHistory(
            user_id=user.id,
            question="Specific question?",
            answer="Specific answer",
            sources=["source1"],
            model_used="qwen2.5:7b"
        )
        db_session.add(query)
        db_session.commit()
        db_session.refresh(query)
        
        response = client.get(f"/history/{query.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["id"] == query.id
        assert data["question"] == "Specific question?"
    
    def test_get_query_detail_not_found(self, client, auth_headers):
        """Test getting non-existent query"""
        response = client.get("/history/99999", headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
