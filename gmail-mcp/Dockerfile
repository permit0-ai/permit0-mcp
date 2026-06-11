# permit0-gmail-mcp — container image
#
# Build (from repo root):
#   docker build -t permit0-gmail-mcp -f gmail-mcp/Dockerfile .
#
# Run as an HTTP MCP service (long-lived):
#   docker run --rm -p 8000:8000 \
#     -e MCP_TRANSPORT=http -e MCP_HOST=0.0.0.0 \
#     -e PERMIT0_URL=http://host.docker.internal:9090 \
#     -v permit0-state:/home/app/.permit0 \
#     permit0-gmail-mcp
#
# Run over stdio (as an MCP `command` for Claude Code etc.):
#   docker run --rm -i \
#     -e PERMIT0_URL=http://host.docker.internal:9090 \
#     -v permit0-state:/home/app/.permit0 \
#     permit0-gmail-mcp
FROM python:3.12-slim

# Don't write .pyc, unbuffered stdout/stderr (so logs show up immediately).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCP_TRANSPORT=stdio \
    MCP_HOST=0.0.0.0 \
    MCP_PORT=8000 \
    PERMIT0_URL=http://host.docker.internal:9090

# Non-root user; ~/.permit0 holds the OAuth credentials + cached token.
RUN useradd --create-home --uid 10001 app
WORKDIR /app

# Install shared package first (better layer caching).
COPY shared/ /tmp/shared/
RUN pip install --no-cache-dir /tmp/shared/ && rm -rf /tmp/shared/

# Install deps first (better layer caching), then the package.
COPY gmail-mcp/pyproject.toml gmail-mcp/README.md ./
COPY gmail-mcp/permit0_gmail_mcp ./permit0_gmail_mcp
RUN pip install --no-cache-dir .

USER app
RUN mkdir -p /home/app/.permit0
VOLUME ["/home/app/.permit0"]
EXPOSE 8000

ENTRYPOINT ["permit0-gmail-mcp"]
