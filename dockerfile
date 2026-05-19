# syntax=docker/dockerfile:1.4

# Choose a python version that you know works with your application
FROM python:3.14-slim

# Install uv for fast package management
COPY --from=ghcr.io/astral-sh/uv:0.4.20 /uv /bin/uv
ENV UV_SYSTEM_PYTHON=1

WORKDIR /app

COPY --link . .
RUN uv sync --frozen

EXPOSE 8080

# Create a non-root user and switch to it
RUN useradd -m app_user
USER app_user

CMD [ "uv", "run", "marimo", "run", "app.py", "--host", "0.0.0.0", "-p", "8080" ]
