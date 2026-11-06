"""Read availability gates without making a paid request."""
import os
from .db import db

def status():
    with db() as c:
        row = c.execute("""SELECT attempts,tokens,retry_at,
            retry_at>now() cooling FROM model_budget WHERE campaign='project-v1'""").fetchone()
    if not row:
        return {"state": "AVAILABLE_TO_TRY", "retry_at": None}
    if row["attempts"] >= int(os.getenv("MODEL_ATTEMPTS", "1000")) or row["tokens"] >= int(os.getenv("MODEL_TOKENS", "2000000")):
        return {"state": "BUDGET_EXHAUSTED", "retry_at": None}
    return {"state": "COOLDOWN" if row["cooling"] else "AVAILABLE_TO_TRY",
            "retry_at": row["retry_at"].isoformat() if row["cooling"] else None}

