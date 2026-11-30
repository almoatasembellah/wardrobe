#!/usr/bin/env bash
# Wardrobe - install or update the site on the server, then restart it.
# Run from the project folder as the wardrobe user:   bash deploy/update.sh
# The new files must already be in /srv/wardrobe (git pull, rsync or an unzipped upload).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
set -a; . "$ROOT/.env"; set +a

echo "== 1/5 Backend packages"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'   || { echo "Python 3.11+ is required on the server (security fixes for Pillow need it)"; exit 1; }
[ -d backend/.venv ] || python3 -m venv backend/.venv
backend/.venv/bin/pip install --quiet --upgrade pip
backend/.venv/bin/pip install --quiet -e backend

echo "== 2/5 Database backup before migrating"
if [ -f /etc/wardrobe/backup.env ]; then
  (set -a; . /etc/wardrobe/backup.env; set +a; "$ROOT/deploy/backup/backup.sh")
else
  echo "   (no /etc/wardrobe/backup.env yet - skipped)"
fi

echo "== 3/5 Database migrations (as the table owner)"
(cd backend && .venv/bin/alembic upgrade head)

echo "== 4/5 Website build"
(cd frontend && npm ci --no-audit --no-fund && npm run build)

echo "== 5/5 Restart (waits until each service answers)"
sudo systemctl restart wardrobe-api
sudo systemctl restart wardrobe-web
curl -fsS http://127.0.0.1:8000/ready && echo
echo "Done."
