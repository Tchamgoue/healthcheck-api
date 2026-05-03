# ── Stage 1 : builder ────────────────────────────────────────────────────────
# On installe les dépendances dans un venv isolé pour ne pas polluer l'image finale.
FROM python:3.11-slim AS builder

WORKDIR /build

# Copier uniquement requirements en premier → le cache Docker est réutilisé
# tant que ce fichier ne change pas (les layers suivants ne sont pas reconstruits).
COPY app/requirements.txt .

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip --quiet \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt


# ── Stage 2 : image finale ────────────────────────────────────────────────────
FROM python:3.11-slim

# Métadonnées OCI (bonnes pratiques)
LABEL maintainer="Adrienne" \
      version="1.0" \
      description="Health-check API – CPU / RAM / Disk metrics"

# Créer un user non-root pour éviter de tourner en root dans le conteneur
RUN groupadd --gid 1001 appgroup \
    && useradd --uid 1001 --gid appgroup --shell /bin/bash --create-home appuser

# Récupérer le venv construit à l'étape précédente
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY app/ .

# Droits sur le répertoire de travail
RUN chown -R appuser:appgroup /app

USER appuser

# Variables d'environnement configurables au runtime (docker run -e ou docker-compose)
ENV PORT=5000 \
    FLASK_DEBUG=false \
    # Empêche Python de bufferiser stdout/stderr → logs visibles immédiatement
    PYTHONUNBUFFERED=1 \
    # Pas de fichiers .pyc → image plus propre
    PYTHONDONTWRITEBYTECODE=1

EXPOSE ${PORT}

# Healthcheck intégré Docker : toutes les 30 s, timeout 5 s, 3 échecs → unhealthy
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT}/health')" \
    || exit 1

# Gunicorn en production (remplace le serveur de dev Flask)
# --workers : 2 × CPU + 1 est la règle empirique classique
CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "2", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "main:app"]