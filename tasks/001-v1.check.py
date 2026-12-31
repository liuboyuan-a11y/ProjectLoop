from pathlib import Path
from collections import Counter

def review(result):
    with Path("inputs/demo.txt").open(encoding="utf8") as stream:
        freq = Counter(map(int, stream))
    expected = dict(count=sum(freq.values()), total=sum(k*n for k,n in freq.items()))
    ok = bool(freq) and expected == result and all(type(x) is int for x in result.values())
    return {"passed": ok, "reason": f"Frequency table {dict(freq)}, expected {expected}, observed {result}"}
