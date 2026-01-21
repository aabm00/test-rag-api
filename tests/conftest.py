"""Pytest fixtures and configuration"""
import pytest
import os
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Set test environment before importing app
os.environ["TESTING"] = "1"

from app.main import app as fastapi_app
from app.database import get_db
from app.models import Base
from app.auth import get_password_hash

# Test database - in-memory SQLite
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db_session():
    """Create test database and session"""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session, monkeypatch):
    """Create test client with test database"""
    # Override the database engine in app.database module
    import app.database
    import app.main
    
    monkeypatch.setattr(app.database, "engine", engine)
    monkeypatch.setattr(app.database, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(app.main, "engine", engine)
    
    # Mock Qdrant client for startup
    class MockQdrant:
        def get_collections(self):
            class Collections:
                collections = []
            return Collections()
    
    monkeypatch.setattr(app.main, "qdrant", MockQdrant())
    
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    fastapi_app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(fastapi_app) as test_client:
        yield test_client
    
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session):
    """Create a test user"""
    from app.models import User
    
    user = User(
        email="test@example.com",
        username="testuser",
        hashed_password=get_password_hash("testpass123"),
        full_name="Test User",
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(client, test_user):
    """Get authentication headers with valid token"""
    response = client.post(
        "/auth/login",
        data={
            "username": "test@example.com",
            "password": "testpass123"
        }
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def mock_ollama_embedding(monkeypatch):
    """Mock Ollama embedding generation"""
    async def mock_get_embedding(text: str):
        # Return fake embedding vector (3584 dimensions)
        return [0.1] * 3584
    
    import app.main
    monkeypatch.setattr(app.main, "get_embedding", mock_get_embedding)


@pytest.fixture
def mock_ollama_chat(monkeypatch):
    """Mock Ollama chat completion"""
    async def mock_generate_chat_completion(messages):
        return "This is a mocked AI response."
    
    import app.main
    monkeypatch.setattr(app.main, "generate_chat_completion", mock_generate_chat_completion)


@pytest.fixture
def mock_qdrant(monkeypatch):
    """Mock Qdrant client"""
    class MockQdrantClient:
        def __init__(self):
            self.points = []
        
        def upsert(self, collection_name, points):
            self.points.extend(points)
            return {"status": "ok"}
        
        def query_points(self, collection_name, query, query_filter=None, limit=3):
            # Return mock search results
            from qdrant_client.models import ScoredPoint
            
            class MockPoint:
                def __init__(self):
                    self.id = 1
                    self.score = 0.95
                    self.payload = {"text": "Test document content", "user_id": 1, "username": "testuser"}
                    self.version = 1  # Required field
            
            class MockResult:
                points = [MockPoint()]
            
            return MockResult()
    
    mock_client = MockQdrantClient()
    
    import app.main
    monkeypatch.setattr(app.main, "qdrant", mock_client)
    
    return mock_client
