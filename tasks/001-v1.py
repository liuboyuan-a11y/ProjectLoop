from pathlib import Path

def run(save, data):
    lines = Path("inputs/demo.txt").read_text(encoding="utf8").splitlines()
    if not lines:
        raise ValueError("Empty input")
    for i in range(data.get("count", 0), len(lines)):
        data.update(count=i+1, total=data.get("total", 0)+int(lines[i], 10))
        save()
    return data
