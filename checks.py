"""从两个原型中选取的校验与分组函数。仅使用 Python 标准库。"""
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from statistics import median

# 文献问答 v0.2 / generation.py
INLINE_REFERENCE = re.compile(r"\bdoi\b|\[E\d+\]|第\s*\d+\s*页|\b10\.\d{4,9}/", re.IGNORECASE)


class AnswerError(ValueError):
    """The service or its output cannot be used to display a cited answer."""


@dataclass(frozen=True)
class Claim:
    text: str
    source: str
    quote: str


def verify_claims(answer, passages):
    if not isinstance(answer, dict):
        raise AnswerError("模型答案格式不正确。")
    status = answer.get("status")
    claims = answer.get("claims")
    if status == "insufficient" and claims == []:
        return []
    if status != "answered" or not isinstance(claims, list) or not 1 <= len(claims) <= 3:
        raise AnswerError("模型答案的状态或结论条数不正确。")
    validated = []
    for claim in claims:
        if not isinstance(claim, dict) or not all(isinstance(claim.get(key), str) for key in ("text", "source", "quote")):
            raise AnswerError("模型答案缺少结论、证据编号或原文引句。")
        text = " ".join(claim["text"].split())
        source = claim["source"]
        quote = " ".join(claim["quote"].split())
        if source not in passages:
            raise AnswerError("模型引用了本次检索中不存在的证据编号。")
        if not text or INLINE_REFERENCE.search(text):
            raise AnswerError("模型正文为空或自行填写了引用信息。")
        original = " ".join(passages[source].text.split())
        if len(quote) < 20 or quote not in original:
            raise AnswerError("模型引句无法定位到所引用的原文片段。")
        validated.append(Claim(text, source, quote))
    return validated


# 沉降质控 v0.4 / diagnose.py
DIAMETER_BINS = ((100, "<100"), (150, "100–<150"), (200, "150–<200"), (250, "200–<250"), (math.inf, "≥250"))


@dataclass(frozen=True)
class Track:
    capture: int
    n_frames: int
    r2: float
    speed_mm_s: float
    diameter_um: float | None


def compare_captures(tracks, comparison, min_count, demo):
    bins = defaultdict(list)
    for track in tracks:
        if track.diameter_um is not None:
            label = next(label for upper, label in DIAMETER_BINS if track.diameter_um < upper)
            bins[track.capture, label].append(track.speed_mm_s)

    early, *late = comparison
    labels = " | ".join(f"C{capture} 中位数 (n)" for capture in comparison)
    differences = " | ".join(f"C{early}−C{capture}" for capture in late)
    lines = [f"| 粒径 µm | {labels} | {differences} | 定量对比 |", "|" + "---|" * (len(comparison) + len(late) + 2)]
    adequate_differences = []
    for _, label in DIAMETER_BINS:
        groups = [bins[capture, label] for capture in comparison]
        medians = [median(group) if group else None for group in groups]
        values = [f"{value:.3f} ({len(group)})" if value is not None else "— (0)" for value, group in zip(medians, groups)]
        adequate = all(len(group) >= min_count for group in groups)
        if adequate:
            deltas = [medians[0] - value for value in medians[1:]]
            adequate_differences.extend(deltas)
            values.extend(f"{difference:+.3f}" for difference in deltas)
        else:
            values.extend("—" for _ in late)
        status = "可比" if adequate else "至少一段样本不足"
        lines.append("| " + " | ".join([label, *values, status]) + " |")

    lines.append("")
    if len(adequate_differences) >= 2 * len(late) and min(adequate_differences) > 0:
        lo, hi = min(adequate_differences), max(adequate_differences)
        lines.append(f"偏快信号：C{early} 在所有可比粒径档均偏快，组间中位数差为 +{lo:.3f} 至 +{hi:.3f} mm/s。")
        if demo:
            lines.append("结合该先导组的记录，标记为疑似投样羽流影响。组间差值只作为诊断线索。")
        else:
            lines.append("可结合对应工况记录复核成因。")
    else:
        lines.append("当前对比未显示跨至少两个可比粒径档的一致偏快信号。")
    return lines
