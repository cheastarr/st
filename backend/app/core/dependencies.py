"""
FastAPI Dependencies — переиспользуемые зависимости для роутеров.

Использование в роутере:
    @router.get("/orders")
    async def get_orders(current_user: User = Depends(get_current_admin)):
        ...
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.models import User, UserRole

# Схема OAuth2 — указывает FastAPI где искать токен
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Проверяет JWT-токен и возвращает текущего пользователя.
    Используется как базовая зависимость для всех защищённых эндпоинтов.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Неверный токен авторизации",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id: int | None = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == int(user_id)))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Аккаунт не активирован. Обратитесь к администратору.",
        )

    return user


async def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Проверяет что текущий пользователь — администратор.
    Используется для защиты административных эндпоинтов.
    """
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав. Требуется роль администратора.",
        )
    return current_user


async def get_current_client(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Возвращает текущего пользователя любой роли.
    Клиент видит только свои данные — фильтрация происходит в роутере.
    """
    return current_user
