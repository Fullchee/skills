---
domain: backend
paths: "**/*.py"
exclude: ["**/tests/**", "**/test_*.py", "**/conftest.py", "**/migrations/**"]
---

# Django

## Views
- Keep business logic out of views. A view orchestrates: validate input, call services, return the response.
- Validate and sanitize request data first, before any business logic, and return an error response immediately on failure.
- Parse input and build output with serializers or dataclasses.
- Document every endpoint with `@extend_schema`: examples, response codes and error cases. If the docs grow large, move them to a separate file.
- Don't wrap a view in a generic `try/except`. Django and the monitoring tool already handle unexpected errors, and a catch-all can swallow them.
- Prefer class-based views that inherit from `APIView` or `GenericAPIView` over function-based views.
- Avoid `ModelViewSet` and generic views whose `perform_create` or `serializer.save()` holds the logic; it pushes business logic into serializers.
- Use a separate input and output serializer for each API. Don't share a serializer between endpoints; a change for one silently changes the others.

## Services
- Business logic lives in services.
- Group related operations as methods on one service class.
- Keep services as independent of each other as practical; some coupling is fine.
- Keep services free of HTTP concerns (requests, responses, status codes) and independent of the runtime environment.
- Don't swallow errors in a service unless a specific constraint requires it.
- Raise domain exceptions (Django `ValidationError` or a project exception), never `rest_framework.exceptions`.
- Call `full_clean()` before `save()`.
- Pass `update_fields` to `save()` in update services.
- Wrap a service that does multiple writes that must succeed or fail together in `@transaction.atomic`.
- Run side effects that must only happen after a successful write (emails, queued jobs) in `transaction.on_commit()`.

## General
- Use `django.utils.timezone` for datetime operations, `datetime.timezone.utc` for UTC and `zoneinfo` for other timezones.
- Check every query path for N+1 queries.
- Never make an HTTP call inside a database transaction; defer it with `transaction.on_commit()`.
- Short, reusable queries may live on the model class (queries, not business rules).
- Use signals only for decoupling. Always pass a `sender`, and never run queries or HTTP calls in a handler.
- Business logic never lives in views/APIs, serializers, forms, form tags, model `save()`, custom managers/querysets or signals.
- When a database constraint (`CheckConstraint`, `UniqueConstraint`) can express a validation, use it.
- No queries or saves inside loops; use `bulk_create`, `bulk_update` or `in_bulk`.

## Models
- Keep `clean()` to simple validation across non-relational fields. Validation that spans relations or needs extra queries goes in the service.
- Keep `@property` to simple values derived from the model's own fields. If it spans relations or can cause N+1 queries when serialized, move it to a service.
- When setting one field must always update another, do both in a model method (`token.set_new_secret()`).
