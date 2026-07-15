---
applyTo: "**/admin.py"
paths: "**/admin.py"
---

## Django Admin Conventions

House rules for every `ModelAdmin` and inline. Placeholders below use `<app>`,
`<model>`, `<fk>`, `<relation>`, `<field>` — substitute the real names.

### 1. Link every relation column to its object

A FK/OneToOne shown in `list_display` must be a `_link` method that links to the
related object's admin change page. Never render the raw FK as plain text.

```python
@admin.display(description="<Label>", ordering="<fk>__<field>")
def <fk>_link(self, obj: <Model>) -> str:
    url = reverse("admin:<app>_<model>_change", args=(obj.<fk>_id,))
    return format_html('<a href="{}">{}</a>', url, obj.<fk>)
```

- Use `obj.<fk>_id` for `reverse` args — no extra query.
- Link text: the related object's most human field (e.g. `obj.<fk>.value`) or
  `str(obj.<fk>)`.

### 2. No N+1 — mirror every relation access in `get_queryset`

Any display method that touches a relation needs a matching prefetch:

```python
def get_queryset(self, request):
    return (
        super()
        .get_queryset(request)
        .select_related("<fk>", "<fk>__<nested_fk>")   # FK / OneToOne
        .prefetch_related("<m2m_or_reverse>")          # M2M / reverse FK
    )
```

- FK / OneToOne → `select_related` (follow the chain if `__str__` walks it).
- M2M / reverse FK → `prefetch_related` (`select_related` does not work here).

### 3. Use `@admin.display`, not `.short_description` assignment

Decorate every display method with `@admin.display(description=..., ordering=...)`.
Add `ordering` whenever the column maps to a sortable DB path so the column stays
sortable. Do not assign `method.short_description = ...` at the class bottom.

### 4. Edit fields for relations

- FK / OneToOne → `autocomplete_fields` (the *target* admin must define
  `search_fields`). Use `raw_id_fields` for high-cardinality relations with no
  searchable admin.
- M2M → `autocomplete_fields`, or `filter_horizontal` for small fixed sets.

### 5. `search_fields` traverse relations

Include related lookups with the `<relation>__<field>` span, not just local fields.

### 6. Type-hint display methods

`def <name>(self, obj: <Model>) -> str:` — annotate the `obj` param and return type.

### 7. Inlines

- Set `show_change_link = True` so each row links to its own change page.
- Override `get_queryset` with `select_related` for any FK the inline renders.

### 8. M2M / reverse-FK columns

Cannot be a single link. Render as joined child values:

```python
@admin.display(description="<Label>")
def <relation>_names(self, obj: <Model>) -> str:
    return ", ".join(child.<field> for child in obj.<relation>.all()) or "—"
```

- Always `prefetch_related("<relation>")` in `get_queryset` (see rule 2).
- To link each item (optional — many links per cell gets noisy), use
  `format_html_join` instead of a plain `", ".join`.
