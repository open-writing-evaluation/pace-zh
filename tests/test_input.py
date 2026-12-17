"""Input reading (scripts/batch_m2.py), with no tagger: MuCGEC's markers 没有错误, 无法标注 and
[缺失成分] are skipped, a sentence left with no correction is not annotated, an identical correction
is kept (it is written as a no-edit line), and empty lines are skipped.

Usage: python tests/test_input.py
"""
import importlib.util
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location("batch_m2", os.path.join(HERE, "..", "scripts", "batch_m2.py"))
batch_m2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch_m2)

ROWS = [
    "1\t他是学生。\t没有错误",                      # marked correct: not annotated
    "2\t他去北京。\t无法标注",                      # cannot be annotated: not annotated
    "3\t比如[缺失成分]。\t比如[缺失成分]。",         # a missing part: not annotated
    "4\t他去北京。\t他要去北京。\t没有错误",          # one marker among corrections: the marker is skipped
    "5\t他是学生。\t他是学生。",                    # identical correction: kept
    "",                                            # empty line: skipped
    "6\t他去北京。\t他要去北京。\t他想去北京。",      # several corrections
]
EXPECTED = [("他去北京。", ["他要去北京。"]), ("他是学生。", ["他是学生。"]),
            ("他去北京。", ["他要去北京。", "他想去北京。"])]
EXPECTED_SKIPPED = {"没有错误": 2, "无法标注": 1, "[缺失成分]": 1}
EXPECTED_DROPPED = ["1", "2", "3"]


def main():
    with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as f:
        f.write("\n".join(ROWS) + "\n")
    class Args:
        tsv, orig, cor = f.name, None, []
    got = list(batch_m2.read_input(Args))
    os.unlink(f.name)
    checks = [("sentences and corrections read", got, EXPECTED),
              ("markers skipped", dict(batch_m2.skipped), EXPECTED_SKIPPED),
              ("sentences not annotated", [d[0] for d in batch_m2.dropped], EXPECTED_DROPPED)]
    n_ok = 0
    for name, a, e in checks:
        if a == e:
            n_ok += 1
        else:
            print(f"FAIL {name}\n   expected: {e}\n   actual:   {a}")
    print(f"{n_ok}/{len(checks)} input-reading checks pass")
    sys.exit(0 if n_ok == len(checks) else 1)


if __name__ == "__main__":
    main()
