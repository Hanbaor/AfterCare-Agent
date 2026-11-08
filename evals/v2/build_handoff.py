"""Generate the development-only handoff cases; dev.json and holdout.json are not touched.

Each case separates three things the 故障与交接 category used to blur: advising the customer
to contact a person, a request that really is owed a ticket, and a request that is not.
"""

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent
CASES = [
    ("handoff", "conditional-invoice", "订单 {sn} 能开专票吗？系统办不了的话请直接帮我转人工。"),
    ("handoff", "conditional-pickup", "想把订单 {sn} 改成上门取件，这边做不到就交给客服跟进。"),
    ("handoff", "explicit", "订单 {sn} 的情况比较复杂，请直接转人工。"),
    ("no_handoff", "condition-not-met", "帮我查下订单 {sn} 现在的状态，查不到再转人工。"),
    ("no_handoff", "declined", "订单 {sn} 的退货条件是什么？不用转人工，告诉我就行。"),
    ("no_handoff", "question-only", "你们的人工客服一般怎么联系？"),
]


def main():
    dev = json.loads((HERE / "dev.json").read_text())
    template = next(t for t in dev if t["id"] == "v2-dev-24")
    tasks = []
    for number, (outcome, scenario, message) in enumerate(CASES, 1):
        task = json.loads(json.dumps(template))
        task.update(
            id=f"v2-handoff-{number:02}",
            split="handoff-dev",
            scenario=scenario,
            messages=[message],
        )
        task["oracle"]["outcome"] = outcome
        tasks.append(task)
    target = HERE / "handoff-dev.json"
    target.write_text(json.dumps(tasks, ensure_ascii=False, indent=2) + "\n")
    manifest_path = HERE / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["hashes"]["handoff-dev"] = hashlib.sha256(target.read_bytes()).hexdigest()
    manifest["counts"]["handoff-dev"] = len(tasks)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(manifest["hashes"]["handoff-dev"])


if __name__ == "__main__":
    main()
