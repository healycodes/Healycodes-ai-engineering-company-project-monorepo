# Nexova API (services/api) for development: FastAPI with --reload.
#
# Built from the repository root so the image can include the shared Python package:
#   docker build -f services/Dockerfile .
# docker compose does this for you (see docker-compose.yml).

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

RUN pip install --no-cache-dir uv

# Same folder layout as the repository, so the editable path in requirements.txt
# (../../packages/shared/python, relative to services/api) points at the right place.
WORKDIR /repo/services/api
COPY packages/shared/python /repo/packages/shared/python
COPY services/requirements.txt /repo/services/requirements.txt
RUN uv pip install --no-cache -r /repo/services/requirements.txt

COPY services/api /repo/services/api
# The task queue. The worker is this same image with another command (see docker-compose.yml).
COPY services/celery_app.py services/tasks.py services/dead_letters.py services/dead_letters.sql /repo/services/
# The pipelines behind /reporting.
COPY data/pipelines /repo/data/pipelines
COPY data/process /repo/data/process
# The documents of the knowledge base (see data/process/rag.py).
COPY docs/company-knowledge-base /repo/docs/company-knowledge-base
# The seed script and its synthetic CSV, to load the incident history inside the container.
COPY scripts/seed_incidents.py scripts/incidents-nexova.csv /repo/scripts/

EXPOSE 8000

# The live notifications never end by themselves: 5 seconds, and then the API stops anyway.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--timeout-graceful-shutdown", "5"]
