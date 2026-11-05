"""The configured MySQL JDBC/session timezone and seeded naive timestamps are UTC."""

from datetime import datetime, timezone


def utc_text(value):
    if value is None:
        return None
    stamp = (
        value
        if isinstance(value, datetime)
        else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    )
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).isoformat()
