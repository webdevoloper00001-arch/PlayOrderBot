# syntax=docker/dockerfile:1
FROM python:3.12-slim

# Avoid writing .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies if needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Create volume mount for persistent SQLite database and evidence
VOLUME ["/app/data"]

# Expose ports for health-check HTTP server (Render Web Service / Container Orchestrators)
EXPOSE 8080 10000

# Run the Telegram bot
CMD ["python", "bot.py"]

