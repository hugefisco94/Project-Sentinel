FROM python:3.10-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY . .

# Create data directory
RUN mkdir -p /app/data

ENV PYTHONPATH=/app
ENV SENTINEL_DB_PATH=/app/data/sentinel.sqlite

ENTRYPOINT ["python", "-m", "src.cli"]
CMD ["run"]
