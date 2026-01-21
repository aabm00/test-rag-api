# 🔐 JWT Authentication Implementation

## ✅ What Was Implemented

### Backend (FastAPI)
- ✅ User registration endpoint (`/auth/register`)
- ✅ Login endpoint with JWT tokens (`/auth/login`)
- ✅ Current user endpoint (`/auth/me`)
- ✅ Protected all main endpoints (documents, query, history)
- ✅ User-specific data isolation (each user only sees their own data)
- ✅ Password hashing with bcrypt
- ✅ JWT token generation and validation

### Frontend (Vue 3)
- ✅ Login/Register UI
- ✅ JWT token storage in localStorage
- ✅ Axios interceptor for automatic token attachment
- ✅ Automatic logout on 401 (expired token)
- ✅ User info display in header
- ✅ Session persistence across page refreshes

## 🚀 How to Test

### Step 1: Restart Backend

```bash
cd /mnt/c/dev/workspace/ia/test-rag-api

# If running with Docker:
docker compose -f docker-compose.full.yml down
docker compose -f docker-compose.full.yml up -d --build

# View logs to confirm startup:
docker compose -f docker-compose.full.yml logs -f api
```

Look for: `✅ Tablas PostgreSQL creadas/verificadas`

### Step 2: Restart Frontend

```bash
cd /mnt/c/dev/workspace/frontend/test-rag-frontend

# Stop the current process (Ctrl+C if running in terminal)

# Clear cache and restart:
rm -rf node_modules/.vite
npm run dev
```

### Step 3: Test Authentication Flow

1. **Open browser** to http://localhost:5173
2. **Register a new user:**
   - Click on "Registrarse" tab
   - Fill in email, username (min 3 chars), password (min 8 chars)
   - Click "Crear Cuenta"
3. **Login:**
   - Switch to "Iniciar Sesión" tab
   - Enter your email and password
   - Click "Iniciar Sesión"
4. **Use the app:**
   - Add documents (your documents only)
   - Ask questions (searches only your documents)
   - View history (only your queries)
5. **Test logout:**
   - Click "Cerrar Sesión" button in header
   - Verify you're back to login screen

## 🔒 Security Features

- **Password hashing:** bcrypt with salt
- **JWT tokens:** 30 min expiration for access token, 7 days for refresh token
- **Data isolation:** Users only see their own documents and queries
- **CORS enabled:** With credentials support
- **Automatic token refresh:** Frontend handles expired tokens gracefully

## 📊 Database Schema

### Users Table
```sql
- id: INTEGER (PK)
- email: VARCHAR(255) UNIQUE
- username: VARCHAR(100) UNIQUE
- hashed_password: VARCHAR(255)
- full_name: VARCHAR(255) NULLABLE
- is_active: BOOLEAN (default: true)
- is_superuser: BOOLEAN (default: false)
- created_at: TIMESTAMP
- updated_at: TIMESTAMP
```

### Documents Table (Modified)
```sql
- id: INTEGER (PK)
- user_id: INTEGER (FK to users.id)
- qdrant_id: INTEGER
- text: TEXT
- filename: VARCHAR(255) NULLABLE
- created_at: TIMESTAMP
```

### Query History Table (Modified)
```sql
- id: INTEGER (PK)
- user_id: INTEGER (FK to users.id)
- question: TEXT
- answer: TEXT
- sources: JSON
- model_used: VARCHAR(100)
- created_at: TIMESTAMP
```

## 🛠️ API Endpoints

### Public Endpoints (No Auth Required)
- `GET /` - API info
- `GET /health` - Health check
- `POST /auth/register` - Register new user
- `POST /auth/login` - Login (get JWT tokens)

### Protected Endpoints (Auth Required)
- `GET /auth/me` - Get current user info
- `POST /documents` - Add document
- `GET /documents` - List user's documents
- `DELETE /documents/{id}` - Delete user's document
- `POST /query` - Ask question (RAG)
- `GET /history` - Get user's query history
- `GET /history/{id}` - Get specific query detail

## 📝 Environment Variables

Make sure your `.env` has these JWT settings (optional, has defaults):

```env
# JWT Settings (optional)
SECRET_KEY=your-secret-key-change-in-production
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

## 🐛 Troubleshooting

### "401 Unauthorized" errors
- Check that you're logged in
- Token may have expired - logout and login again
- Clear localStorage and try again

### "User already exists"
- Use a different email or username
- Or login with existing credentials

### Frontend doesn't show user info
- Hard refresh browser (Ctrl+Shift+R)
- Check browser console for errors
- Verify backend is running and accessible

### No documents/history showing
- Make sure you're logged in as the same user who created them
- Data is user-specific - each user has their own isolated data

## 🎯 Next Steps (Optional Improvements)

- [ ] Implement refresh token rotation
- [ ] Add "Forgot Password" functionality
- [ ] Email verification for new accounts
- [ ] User profile management
- [ ] Admin dashboard
- [ ] Rate limiting per user
- [ ] OAuth2 login (Google, GitHub, etc.)
