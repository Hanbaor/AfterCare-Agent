import hashlib
import secrets
from dataclasses import dataclass

import psycopg
from argon2 import PasswordHasher
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .config import dsn
from .contracts import BusinessError


def db():
    return psycopg.connect(dsn(), row_factory=dict_row)


@dataclass(frozen=True)
class Scope:
    owner: str
    shop: str
    member: str
    agent: bool = False


def scope(owner, shop):
    with db() as c:
        row = c.execute(
            "SELECT member FROM binding JOIN account ON owner=name WHERE owner=%s AND shop=%s AND active",
            (owner, shop),
        ).fetchone()
    if not row:
        raise BusinessError("UNBOUND", "账号尚未绑定该商城")
    return Scope(owner, shop, row["member"])


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def emit(c, s, kind, body, chat=None):
    c.execute(
        "INSERT INTO event(owner,shop,kind,body,chat) VALUES(%s,%s,%s,%s,%s)",
        (s.owner, s.shop, kind, Jsonb(body), chat),
    )


def ticket(c, s, subject, facts):
    return c.execute(
        "INSERT INTO ticket(id,owner,shop,subject,facts) VALUES(gen_random_uuid(),%s,%s,%s,%s) RETURNING id,status",
        (s.owner, s.shop, subject, Jsonb(facts)),
    ).fetchone()


def seed_accounts():
    from .config import ROOT
    import json

    path = ROOT / ".runtime/accounts.json"
    if not path.exists():
        creds = {
            n: secrets.token_urlsafe(16)
            for n in [*(f"demo{i}" for i in range(1, 7)), "operator", "unbound"]
        }
        path.write_text(json.dumps(creds, indent=2))
    creds = json.loads(path.read_text())
    hasher = PasswordHasher()
    with db() as c:
        for name, password in creds.items():
            c.execute(
                "INSERT INTO account VALUES(%s,%s,%s,true) ON CONFLICT DO NOTHING",
                (
                    name,
                    hasher.hash(password),
                    "operator" if name == "operator" else "customer",
                ),
            )
            if name.startswith("demo"):
                i = int(name[4:])
                for shop, member in [
                    ("mall", str(81000 + i)),
                    ("reference", f"client-{i}"),
                ]:
                    c.execute(
                        "INSERT INTO binding VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                        (name, shop, member),
                    )
