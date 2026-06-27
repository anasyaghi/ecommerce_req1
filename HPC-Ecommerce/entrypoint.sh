#!/bin/sh
set -e

# Wait until PostgreSQL is accepting connections before doing anything else.
echo "Waiting for PostgreSQL at $POSTGRES_HOST:$POSTGRES_PORT ..."
until python -c "import socket,os,sys; s=socket.socket(); s.settimeout(2); \
sys.exit(0) if s.connect_ex((os.environ['POSTGRES_HOST'], int(os.environ['POSTGRES_PORT'])))==0 else sys.exit(1)" 2>/dev/null
do
  sleep 1
done
echo "PostgreSQL is up."

# Only the dedicated one-shot "migrate" container owns schema migrations and
# seeding, so they run exactly once even though web1 and web2 are identical.
if [ "${SERVICE_ROLE}" = "migrate" ]; then
  # Generate migrations if any are missing (safety net), then apply them.
  echo "Making migrations ..."
  python manage.py makemigrations --noinput
  echo "Applying migrations ..."
  python manage.py migrate --noinput
  echo "Seeding demo data ..."
  python manage.py seed_data
fi

exec "$@"
