#!/usr/bin/env python3
"""Turn the Scalp City PD design into the towers page.

    python3 build_page.py design.html out/index.html            # loads data.json beside it
    python3 build_page.py design.html out/preview.html data.json  # one file, data inside

The design's own renderer is kept as it is. Only the FEED block is replaced,
plus a few labels, the start-up lines and the added Desk panel.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def swap(s: str, old: str, new: str, count: int = 1) -> str:
    assert s.count(old) == count, f"expected {count} of {old[:60]!r}, found {s.count(old)}"
    return s.replace(old, new)


def build(design: str, data: dict | None) -> str:
    s = design
    a = s.index("/* ========================= FEED — the only block to replace")
    b = s.index("/* ============================ SCENE ============================ */")
    s = s[:a] + (HERE / "feed.js").read_text() + "\n" + s[b:]

    s = swap(s, "<title>Scalp City PD</title>",
             "<title>Scalp City PD</title>\n"
             '<meta name="claude:search" content="Scalp City PD is a 3D city that shows a paper-trading record: '
             "three towers for QQQ, SPY and IWM around a central Vault holding the day's result. Replay a recorded "
             "day from the opening bell, open a tower for its chart and trade log, and open the Desk for risk levels, "
             'switches and signals. A trading dashboard drawn as a night skyline.">')
    s = swap(s, "<style>[hidden]{display:none!important}</style>",
             "<style>[hidden]{display:none!important}</style>\n<style>\n" + (HERE / "desk.css").read_text() + "</style>")
    s = swap(s, '<button class="btn" id="statsbtn" type="button" aria-pressed="false">Stats</button>',
             '<button class="btn" id="statsbtn" type="button" aria-pressed="false">Stats</button>\n'
             '    <button class="btn" id="deskbtn" type="button" aria-pressed="false">Desk</button>')
    s = swap(s, '  <div id="hint">', (HERE / "desk.html").read_text() + '  <div id="hint">')
    s = swap(s, "g.fillText('TARGET '+FMT.plain(b.target), 42, 388);",
             "g.fillText(LABELS.target+' '+FMT.plain(b.target), 42, 388);")
    s = swap(s, "g.fillText('TODAY', x0, 26);", "g.fillText(LABELS.theDay, x0, 26);")
    # the ticker: a line that already starts with the tower's name does not get the name twice
    s = swap(s, "'<span>'+esc(it.t)+' '+esc(it.name)+' <b class=\"'+(it.good?'up':'down')+'\">'+esc(it.text)+'</b></span>'",
             "'<span>'+esc(it.t)+' '+(String(it.text).startsWith(it.name)?'':esc(it.name)+' ')+'<b class=\"'+(it.good?'up':'down')+'\">'+esc(it.text)+'</b></span>'")
    s = swap(s, "// warm the simulation so the city opens mid-morning with a day already behind it\n"
                "startDay();\nfor(let i=0;i<2100;i++) advance(STEP);\nmarket.bell=null;\n",
             (HERE / "desk.js").read_text() +
             "// the city opens on the latest recorded day, at its end\nshowEnd();\nmarket.bell=null;\n")
    # while the clock follows New York's real time, the feed writes the clock pill
    s = swap(s, "clockEl.textContent=(market.replay?LABELS.replaying", "clockEl.textContent=cityLabel()||(market.replay?LABELS.replaying")
    # the weather comes from the forecast in the data file when it has this hour
    s = swap(s, "function fetchWeather(){\n  try{",
             "function fetchWeather(){\n  const fc=cityWeather(); if(fc){ wxLive=fc; if(WX.manual<0){ try{ readWeather(fc); }catch(e){} } return; }\n  try{")
    # the speed button belongs to a replay only
    s = swap(s, '<button class="btn" id="speedbtn" type="button">Speed ×1</button>',
             '<button class="btn" id="speedbtn" type="button" hidden>Speed ×1</button>')
    s = swap(s, "if(wasReplay && !market.replay){ speed=1; speedBtn.textContent='Speed ×1'; }",
             "speedBtn.hidden=!market.replay; if(wasReplay && !market.replay){ speed=1; speedBtn.textContent='Speed ×1'; }")

    s = swap(s, "if(simT<tBefore || (repBefore && !market.replay)){ rebuildTape(); drawTape(); }",
             "if(simT<tBefore || (repBefore && !market.replay) || market.jumped){ market.jumped=false; rebuildTape(); drawTape(); }")
    if data is not None:
        blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        s = swap(s, '<script type="importmap">', "<script>window.__DATA__=" + blob + ";</script>\n\n"
                 '<script type="importmap">')
    return s


if __name__ == "__main__":
    design, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(design.read_text(), data))
    print(f"{out}: {out.stat().st_size:,} bytes" + (" (data inside)" if data is not None else " (loads data.json)"))
