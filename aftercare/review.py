"""Conservative, auditable escalation cues, not a fraud verdict or legal eligibility rule."""

import re


def needs_review(text):
    # A negative/quoted allegation alone is not evidence of dishonest intent.
    for sentence in re.split(r"[。！？!?；;，,\n]", text):
        if re.search(
            r"(不是|没有|没想|不想|不会|不打算|别说我|说我|怀疑我|认为我|污蔑我|冤枉我).{0,5}(坑|骗|薅|造假)",
            sentence,
        ):
            continue
        if re.search(
            r"(想|要|就是|打算|准备).{0,5}(坑.{0,3}钱|骗.{0,5}(钱|退款)|薅羊毛)|伪造.{0,5}(证据|凭证)|退.{0,4}空包|假装.{0,5}(坏|故障|没收到)",
            sentence,
        ):
            return True
    return False
