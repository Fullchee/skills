#!/usr/bin/env bash
# Set a local dev user's password to `localpassword`; `make init-db` restores real hashes.
set -euo pipefail

email="${1:?usage: reset-local-password.sh <email>}"

docker exec -i -e EMAIL="${email}" "${DJANGO_CONTAINER:-local-dev-django-1}" python manage.py shell <<'PY'
import os
from django.contrib.auth import get_user_model
user = get_user_model().objects.get(email=os.environ["EMAIL"])
user.set_password("localpassword")
user.save()
print("reset password for", user.email)
PY
