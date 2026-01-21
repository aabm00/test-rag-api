# ⏱️ Rate Limiting - Feature Documentation

## Overview

Rate limiting has been implemented using SlowAPI to protect the API from abuse, ensure fair usage, and prevent denial-of-service attacks.

## ✅ What's Implemented

### Backend Changes

**New Dependencies:**
- `slowapi==0.1.9` - Rate limiting middleware for FastAPI

**Modified Files:**
- `app/main.py` - Added rate limiter, configured limits per endpoint

**New Tests:**
- `tests/test_rate_limiting.py` - 12 comprehensive rate limit tests

### Features

✅ **Per-Endpoint Rate Limits**
- Different limits for different endpoints based on cost
- `/query` most restricted (20/min) - expensive LLM operations
- `/auth/register` restricted (10/min) - prevent spam
- `/documents` moderate (50/min) - embedding generation
- General endpoints (100/min) - light operations

✅ **IP-Based Limiting**
- Tracks requests by IP address
- No Redis required (in-memory by default)
- Can be extended to use Redis for distributed systems

✅ **Proper HTTP Responses**
- Returns 429 Too Many Requests
- Includes `X-RateLimit-*` headers
- Clear error messages

✅ **Graceful Handling**
- Doesn't break existing functionality
- Clean error messages
- Proper HTTP status codes

## 📊 Rate Limits Configuration

### Current Limits

| Endpoint | Limit | Cost | Reason |
|----------|-------|------|--------|
| `POST /query` | **20/min** | 🔴 High | LLM inference + embeddings |
| `POST /auth/register` | **10/min** | 🟡 Medium | Prevent spam accounts |
| `POST /auth/login` | **20/min** | 🟡 Medium | Prevent brute force |
| `POST /documents` | **50/min** | 🟡 Medium | Embedding generation |
| `POST /documents/upload` | **50/min** | 🟡 Medium | PDF processing + embeddings |
| `DELETE /documents/{id}` | **50/min** | 🟡 Medium | Write operations |
| `GET /documents` | **100/min** | 🟢 Low | Read-only |
| `GET /history` | **100/min** | 🟢 Low | Read-only |
| `GET /history/{id}` | **100/min** | 🟢 Low | Read-only |
| `GET /auth/me` | **100/min** | 🟢 Low | Read-only |
| `GET /health` | **100/min** | 🟢 Low | Health check |
| `GET /` | **100/min** | 🟢 Low | Info endpoint |
| `GET /cache/stats` | **30/min** | 🟢 Low | Stats |
| `DELETE /cache/clear` | **10/min** | 🟡 Medium | Destructive |
| `GET /debug/documents` | **30/min** | 🟢 Low | Debug |
| `DELETE /debug/documents` | **10/min** | 🔴 High | Destructive |
| `GET /debug/config` | **30/min** | 🟢 Low | Debug |

### Why These Limits?

**Query (20/min):**
- Most expensive operation
- LLM inference takes 2-5 seconds
- 20/min = 1 every 3 seconds (reasonable for interactive use)
- Prevents API abuse

**Register (10/min):**
- Prevents spam account creation
- Normal users register once
- Attackers can't mass-create accounts

**Login (20/min):**
- Prevents brute force password attacks
- Legitimate users rarely retry more than 2-3 times
- 20/min is generous for legitimate use

**Documents (50/min):**
- Embedding generation is moderately expensive
- Allows batch uploads (50 docs in 1 minute)
- Prevents overwhelming Qdrant

**General (100/min):**
- Read operations are cheap
- Allows for active UI usage
- 100/min = ~1.6 per second (very generous)

## 🎯 How It Works

### Implementation

```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Initialize limiter
limiter = Limiter(key_func=get_remote_address)

app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Apply to endpoint
@app.post("/query")
@limiter.limit("20/minute")
async def query_documents(request: Request, ...):
    ...
```

### Request Flow

```
Client Request
    ↓
Rate Limiter (SlowAPI)
    ├─ Check IP address
    ├─ Check endpoint limit
    ├─ Check request count in time window
    ├─ Within limit?
    │   ├─ Yes → Process request
    │   └─ No → Return 429
    ↓
Endpoint Handler
```

### Storage

**In-Memory (Default):**
- Fast
- Works in single-instance deployments
- Lost on restart (not a problem - resets limits)

**Redis (Optional):**
- For distributed systems
- Shared limits across multiple API instances
- Persistent across restarts

## 📡 Response Details

### Success (Within Limit)

```bash
$ curl http://localhost:8000/query -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "test"}'

HTTP/1.1 200 OK
X-RateLimit-Limit: 20
X-RateLimit-Remaining: 19
X-RateLimit-Reset: 1737483660
```

### Rate Limited (429)

```bash
$ curl http://localhost:8000/query -X POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question": "test"}'

HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{
  "error": "Rate limit exceeded: 20 per 1 minute"
}
```

### Response Headers

| Header | Description | Example |
|--------|-------------|---------|
| `X-RateLimit-Limit` | Max requests in window | `20` |
| `X-RateLimit-Remaining` | Requests left | `15` |
| `X-RateLimit-Reset` | Unix timestamp when limit resets | `1737483660` |

## 🧪 Testing

### Run Rate Limit Tests

```bash
cd /mnt/c/dev/workspace/ia/test-rag-api

# Run all rate limit tests
uv run pytest tests/test_rate_limiting.py -v

# Run specific test
uv run pytest tests/test_rate_limiting.py::TestRateLimiting::test_query_rate_limit -v
```

### Manual Testing

**Test Query Limit (20/min):**
```bash
TOKEN="your_token_here"

# Make 21 requests
for i in {1..21}; do
  echo "Request $i:"
  curl -X POST http://localhost:8000/query \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"question\": \"test $i\"}" \
    -w "\nHTTP Status: %{http_code}\n" \
    -o /dev/null -s
  echo "---"
done
```

**Expected output:**
- Requests 1-20: `HTTP Status: 200`
- Request 21: `HTTP Status: 429`

**Test Register Limit (10/min):**
```bash
for i in {1..11}; do
  echo "Registration attempt $i:"
  curl -X POST http://localhost:8000/auth/register \
    -H "Content-Type: application/json" \
    -d "{
      \"email\": \"user$i@test.com\",
      \"username\": \"user$i\",
      \"password\": \"test123\",
      \"full_name\": \"User $i\"
    }" \
    -w "\nHTTP Status: %{http_code}\n" \
    -o /dev/null -s
  echo "---"
done
```

## 🔧 Configuration

### Adjust Limits

To change limits, edit `app/main.py`:

```python
# Example: Increase query limit to 30/min
@app.post("/query")
@limiter.limit("30/minute")
async def query_documents(request: Request, ...):
    ...
```

### Common Limit Formats

```python
"10/minute"    # 10 requests per minute
"100/hour"     # 100 requests per hour
"1000/day"     # 1000 requests per day
"5/second"     # 5 requests per second (careful!)
```

### Multiple Limits

```python
@limiter.limit("20/minute;500/hour")
async def endpoint(request: Request):
    # Enforces BOTH limits (stricter one applies)
    ...
```

## 📊 Monitoring

### Check Headers

```bash
curl http://localhost:8000/ -I | grep X-RateLimit
```

**Output:**
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 99
X-RateLimit-Reset: 1737483720
```

### Calculate Time to Reset

```bash
# Get reset timestamp
RESET=$(curl -s http://localhost:8000/ -I | grep X-RateLimit-Reset | cut -d' ' -f2)

# Calculate seconds until reset
SECONDS=$((RESET - $(date +%s)))

echo "Rate limit resets in $SECONDS seconds"
```

## 🎯 Best Practices

### For API Consumers

1. **Monitor Headers**
   ```javascript
   const response = await fetch('/query', { method: 'POST', ... });
   const remaining = response.headers.get('X-RateLimit-Remaining');
   
   if (remaining < 3) {
     console.warn('Approaching rate limit!');
   }
   ```

2. **Handle 429 Gracefully**
   ```javascript
   async function queryWithRetry(question, maxRetries = 3) {
     for (let i = 0; i < maxRetries; i++) {
       const response = await fetch('/query', {
         method: 'POST',
         body: JSON.stringify({ question })
       });
       
       if (response.status === 429) {
         const resetTime = response.headers.get('X-RateLimit-Reset');
         const waitTime = (resetTime - Date.now() / 1000) + 1;
         console.log(`Rate limited. Waiting ${waitTime}s...`);
         await sleep(waitTime * 1000);
         continue;
       }
       
       return await response.json();
     }
     throw new Error('Max retries exceeded');
   }
   ```

3. **Implement Exponential Backoff**
   ```javascript
   const delay = Math.min(1000 * Math.pow(2, attempt), 30000);
   await sleep(delay);
   ```

4. **Cache Results**
   - Don't re-query the same question
   - Use frontend cache (localStorage, IndexedDB)
   - Respect backend cache (faster responses)

### For API Developers

1. **Don't make limits too strict**
   - Users will be frustrated
   - Account for burst traffic
   - Monitor actual usage patterns

2. **Different limits for different users**
   ```python
   @limiter.limit(lambda: "100/minute" if is_premium_user() else "20/minute")
   ```

3. **Whitelist trusted IPs**
   ```python
   @limiter.limit("20/minute", exempt_when=lambda: is_internal_ip())
   ```

4. **Use Redis for production**
   ```python
   from slowapi.util import get_remote_address
   from slowapi import Limiter
   from slowapi.middleware import SlowAPIMiddleware
   
   limiter = Limiter(
       key_func=get_remote_address,
       storage_uri="redis://localhost:6379"
   )
   ```

## 🐛 Troubleshooting

### Rate limit too strict?

**Symptom:** Users frequently hit 429  
**Solution:** Increase limit or change window

```python
# Before
@limiter.limit("10/minute")

# After
@limiter.limit("30/minute")
```

### Rate limit not working?

**Check 1:** Is `Request` parameter present?
```python
# ❌ Wrong - no Request parameter
@limiter.limit("20/minute")
async def endpoint():
    ...

# ✅ Correct
@limiter.limit("20/minute")
async def endpoint(request: Request):
    ...
```

**Check 2:** Is limiter added to app?
```python
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
```

### Rate limits reset too slowly?

**Symptom:** Limits don't reset after 1 minute  
**Cause:** Time window is sliding, not fixed

**Explanation:**
- "20/minute" = 20 requests in ANY 60-second window
- Not "20 requests, then reset at :00"
- If you make 20 requests at :30, you must wait until 1:30

### Different IPs getting same limit?

**Symptom:** Users on same network share limits  
**Cause:** Behind NAT/proxy, all have same IP  
**Solution:** Use user-based limiting instead

```python
def get_user_id(request: Request):
    # Extract from JWT token
    return request.state.user_id

limiter = Limiter(key_func=get_user_id)
```

## 📈 Production Considerations

### Use Redis for Distributed Systems

```python
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri="redis://redis:6379/1",
    strategy="fixed-window"  # or "moving-window"
)
```

### Different Limits for Different Users

```python
def dynamic_limit(request: Request):
    user = get_current_user(request)
    if user.is_premium:
        return "100/minute"
    return "20/minute"

@limiter.limit(dynamic_limit)
async def query(...):
    ...
```

### Monitor Rate Limit Hits

```python
from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware

limiter = Limiter(...)

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request, exc):
    logger.warning(f"Rate limit hit: {request.client.host} on {request.url.path}")
    return JSONResponse(
        status_code=429,
        content={"error": str(exc.detail)}
    )
```

## ✨ Summary

- ⏱️ Per-endpoint rate limiting (10-100 req/min)
- 🎯 IP-based by default (can extend to user-based)
- 🛡️ Protects against abuse and DoS
- 📊 Proper HTTP 429 responses with headers
- 🧪 Comprehensive tests (12 tests passing)
- 📚 Easy to configure and extend

**Rate limiting is production-ready!** 🚀
