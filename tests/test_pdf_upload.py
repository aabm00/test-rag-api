"""Tests for PDF upload functionality"""
import pytest
from fastapi import status
from io import BytesIO
from pypdf import PdfWriter


class TestPDFUpload:
    """Test PDF document upload endpoints"""
    
    def create_test_pdf(self, text="This is a test PDF document with sample content."):
        """Create a simple test PDF in memory"""
        pdf_writer = PdfWriter()
        pdf_writer.add_blank_page(width=200, height=200)
        
        # Note: PdfWriter doesn't directly support text, but we can test with blank PDF
        # In real tests, you'd use reportlab or another library to create PDFs with text
        pdf_buffer = BytesIO()
        pdf_writer.write(pdf_buffer)
        pdf_buffer.seek(0)
        return pdf_buffer
    
    def test_upload_pdf_success(self, client, auth_headers, mock_ollama_embedding, mock_qdrant, monkeypatch):
        """Test successful PDF upload"""
        # Mock PDF text extraction
        class MockPage:
            def extract_text(self):
                return "This is extracted text from a PDF document about Python programming."
        
        class MockPdfReader:
            def __init__(self, *args, **kwargs):
                self.pages = [MockPage(), MockPage()]
        
        import app.main
        monkeypatch.setattr(app.main, "PdfReader", MockPdfReader)
        
        # Create a simple file
        pdf_content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\n%%EOF"
        
        response = client.post(
            "/documents/upload",
            files={"file": ("test.pdf", BytesIO(pdf_content), "application/pdf")},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "id" in data
        assert data["filename"] == "test.pdf"
        assert "text" in data
    
    def test_upload_pdf_no_auth(self, client):
        """Test uploading PDF without authentication"""
        pdf_content = b"%PDF-1.4\n%%EOF"
        
        response = client.post(
            "/documents/upload",
            files={"file": ("test.pdf", BytesIO(pdf_content), "application/pdf")}
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
    
    def test_upload_non_pdf_file(self, client, auth_headers):
        """Test uploading non-PDF file"""
        txt_content = b"This is a text file"
        
        response = client.post(
            "/documents/upload",
            files={"file": ("test.txt", BytesIO(txt_content), "text/plain")},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "PDF" in response.json()["detail"]
    
    def test_upload_empty_pdf(self, client, auth_headers, monkeypatch):
        """Test uploading PDF with no extractable text"""
        class MockPage:
            def extract_text(self):
                return ""
        
        class MockPdfReader:
            def __init__(self, *args, **kwargs):
                self.pages = [MockPage()]
        
        import app.main
        monkeypatch.setattr(app.main, "PdfReader", MockPdfReader)
        
        pdf_content = b"%PDF-1.4\n%%EOF"
        
        response = client.post(
            "/documents/upload",
            files={"file": ("empty.pdf", BytesIO(pdf_content), "application/pdf")},
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "extraer texto" in response.json()["detail"].lower()
    
    def test_list_documents_includes_pdf(self, client, auth_headers, mock_qdrant, db_session):
        """Test that list documents includes PDF files"""
        from app.models import Document, User
        
        user = db_session.query(User).filter(User.email == "test@example.com").first()
        
        # Add a PDF document
        doc = Document(
            user_id=user.id,
            qdrant_id=54321,
            text="PDF content extracted",
            filename="sample.pdf"
        )
        db_session.add(doc)
        db_session.commit()
        
        response = client.get("/documents", headers=auth_headers)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        
        # Find our PDF document
        pdf_docs = [d for d in data if d.get("filename") == "sample.pdf"]
        assert len(pdf_docs) > 0
        assert pdf_docs[0]["filename"] == "sample.pdf"
