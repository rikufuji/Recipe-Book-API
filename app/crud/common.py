"""Small helpers shared by the CRUD modules."""


def contains(column, text: str):
    """Case-insensitive "column contains text" filter.

    `%` and `_` are LIKE wildcards, so they are escaped: searching for "100%"
    matches the literal text "100%" instead of everything.
    """
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return column.ilike(f"%{escaped}%", escape="\\")
