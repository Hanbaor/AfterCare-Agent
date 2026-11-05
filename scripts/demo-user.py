"""Local owner command. Emits only the specifically requested synthetic account."""

import argparse
import json
from aftercare.config import ROOT

parser = argparse.ArgumentParser()
parser.add_argument(
    "name",
    choices=[*(f"demo{i}" for i in range(1, 7)), "operator", "unbound", "scale-demo"],
)
args = parser.parse_args()
print(json.loads((ROOT / ".runtime/accounts.json").read_text())[args.name])
