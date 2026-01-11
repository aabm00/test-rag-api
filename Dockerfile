FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias del sistema para psycopg2
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalar UV
RUN pip install uv

# Copiar archivos del proyecto
COPY pyproject.toml uv.lock* ./
COPY app ./app
COPY .env .env

# Instalar dependencias con UV
RUN uv sync --frozen

# Exponer puerto
EXPOSE 8000

# Comando para ejecutar
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]