"""离线演示。全部文本、回答和数值为虚构测试样例。"""
from types import SimpleNamespace
from checks import AnswerError, Track, compare_captures, verify_claims


def check_quote():
    original = "Only blue fabric is available for this sample order."
    passages = {"E1": SimpleNamespace(text=original)}
    print("一、引句核对 | 虚构的样衣说明")
    print("E1", original)
    cases = [
        ("E1", original, "样衣只提供蓝色。", True),
        ("E2", original, "样衣只提供蓝色。", False),
        ("E1", original.replace("blue", "red"), "样衣只提供红色。", False),
        ("E1", original, "样衣只提供红色。", True),
    ]
    for source, quote, text, expected in cases:
        answer = {"status": "answered", "claims": [
            {"source": source, "quote": quote, "text": text}
        ]}
        try:
            verify_claims(answer, passages)
            ok, reason = True, "引句可定位"
        except AnswerError as error:
            ok, reason = False, str(error)
        print(f"{source} | {text} | {reason}")
        if ok != expected:
            raise AssertionError(reason)
    print("最后一条把蓝色说成红色，引用校验仍通过。需要核对原意。")


def check_threshold():
    print("\n二、样本量门槛 | 虚构轨迹，速度单位 mm/s")
    # 同一粒径档内，两组的中位数分别为 4 和 2。
    tracks = [Track(group, 20, 0.999, speed, 120.0)
              for group, speed in [(1, 3), (1, 4), (1, 5), (2, 2)]]
    for threshold in (2, 1):
        rows = compare_captures(tracks, [1, 2], threshold, demo=False)
        row = next(line for line in rows if line.startswith("| 100–<150"))
        if threshold == 2:
            print(rows[0])
        print(row, f"每组最低 {threshold} 条")
        if ("+2.000" in row) != (threshold == 1):
            raise AssertionError(row)
    print("只改变展示门槛，数据量没有增加。第二组仅一条，不宜推断稳定差异。")


if __name__ == "__main__":
    check_quote()
    check_threshold()
