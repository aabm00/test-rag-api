"""Tests for document endpoints"""
import pytest
from fastapi import status


class TestDocumentEndpoints:
    """Test document management endpoints"""
    
    def test_add_document_success(self, client, auth_headers, mock_ollama_embedding, mock_qdrant):
        """Test adding a document successfully"""
        response = client.post(
            "/documents",
            json={"text": "This is a test document about Python programming."},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "id" in data
        assert "user_id" in data
        assert data["text"] == "This is a test document about Python programming."
    
    def test_add_document_no_auth(self, client):
        """Test adding document without authentication"""
        response = client.post(
            "/documents",
            json={"text": "Test document"}
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_add_document_empty_text(self, client, auth_headers):
        """Test adding document with empty text"""
        response = client.post(
            "/documents",
            json={"text": ""},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_add_document_short_text(self, client, auth_headers):
        """Test adding document with text too short"""
        response = client.post(
            "/documents",
            json={"text": "short"},  # Less than 10 characters
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    def test_list_documents(self, client, auth_headers, mock_ollama_embedding, mock_qdrant, db_session):
        """Test listing user's documents"""
        # Add a document first
        from app.models import Document, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        doc = Document(
            user_id=user.id,
            qdrant_id=12345,
            text="Test document content"
        )
        db_session.add(doc)
        db_session.commit()
        
        response = client.get("/documents", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert data[0]["text"] == "Test document content"
    
    def test_delete_document_success(self, client, auth_headers, mock_qdrant, db_session):
        """Test deleting a document"""
        # Add a document first
        from app.models import Document, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        doc = Document(
            user_id=user.id,
            qdrant_id=12345,
            text="Document to delete"
        )
        db_session.add(doc)
        db_session.commit()
        db_session.refresh(doc)
        
        response = client.delete(f"/documents/{doc.id}", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "message" in data or "ok" in str(data).lower()
    
    def test_delete_document_not_found(self, client, auth_headers):
        """Test deleting non-existent document"""
        response = client.delete("/documents/99999", headers=auth_headers)
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
    
    def test_delete_document_no_auth(self, client):
        """Test deleting document without authentication"""
        response = client.delete("/documents/1")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
