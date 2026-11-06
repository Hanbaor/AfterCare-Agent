"""Fetch pinned public research samples, verify git blobs; keep raw data out of Git."""

import base64, hashlib, json, urllib.request, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/dialogue-corpora"
SOURCES = [
    (
        "wangruicn/DialogueCSE",
        "108da244237dad65b7acf86dbef2b62ad290c7f1",
        "Apache-2.0",
        [
            (
                "datasets/jddc/train/train_data.txt.sample",
                "0e2e9a2288fc45e6762ed2be02c71d71a6dc0570",
            ),
            (
                "datasets/jddc/LICENSE-2.0.txt",
                "d645695673349e3947e8e5ae42332d0ac3164cd7",
            ),
        ],
    ),
    (
        "ygan/Chinese-Ambiguous-Reference",
        "3fe3a42233571914ee4a5ccaec3f3af97966d9c9",
        "MIT",
        [
            ("All Conversation.json", "3fdf72936163e0a4ecc20cd8d3b90f602c5a7ab2"),
            ("LICENSE", "e2d25b080df19f1dd44b94cb77bcec245fbbaa30"),
        ],
    ),
]


def main():
    report = []
    for repo, commit, license, files in SOURCES:
        for path, sha in files:
            target = CACHE / repo.split("/")[-1] / path
            if not target.exists():
                request = urllib.request.Request(
                    f"https://api.github.com/repos/{repo}/git/blobs/{sha}",
                    headers={"User-Agent": "AfterCare-dialogue-research"},
                )
                for attempt in range(3):
                    try:
                        with urllib.request.urlopen(request, timeout=40) as r:
                            value = json.load(r)
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                        time.sleep(1)
                raw = base64.b64decode(value["content"])
                assert (
                    hashlib.sha1(
                        b"blob " + str(len(raw)).encode() + b"\0" + raw
                    ).hexdigest()
                    == sha
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            raw = target.read_bytes()
            assert (
                hashlib.sha1(
                    b"blob " + str(len(raw)).encode() + b"\0" + raw
                ).hexdigest()
                == sha
            )
            entry = {
                "repo": repo,
                "commit": commit,
                "path": path,
                "license": license,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
            if path.endswith(".json"):
                data = json.loads(raw)
                entry["top_level_type"] = type(data).__name__
                entry["records"] = len(data)
            elif path.endswith(".sample"):
                entry["lines"] = len(raw.decode().splitlines())
            report.append(entry)
            print(
                path,
                entry.get("records", entry.get("lines", "license")),
                len(raw),
                flush=True,
            )
    dest = ROOT / "artifacts/conversation-repair/dialogue-sources.json"
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
