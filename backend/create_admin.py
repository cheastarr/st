"""
Скрипт создания первого администратора.

Запуск внутри контейнера:
    python create_admin.py

Или с параметрами:
    python create_admin.py --username admin --password mypassword --email admin@st.ru
"""

import asyncio
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.models import User, UserRole


async def create_admin(username: str, password: str, email: str):
    async with AsyncSessionLocal() as session:
        # Проверяем что такого пользователя нет
        result = await session.execute(
            select(User).where(User.username == username)
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"⚠️  Пользователь '{username}' уже существует")
            return

        admin = User(
            username=username,
            email=email,
            hashed_password=hash_password(password),
            full_name="Администратор",
            role=UserRole.admin,
            is_active=True,  # Администратор сразу активен
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        print(f"✅ Администратор '{username}' создан (id={admin.id})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Создание администратора")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="admin123")
    parser.add_argument("--email", default="admin@st-expedition.ru")
    args = parser.parse_args()

    asyncio.run(create_admin(args.username, args.password, args.email))
