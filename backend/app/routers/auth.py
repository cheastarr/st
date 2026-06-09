"""
Роутер авторизации.

POST /api/auth/register  — подача заявки на регистрацию (гость)
POST /api/auth/login     — логин, возвращает JWT-токен
GET  /api/auth/me        — данные текущего пользователя
GET  /api/auth/users     — список всех пользователей (только admin)
PUT  /api/auth/users/{id}/activate — активация пользователя (только admin)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.models.models import User, UserRole
from app.schemas.user import (
    ChangePasswordRequest, TokenResponse, UserActivateRequest,
    UserRegisterRequest, UserResponse,
)

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserRegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Регистрация нового пользователя.
    Аккаунт создаётся неактивным — администратор должен его одобрить.
    """
    # Проверяем что username и email не заняты
    existing = await db.execute(
        select(User).where(
            (User.username == data.username) | (User.email == data.email)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким именем или email уже существует",
        )

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        company_name=data.company_name,
        phone=data.phone,
        role=UserRole.client,
        is_active=False,  # ждёт одобрения администратора
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    Логин по username + password.
    Возвращает JWT-токен для дальнейших запросов.
    """
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Аккаунт не активирован. Обратитесь к администратору.",
        )

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Возвращает данные текущего авторизованного пользователя."""
    return current_user


@router.get("/users", response_model=list[UserResponse])
async def get_users(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Список всех пользователей — только для администратора."""
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return result.scalars().all()


@router.put("/users/{user_id}/activate", response_model=UserResponse)
async def activate_user(
    user_id: int,
    data: UserActivateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """
    Активация / деактивация пользователя.
    Одновременно можно назначить юрлицо (client_id) — admin делает это при активации.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.is_active = data.is_active
    if data.client_id is not None:
        user.client_id = data.client_id

    await db.flush()
    await db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_admin),
):
    """Удаление пользователя — только для администратора."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    if user.role == UserRole.admin:
        raise HTTPException(status_code=400, detail="Нельзя удалить администратора")

    try:
        await db.delete(user)
        await db.flush()
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Невозможно удалить: у пользователя есть связанные заказы",
        )


@router.put("/me/password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Смена пароля текущего пользователя."""
    if not verify_password(data.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Неверный текущий пароль")
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="Новый пароль должен быть не менее 6 символов")

    current_user.hashed_password = hash_password(data.new_password)
    await db.flush()
    return {"message": "Пароль успешно изменён"}
