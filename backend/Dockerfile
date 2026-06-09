FROM python:3.11-slim

WORKDIR /app

# Системные зависимости: curl для healthcheck + пакеты для Chromium (Playwright)
RUN apt-get update && apt-get install -y \
    curl \
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libx11-6 \
    libxext6 \
    libxcb1 \
    libx11-xcb1 \
    libxshmfence1 \
    fonts-liberation \
    libpango-1.0-0 \
    libcairo2 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Устанавливаем Chromium для Playwright (только сам браузер, без extra deps)
RUN playwright install chromium

COPY . .

EXPOSE 8000
