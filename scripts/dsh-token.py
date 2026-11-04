"""Issue one bounded DSH credential from an authenticated customer login."""

import argparse
from getpass import getpass
import httpx

parser = argparse.ArgumentParser()
parser.add_argument("--user", required=True)
parser.add_argument("--shop", choices=["mall", "reference"], default="mall")
args = parser.parse_args()
with httpx.Client(base_url="http://localhost:8780", trust_env=False) as browser:
    browser.post(
        "/api/login",
        json={
            "name": args.user,
            "shop": args.shop,
            "password": getpass("顾客登录密码："),
        },
    ).raise_for_status()
    browser.headers["X-CSRF"] = browser.get("/api/me").json()["csrf"]
    r = browser.post("/api/tool-token", json={})
    r.raise_for_status()
    print(r.json()["token"])
    browser.post("/api/logout", json={}).raise_for_status()
