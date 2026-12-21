"""Apply today's changes to the page as published (Evan's design file is on his Mac, which is off).
The published page holds extras.js and the rooms.js snippets word for word, so swapping the old text
for the new text, then applying build_page.redesign, gives the same page a rebuild would."""
import sys, importlib.util
from pathlib import Path
live, page, old_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
spec = importlib.util.spec_from_file_location("build_page", page / "build_page.py"); bp = importlib.util.module_from_spec(spec); spec.loader.exec_module(bp)
s = live.read_text()
s = bp.swap(s, (old_dir / "extras.old.js").read_text(), (page / "extras.js").read_text())
snips = lambda t: {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1] for p in t.split("//@@ ") if p.strip()}
old, new = snips((old_dir / "rooms.old.js").read_text()), snips((page / "rooms.js").read_text())
for k in old:
    if old[k] != new[k]: s = bp.swap(s, old[k], new[k]); print("room changed:", k)
s = bp.redesign(s)
if len(sys.argv) > 5:   # a test copy: let the test reach the cameras
    s = bp.swap(s, "window.__cityUp=true;", "window.__T={camera,controls,CITY,officeCam,officeControls,scene,towers};\nwindow.__cityUp=true;")
out.parent.mkdir(parents=True, exist_ok=True); out.write_text(s); print(out, len(s))
