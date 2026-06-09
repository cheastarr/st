"""Схемы для пользователей и авторизации."""

from datetime import datetime
from pydantic import BaseModel, EmailStr
from app.models.models import UserRole


class UserRegisterRequest(BaseModel):
    """Заявка на регистрацию от гостя."""
    username: str
    email: EmailStr
    password: str
    full_name: str | None = None
    company_name: str | None = None
    phone: str | None = None


class UserResponse(BaseModel):
    """Данные пользователя в ответе API."""
    id: int
    username: str
    email: str
    full_name: str | None
    company_name: str | None
    phone: str | None
    role: UserRole
    is_active: bool
    client_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """JWT-токен после успешного логина."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserActivateRequest(BaseModel):
    """Активация / деактивация пользователя с назначением юрлица."""
    is_active: bool
    client_id: int | None = None


class UserRoleRequest(BaseModel):
    """Изменение роли пользователя администратором."""
    role: UserRole


class ChangePasswordRequest(BaseModel):
    """Смена пароля текущим пользователем."""
    old_password: str
    new_password: str
