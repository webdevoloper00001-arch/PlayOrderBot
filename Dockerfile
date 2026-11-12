# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Avoid writing .pyc files, enable unbuffered logging, and set default HTTP port
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

WORKDIR /app

# Install Python dependencies cleanly without cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code (sensitive/test files excluded via .dockerignore)
COPY . .

# Expose default container HTTP port (Webhook / Health-Check runner)
EXPOSE 8080

# Run PlayOrderBot (HTTP webhook mode when WEBHOOK_MODE=true, polling otherwise)
CMD ["python", "bot.py"]

