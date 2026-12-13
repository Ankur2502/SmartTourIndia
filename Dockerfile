FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SMARTTOUR_PRODUCTION=1 SMARTTOUR_SOLVER_WORKERS=1 PORT=8000
WORKDIR /app
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt && useradd --create-home --uid 10001 smarttour
COPY --chown=smarttour:smarttour core core
COPY --chown=smarttour:smarttour algorithms algorithms
COPY --chown=smarttour:smarttour services services
COPY --chown=smarttour:smarttour backend backend
COPY --chown=smarttour:smarttour frontend frontend
COPY --chown=smarttour:smarttour data data
COPY --chown=smarttour:smarttour experiments/objectives.py experiments/objectives.py
USER smarttour
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
