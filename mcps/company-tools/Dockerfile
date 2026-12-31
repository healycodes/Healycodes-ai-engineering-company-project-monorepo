# MCP server of the company tools. Built from this folder:
#   docker build mcps/company-tools
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/venv \
    PATH="/venv/bin:$PATH"

RUN pip install --no-cache-dir uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY *.py ./

# It doesn't need to be root.
RUN useradd --no-create-home mcp
USER mcp

ENV MCP_HOST=0.0.0.0
EXPOSE 8765
CMD ["python", "server.py"]
