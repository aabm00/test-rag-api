# 🧪 Testing Guide

## Running Tests

### Run all tests (64 tests)
```bash
uv run pytest
```

### Run with coverage
```bash
uv run pytest --cov=app --cov-report=html
```

### Run specific test file
```bash
uv run pytest tests/test_auth.py
uv run pytest tests/test_pdf_upload.py
```

### Run specific test
```bash
uv run pytest tests/test_auth.py::TestAuthEndpoints::test_register_success
uv run pytest tests/test_pdf_upload.py::TestPDFUpload::test_upload_pdf_success
```

### Run tests in parallel (faster)
```bash
uv run pytest -n auto
```

## Test Coverage

View coverage report:
```bash
uv run pytest --cov=app --cov-report=html
open htmlcov/index.html
```

## Test Structure

```
tests/
├── conftest.py          # Fixtures and test configuration
├── test_auth.py         # Authentication tests
├── test_documents.py    # Document endpoint tests (text)
├── test_pdf_upload.py   # PDF upload tests
├── test_query.py        # Query/RAG tests
└── test_health.py       # Health check tests
```

## Key Fixtures

- `client` - TestClient for making requests
- `db_session` - Test database session (SQLite in-memory)
- `test_user` - Pre-created test user
- `auth_headers` - Authentication headers with valid token
- `mock_ollama_embedding` - Mock Ollama embedding generation
- `mock_ollama_chat` - Mock Ollama chat completion
- `mock_qdrant` - Mock Qdrant vector database

## What's Tested

### Authentication (test_auth.py)
- ✅ User registration (success, duplicates, validation)
- ✅ User login (success, wrong password, nonexistent user)
- ✅ Get current user (with/without token)
- ✅ Token validation

### Documents (test_documents.py)
- ✅ Add text document (success, no auth, validation)
- ✅ List documents
- ✅ Delete document (success, not found, no auth)

### PDF Upload (test_pdf_upload.py)
- ✅ Upload PDF (success, no auth)
- ✅ PDF validation (non-PDF files rejected)
- ✅ Empty PDF handling
- ✅ List documents includes PDFs

### Cache (test_cache.py)
- ✅ Cache statistics endpoint
- ✅ Clear user cache
- ✅ Query caching (cache miss then hit)
- ✅ Cache invalidation on document add
- ✅ Cache invalidation on PDF upload
- ✅ Authentication required for cache endpoints

### Rate Limiting (test_rate_limiting.py)
- ✅ Query endpoint rate limit (20/min)
- ✅ Register endpoint rate limit (10/min)
- ✅ Login endpoint rate limit (20/min)
- ✅ Document add rate limit (50/min)
- ✅ General endpoints rate limit (100/min)
- ✅ Rate limit response headers
- ✅ Independent limits per endpoint
- ✅ Normal usage not rate limited
- ✅ Burst requests within limit

### Streaming (test_streaming.py)
- ✅ Streaming requires authentication
- ✅ Basic streaming query
- ✅ Streaming with documents (RAG)
- ✅ Streaming empty question handling
- ✅ Cached responses in streaming
- ✅ Streaming response headers (SSE)
- ✅ Streaming vs normal same result
- ✅ Normal endpoint still works

### Queries (test_query.py)
- ✅ Query with RAG (success, no auth, validation)
- ✅ Get history (with limit, no auth)
- ✅ Get query detail (success, not found)

### Health (test_health.py)
- ✅ API info endpoint
- ✅ Health check endpoint

## CI/CD Integration

Add to GitHub Actions workflow:

```yaml
- name: Run tests
  run: |
    uv run pytest --cov=app --cov-report=xml
    
- name: Upload coverage
  uses: codecov/codecov-action@v3
```

## Notes

- Tests use SQLite in-memory database (fast, isolated)
- External services (Ollama, Qdrant) are mocked
- Each test runs in isolation with fresh database
- Authentication uses real JWT tokens for accuracy
