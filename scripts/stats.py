"""Recount topics and update the stats line in README.md.

Usage: python3 scripts/stats.py            (rewrite README)
       python3 scripts/stats.py --check    (exit 1 if README is out of date)
"""
import glob, re, sys, datetime

rows = 0
complete = 0
for path in sorted(glob.glob("stages/*/README.md")):
    for line in open(path, encoding="utf-8"):
        if not line.startswith("| ") or line.startswith("| Topic") or line.startswith("|---"):
            continue
        cells = re.split(r"(?<!\\)\|", line.rstrip("\n"))
        rows += 1
        if all(c.strip() not in ("", "—") for c in cells[2:5]):
            complete += 1

today = datetime.date.today().strftime("%B %Y")
stats = f"Topics: {rows}. With a video, an article and a project: {complete}. Last checked: {today}."
text = open("README.md", encoding="utf-8").read()
new = re.sub(r"<!--stats-->.*?<!--/stats-->", f"<!--stats-->{stats}<!--/stats-->", text, flags=re.S)
if "--check" in sys.argv:
    cur = re.search(r"<!--stats-->(.*?)<!--/stats-->", text, re.S)
    ok = cur and cur.group(1).split(" Last checked")[0] == stats.split(" Last checked")[0]
    print("README stats up to date" if ok else "README stats out of date")
    sys.exit(0 if ok else 1)
open("README.md", "w", encoding="utf-8").write(new)
print(stats)
