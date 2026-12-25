# This app's migrations

The template never adds files here. Its own migrations are in `../migrations/versions`, and
the two are separate Alembic branches, so both can grow without colliding. Tables go in
`../app_models.py`.

The first migration, `app_0001_add_notes.py`, starts the `app` branch:

```python
"""Add notes."""

import sqlalchemy as sa
from alembic import op

revision = "app_0001_add_notes"
down_revision = None
branch_labels = ("app",)
# The newest template migration when this one was written.
depends_on = "0009_drop_token_changes"


def upgrade() -> None:
    op.create_table("notes", sa.Column("id", sa.Integer(), primary_key=True))
```

Later ones follow the app's previous migration and leave the branch label off:

```python
revision = "app_0002_add_note_title"
down_revision = "app_0001_add_notes"
branch_labels = None
depends_on = None  # or a template revision, if this one needs a newer template table
```

Name every revision `app_NNNN_...`. Migrations run when the server starts.
