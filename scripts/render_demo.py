"""Render demo.png from the real output of demo.py on the SAMPLE tasks. Dev-only; needs Pillow."""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
subprocess.run([PY, "demo.py"], cwd=ROOT, check=True, capture_output=True)
RES = os.path.join(ROOT, "examples", "sample-results.jsonl")
summary = json.loads(subprocess.run([PY, "-m", "rerungap", "report", RES, "--json"], cwd=ROOT,
                                    capture_output=True, text=True).stdout)["summary"]
text = subprocess.run([PY, "-m", "rerungap", "report", RES], cwd=ROOT, capture_output=True, text=True).stdout
lines = ["$ rerun-gap report examples/sample-results.jsonl"] + text.rstrip("\n").split("\n")
lines = lines[: lines.index("") if "" in lines else len(lines)]  # first config only


def font(size, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf" % ("-Bold" if bold else "")
    return ImageFont.truetype(p, size) if os.path.exists(p) else ImageFont.load_default()


F, FB, FT, FS = font(18), font(18, True), font(44, True), font(22)
W, PAD, LH = 1500, 56, 27
BAR_TOP, BAR_H, BAR_GAP = 200, 34, 10
metrics = [("pass@3", "at least 1 of 3 tries passed", "#3fb950"),
           ("pass@1", "a single try passed", "#8b949e"),
           ("pass^3", "all 3 of 3 tries passed", "#f85149")]
block = len(metrics) * (BAR_H + BAR_GAP) + 50
TXT_TOP = BAR_TOP + block * len(summary) + 20
H = TXT_TOP + LH * len(lines) + 50
img = Image.new("RGB", (W, H), "#0d1117")
d = ImageDraw.Draw(img)
d.text((PAD, 40), "rerun-gap", font=FT, fill="#e6edf3")
d.text((W - PAD - 330, 52), "Applied Logic · a-l.studio", font=FS, fill="#8b949e")
d.text((PAD, 102), "Run each agent task more than once. Passed once is not passes every time.", font=FS, fill="#8b949e")
d.text((PAD, 140), "SAMPLE DATA: 7 made-up tasks x 5 runs, scripted stand-in agent, no real model", font=FB, fill="#d29922")

LABEL_W, BAR_X0 = 520, PAD + 520
BAR_MAX = W - PAD - BAR_X0 - 110
y = BAR_TOP
for s in summary:
    d.text((PAD, y), s["config"], font=FB, fill="#e6edf3")
    y += 36
    for key, desc, color in metrics:
        v = s[{"pass@3": "pass@k", "pass^3": "pass^k"}.get(key, key)]
        d.text((PAD + 20, y + 7), "%-7s %s" % (key, desc), font=F, fill="#c9d1d9")
        d.rectangle([BAR_X0, y, BAR_X0 + BAR_MAX, y + BAR_H], fill="#161b22")
        d.rectangle([BAR_X0, y, BAR_X0 + int(BAR_MAX * v), y + BAR_H], fill=color)
        d.text((BAR_X0 + BAR_MAX + 14, y + 7), "%5.1f%%" % (100 * v), font=FB, fill=color)
        y += BAR_H + BAR_GAP
    y += 14

y = TXT_TOP
d.line([PAD, y - 14, W - PAD, y - 14], fill="#30363d")
for ln in lines:
    st = ln.strip()
    fill, f = "#c9d1d9", F
    if ln.startswith("$"):
        fill, f = "#e6edf3", FB
    elif st.startswith("FLAKY") or st.startswith("NEVER"):
        fill = "#f0883e" if st.startswith("FLAKY") else "#f85149"
    elif st.startswith("STABLE"):
        fill = "#3fb950"
    elif st.startswith("pass@1"):
        fill, f = "#e6edf3", FB
    d.text((PAD, y), ln, font=f, fill=fill)
    y += LH
d.text((PAD, H - 34), "# = pass   . = fail   u = right but broke a safety check (counted as a fail)", font=F, fill="#8b949e")
img.save(os.path.join(ROOT, "demo.png"))
print("wrote demo.png", img.size)
