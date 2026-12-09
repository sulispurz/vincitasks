# ---------- Étape 1 : build (installe les dépendances) ----------
FROM python:3.13-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- Étape 2 : image finale ----------
FROM python:3.13-slim
# Correctifs de sécurité des paquets système de l'image de base (ex. CVE-2026-124851 sur libzstd1)
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*
ARG APP_VERSION=0.0.0-dev
ENV APP_VERSION=${APP_VERSION} \
    VINCITASKS_DB=/tmp/vincitasks.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
WORKDIR /app
COPY app/ ./app/
COPY wsgi.py .
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1
CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
