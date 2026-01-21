from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


# === Auth Schemas ===

class UserRegister(BaseModel):
    """Schema para registro de usuario"""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    """Schema para login"""
    email: EmailStr
    password: str


class Token(BaseModel):
    """Schema para respuesta de token"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Schema para datos dentro del token"""
    user_id: Optional[int] = None


class UserResponse(BaseModel):
    """Schema para respuesta de usuario (sin password)"""
    id: int
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    is_superuser: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


# === Document Schemas ===

class DocumentCreate(BaseModel):
    """Schema para crear documento"""
    text: str = Field(..., min_length=10)


class DocumentResponse(BaseModel):
    """Schema para respuesta de documento"""
    id: int
    user_id: int
    qdrant_id: int
    text: str
    filename: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


# === Query Schemas ===

class QueryCreate(BaseModel):
    """Schema para crear query"""
    question: str = Field(..., min_length=3)


class QueryResponse(BaseModel):
    """Schema para respuesta de query"""
    id: int
    user_id: int
    question: str
    answer: str
    sources: Optional[List[str]]
    model_used: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class QuerySummary(BaseModel):
    """Schema resumido para listado de queries"""
    id: int
    question: str
    answer: str
    sources_count: int
    model: str
    created_at: str