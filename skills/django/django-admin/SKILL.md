---
name: django-admin
description: Write or edit Django admin code (ModelAdmin, inlines) that follows house conventions — linked relation columns, no N+1, @admin.display, autocomplete/search fields, typed display methods. Use when creating or editing any admin.py, registering a model in the admin, or adding list_display/inlines.
user-invocable: true
argument-hint: "<app>/<model> or path to admin.py"
---

# Django Admin

Write Django admin code that follows this project's conventions.

Rules: [`django-admin.instructions.md`](./django-admin.instructions.md) — read it in full before writing any admin code.

## Steps

### 1. Read the rules

Read [`django-admin.instructions.md`](./django-admin.instructions.md). It defines the 8 house rules covering relation links, N+1 avoidance, `@admin.display`, edit fields, `search_fields`, type hints, inlines, and M2M/reverse-FK columns.

### 2. Inspect the model

Find the target model. Note every field on `list_display` and each relation type:

- FK / OneToOne → needs a `_link` method (rule 1) + `select_related` (rule 2) + `autocomplete_fields` (rule 4).
- M2M / reverse FK → needs a `_names` method (rule 8) + `prefetch_related` (rule 2).

For any relation targeted by `autocomplete_fields`, confirm the target's `ModelAdmin` defines `search_fields` — add it if missing (rule 4).

### 3. Write the admin code

Apply every rule. Substitute the real `<app>`, `<model>`, `<fk>`, `<relation>`, `<field>` names into the templates from the instructions file.

### 4. Verify

- Every relation column in `list_display` is a link (`_link`) or joined names (`_names`), never a raw FK.
- Every display method that touches a relation has a matching `select_related`/`prefetch_related` in `get_queryset`.
- Every display method uses `@admin.display(...)` (with `ordering` where sortable) and is type-hinted `(self, obj: <Model>) -> str`.
- No `method.short_description = ...` assignments remain.
