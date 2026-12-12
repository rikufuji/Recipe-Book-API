FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////data/recipes.db

WORKDIR /srv

# Runtime dependencies only (tests run in CI, not inside the image)
COPY requirements.txt .
RUN pip install --no-cache-dir fastapi uvicorn sqlalchemy

COPY app ./app

# Non-root user + a writable folder for the SQLite file
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.getenv('PORT','8000'))"

# Render supplies $PORT; default to 8000 locally
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
