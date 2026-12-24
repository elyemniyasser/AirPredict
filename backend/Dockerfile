# Image Docker de l'API AirPredict (Personne B)
# Construire : docker build -t airpredict-api ./backend
# Lancer     : docker run -p 8000:8000 airpredict-api

# 1. Image de base : Python 3.12 (même version que l'entraînement), variante "slim" = légère
FROM python:3.12-slim

# 2. Réglages Python : pas de fichiers .pyc, logs affichés immédiatement
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# 3. Dossier de travail dans le conteneur
WORKDIR /app

# 4. On installe les dépendances AVANT de copier le code :
#    Docker met cette étape en cache, donc modifier main.py ne relance pas pip install.
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

# 5. On copie uniquement ce qui sert à servir le modèle
COPY ml/__init__.py ml/preprocessing.py ./ml/
COPY app/ ./app/
COPY models/model.pkl models/model_info.json models/metrics.json models/sample_history.json ./models/
COPY models/h2o/metrics.json ./models/h2o/

# 6. Sécurité : on n'exécute pas le serveur en root
RUN useradd --create-home appuser && mkdir data && chown appuser data
USER appuser

# 7. Port exposé + vérification de santé automatique (utilise /health)
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 8. Commande de démarrage : 0.0.0.0 pour être joignable depuis l'extérieur du conteneur
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
