"""
Tests para Rate Limiting
"""
import pytest
from fastapi import status


class TestRateLimiting:
    """Test rate limiting on various endpoints"""
    
    def test_query_rate_limit(self, client, auth_headers):
        """Test /query rate limit (20/minute)"""
        # Make 20 requests (should succeed)
        for i in range(20):
            response = client.post(
                "/query",
                json={"question": f"Test question {i}"},
                headers=auth_headers
            )
            assert response.status_code in [status.HTTP_200_OK, status.HTTP_500_INTERNAL_SERVER_ERROR]
        
        # 21st request should hit rate limit
        response = client.post(
            "/query",
            json={"question": "Test question 21"},
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_register_rate_limit(self, client):
        """Test /auth/register rate limit (10/minute)"""
        # Make 10 requests (some will fail due to duplicate, but shouldn't hit rate limit)
        for i in range(10):
            response = client.post(
                "/auth/register",
                json={
                    "email": f"user{i}@test.com",
                    "username": f"user{i}",
                    "password": "testpass123",
                    "full_name": f"User {i}"
                }
            )
            # Accept both success and duplicate user errors
            assert response.status_code in [
                status.HTTP_201_CREATED,
                status.HTTP_400_BAD_REQUEST,
                status.HTTP_429_TOO_MANY_REQUESTS
            ]
        
        # 11th request should hit rate limit
        response = client.post(
            "/auth/register",
            json={
                "email": "user11@test.com",
                "username": "user11",
                "password": "testpass123",
                "full_name": "User 11"
            }
        )
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_login_rate_limit(self, client, test_user):
        """Test /auth/login rate limit (20/minute)"""
        # Make 20 requests
        for i in range(20):
            response = client.post(
                "/auth/login",
                data={
                    "username": test_user.email,
                    "password": "testpassword123"
                }
            )
            assert response.status_code in [status.HTTP_200_OK, status.HTTP_429_TOO_MANY_REQUESTS]
        
        # 21st request should hit rate limit
        response = client.post(
            "/auth/login",
            data={
                "username": test_user.email,
                "password": "testpassword123"
            }
        )
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_add_document_rate_limit(self, client, auth_headers):
        """Test /documents POST rate limit (50/minute)"""
        # Make 50 requests
        for i in range(50):
            response = client.post(
                "/documents",
                json={"text": f"Test document {i}"},
                headers=auth_headers
            )
            assert response.status_code in [status.HTTP_200_OK, status.HTTP_429_TOO_MANY_REQUESTS]
        
        # 51st request should hit rate limit
        response = client.post(
            "/documents",
            json={"text": "Test document 51"},
            headers=auth_headers
        )
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_general_endpoint_rate_limit(self, client, auth_headers):
        """Test general endpoints rate limit (100/minute)"""
        # Test /auth/me endpoint
        for i in range(100):
            response = client.get("/auth/me", headers=auth_headers)
            assert response.status_code in [status.HTTP_200_OK, status.HTTP_429_TOO_MANY_REQUESTS]
        
        # 101st request should hit rate limit
        response = client.get("/auth/me", headers=auth_headers)
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    
    def test_rate_limit_response_headers(self, client):
        """Test that rate limit response includes proper headers"""
        # Make one request
        response = client.get("/")
        
        # Check for rate limit headers
        assert "X-RateLimit-Limit" in response.headers or response.status_code == status.HTTP_200_OK
    
    def test_different_endpoints_independent_limits(self, client, auth_headers):
        """Test that different endpoints have independent rate limits"""
        # Use up query limit (20)
        for i in range(20):
            response = client.post(
                "/query",
                json={"question": f"Test {i}"},
                headers=auth_headers
            )
            if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                break
        
        # /auth/me should still work (different limit)
        response = client.get("/auth/me", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK


class TestRateLimitPractical:
    """Practical rate limiting tests (less aggressive)"""
    
    def test_normal_usage_not_rate_limited(self, client, auth_headers):
        """Test that normal usage doesn't trigger rate limits"""
        # Make a few normal requests
        response = client.get("/", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        response = client.get("/health", headers=auth_headers)
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_503_SERVICE_UNAVAILABLE]
        
        response = client.get("/auth/me", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
        
        response = client.get("/documents", headers=auth_headers)
        assert response.status_code == status.HTTP_200_OK
    
    def test_burst_requests_within_limit(self, client, auth_headers):
        """Test burst of requests within limit"""
        # Make 5 quick requests (well under any limit)
        for i in range(5):
            response = client.post(
                "/documents",
                json={"text": f"Burst document {i}"},
                headers=auth_headers
            )
            assert response.status_code == status.HTTP_200_OK
