# PsyCite: servicio RAG de literatura de P. syringae
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PUERTO=8081

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY servicio/ servicio/
COPY gestionar.py .
COPY tests/ tests/
# Corpus, fichas e índice de Chroma van en la imagen: basta con pasarle GEMINI_API_KEY para que responda.
# Los PDF quedan fuera (solo hacen falta para agregar papers y pueden tener derechos de autor).
# Si agregas papers, reindexa en el host y reconstruye la imagen.
# datos/ completa: .dockerignore deja fuera los PDF, los pendientes y el índice simulado. Si falta el índice,
# la imagen se construye igual y /consultas responde 503 pidiendo correr `gestionar.py indexar`.
COPY datos/ datos/

# Usuario sin privilegios (uid 1000, el mismo del host, por si montas ./datos para desarrollo)
RUN mkdir -p logs && useradd --uid 1000 --create-home psycite && chown -R psycite:psycite /app
USER psycite

EXPOSE 8081

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PUERTO\"]}/salud', timeout=4)"

CMD ["sh", "-c", "exec uvicorn servicio.main:app --host 0.0.0.0 --port ${PUERTO}"]
