# 📄 PDF Upload Feature

## Overview

PDF upload functionality has been successfully implemented for both frontend and backend.

## ✅ Backend Implementation

### New Dependencies
- `pypdf==6.6.0` - PDF text extraction
- `python-multipart` - File upload support (already installed)

### New Endpoint

**POST /documents/upload**
- Accepts PDF files via multipart/form-data
- Extracts text from all pages
- Generates embeddings
- Stores in both Qdrant (vectors) and PostgreSQL (text + metadata)
- Requires authentication (JWT)

**Features:**
- ✅ PDF validation (only .pdf files accepted)
- ✅ Multi-page text extraction
- ✅ Error handling for empty/corrupted PDFs
- ✅ Stores original filename
- ✅ Text content limitation (10k chars for embedding)

### Code Changes

**app/main.py:**
- Added `pypdf` and `io` imports
- Added `UploadFile` and `File` from FastAPI
- New `/documents/upload` endpoint
- Updated `/documents` to include `filename` field

### Database Schema

The `Document` model already had a `filename` field:
```python
filename = Column(String, nullable=True)
```

No migration needed.

## ✅ Frontend Implementation

### New Features

**UI Changes:**
- Mode selector toggle (📝 Texto / 📄 PDF)
- File input for PDF selection
- File selection feedback
- Conditional button text

**Code Changes (App.vue):**
- Added `selectedFile` ref
- Added `uploadMode` ref ('text' or 'pdf')
- New `handleFileSelect` function
- Updated `addDocument` to handle both modes
- FormData API for PDF upload

**CSS Additions:**
- `.upload-mode-selector` - Toggle buttons styling
- `.mode-btn` - Individual button styling
- `.pdf-upload` - File upload area styling
- `.file-input` - File input styling
- `.file-selected` - Selected file indicator

## ✅ Tests

### New Test File: `tests/test_pdf_upload.py`

**5 new tests (35 total):**
1. ✅ `test_upload_pdf_success` - Successful PDF upload
2. ✅ `test_upload_pdf_no_auth` - Requires authentication
3. ✅ `test_upload_non_pdf_file` - Rejects non-PDF files
4. ✅ `test_upload_empty_pdf` - Handles empty PDFs
5. ✅ `test_list_documents_includes_pdf` - Lists PDF documents

**Test Results:**
```
35 passed, 72 warnings in 12.03s
```

## 📚 Documentation Updates

### README.md
- ✅ Added PDF upload endpoint documentation
- ✅ Updated API endpoints table of contents
- ✅ Added curl examples
- ✅ Listed features and characteristics

### README_TESTS.md
- ✅ Updated test count (30 → 35)
- ✅ Added PDF upload test section
- ✅ Updated test structure documentation

## 🚀 How to Use

### Backend

```bash
# Install new dependency (already done)
cd /mnt/c/dev/workspace/ia/test-rag-api
uv sync

# Run backend
uv run uvicorn app.main:app --reload
```

### Frontend

```bash
# Frontend (no new dependencies needed)
cd /mnt/c/dev/workspace/frontend/test-rag-frontend
npm run dev
```

### Upload PDF via Frontend

1. Login/Register
2. Go to "📄 Agregar Documentos" tab
3. Click "📄 PDF" button
4. Select a PDF file
5. Click "Subir PDF"

### Upload PDF via curl

```bash
# Get token first
TOKEN=$(curl -X POST http://localhost:8000/auth/login \
  -d "username=user@example.com&password=yourpassword" \
  | jq -r '.access_token')

# Upload PDF
curl -X POST http://localhost:8000/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@document.pdf"
```

## 🧪 Testing

```bash
# Run all tests
cd /mnt/c/dev/workspace/ia/test-rag-api
uv run pytest -v

# Run only PDF tests
uv run pytest tests/test_pdf_upload.py -v
```

## ⚙️ Technical Details

### Text Extraction Process

1. File received as `UploadFile`
2. Read into BytesIO buffer
3. Parse with `pypdf.PdfReader`
4. Extract text from each page
5. Concatenate all pages with newlines
6. Validate text is not empty
7. Generate embedding (first 10k chars)
8. Store in Qdrant + PostgreSQL

### Limitations

- Maximum 10,000 characters used for embedding generation
- Full text is stored (no limit in DB)
- PDF must contain extractable text (no OCR for images)
- File size limited by FastAPI default (16MB)

## 🎯 Next Steps (Optional Enhancements)

- [ ] Add progress bar for large files
- [ ] Support for multiple file upload
- [ ] OCR for scanned PDFs (using pytesseract)
- [ ] Preview PDF before upload
- [ ] Document chunking for large PDFs
- [ ] Download original PDF functionality

## ✨ Summary

**Files Modified:**
- `/mnt/c/dev/workspace/ia/test-rag-api/app/main.py`
- `/mnt/c/dev/workspace/ia/test-rag-api/pyproject.toml`
- `/mnt/c/dev/workspace/ia/test-rag-api/README.md`
- `/mnt/c/dev/workspace/ia/test-rag-api/README_TESTS.md`
- `/mnt/c/dev/workspace/frontend/test-rag-frontend/src/App.vue`

**Files Created:**
- `/mnt/c/dev/workspace/ia/test-rag-api/tests/test_pdf_upload.py`
- `/mnt/c/dev/workspace/ia/test-rag-api/PDF_UPLOAD_FEATURE.md` (this file)

**Dependencies Added:**
- `pypdf==6.6.0`

**Test Coverage:**
- 35 tests passing (100%)
- 5 new PDF-specific tests
- All existing tests still pass
