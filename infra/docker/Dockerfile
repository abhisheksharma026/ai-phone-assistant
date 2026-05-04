# syntax=docker/dockerfile:1

FROM python:3.13-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir uv==0.11.8

WORKDIR /app/ai-phone-assistant

COPY pyproject.toml uv.lock LICENSE ./
COPY src ./src

RUN uv sync --locked --no-dev

FROM python:3.13-slim AS runtime

ENV PATH="/app/ai-phone-assistant/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/ai-phone-assistant

COPY --from=builder /app/ai-phone-assistant/.venv /app/ai-phone-assistant/.venv
COPY src ./src

CMD ["python", "-c", "import phone_assistant; print('image built successfully')"]
