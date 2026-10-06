#!/usr/bin/env bash
# Set a local dev user's password to `localpassword`; `make init-db` restores real hashes.
set -euo pipefail

email="${1:?usage: reset-local-password.sh <email>}"

docker exec -i "${DJANGO_CONTAINER:-local-dev-django-1}" python manage.py shell <<PY
from django.contrib.auth import get_user_model
user = get_user_model().objects.get(email="${email}")
user.set_password("localpassword")
user.save()
print("reset password for", user.email)
PY
