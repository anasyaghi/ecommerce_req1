FROM python:3.11-slim

# Keep Python output unbuffered so logs (incl. the AOP performance logs)
# show up immediately in `docker compose logs`.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# System deps needed to build psycopg2 / general runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Collect static files so WhiteNoise can serve the admin / DRF assets.
RUN python manage.py collectstatic --noinput

# entrypoint waits for the DB, migrates, then runs the given command.
RUN chmod +x /app/entrypoint.sh

ENTRYPOINT ["/app/entrypoint.sh"]
