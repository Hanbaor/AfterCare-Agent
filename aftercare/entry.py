"""Conservative entry commands; business eligibility always comes from MCP."""
import re

def return_keyword(text):
    value = re.sub(r"[\s。！？!?]+$", "", text.strip())
    if re.fullmatch(r"(?:你好[，,]?)?(?:我)?(?:想|想要|要|需要)?(?:申请)?退货(?:一下)?", value):
        return ""
    # An explicit 'return one <product>' is a search hint, never an ownership fact.
    match = re.fullmatch(r"(?:我)?(?:想|想要|要)?退(?:一个|一件|个|件)([^，,。！？!?\s]{1,24})", value)
    return match.group(1) if match else None

