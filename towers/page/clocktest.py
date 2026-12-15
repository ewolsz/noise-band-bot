#!/usr/bin/env python3
"""Clock checks for the Scalp City page: set the time, read the clock pill and the Vault.
The 'refresh' case swaps the data file while the page is paused, as the after-close refresh does."""
import functools, http.server, json, shutil, socketserver, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).resolve().parent
VENDOR = HERE / "vendor" / "node_modules" / "three"

def serve(d):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d)); h.log_message = lambda *a, **k: None
    s = socketserver.TCPServer(("127.0.0.1", 0), h); threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_address[1]

def route(r):
    u = r.request.url
    if "three@0.160.0/" in u:
        f = VENDOR / u.split("three@0.160.0/")[1].split("?")[0]
        return r.fulfill(status=200, content_type="text/javascript", body=f.read_bytes()) if f.exists() else r.fulfill(status=404, body="")
    return r.continue_() if "127.0.0.1" in u else r.abort()

def look(pg):
    g = lambda s: pg.evaluate("s=>{const e=document.querySelector(s);return e?e.innerText:null}", s)
    return {"clock": g("#mktclock"), "vault": [g("#vaultlabel"), g("#vaulttotal")], "paused_class": pg.evaluate("document.body.classList.contains('sc-paused')"), "replay": g("#replaybtn"), "wx": g("#wx"), "speed_hidden": pg.evaluate("document.getElementById('speedbtn').hidden")}

STUB = """
window.__calls = [];
window.claude = { use: async (n) => n !== 'mcp' ? null : {
  callTool: async (server, tool, input) => {
    window.__calls.push([server, tool, input]);
    if (window.__fail) { const e = new Error('x'); e.code = window.__fail; throw e; }
    return { payload: { ok: true } };
  } } };
"""

def case(name, page_dir, now, w=1280, h=800, after=None, shot=None, stub=False):
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        pg = b.new_context(viewport={"width": w, "height": h}, color_scheme="dark").new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" and "net::" not in m.text else None)
        pg.route("**/*", route); pg.clock.set_fixed_time(now)
        if stub: pg.add_init_script(STUB)
        pg.goto(f"http://127.0.0.1:{serve(page_dir)}/index.html", wait_until="domcontentloaded")
        pg.wait_for_function("window.__cityUp===true", timeout=120000); pg.wait_for_timeout(2500)
        out = {"first": look(pg)}
        if after: after(pg, out, Path(page_dir))
        if shot: pg.screenshot(path=str(HERE / "shots" / shot))
        body = pg.evaluate("document.body.innerText")
        out["bad_text"] = [x for x in ("undefined", "NaN", "[object Object]") if x in body]; out["errors"] = errs
        out["overflow_x"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        b.close()
    print(name, json.dumps(out, ensure_ascii=False))

def tmp_copy(src):
    d = Path(tempfile.mkdtemp()); [shutil.copy(f, d / f.name) for f in Path(src).iterdir() if f.suffix in (".html", ".json")]; return d

def refresh(pg, out, d):                      # the day's record arrives while the page is open and paused
    shutil.copy(HERE / "test" / "data.json", d / "data.json")
    pg.wait_for_timeout(31000); pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(2500)
    out["after_refresh"] = look(pg)
    pg.click("#deskbtn"); pg.wait_for_timeout(500)
    out["desk_kpis"] = pg.evaluate("document.querySelector('#k-kpis').innerText").replace("\n", " ")[:160]
    out["news_cap"] = pg.evaluate("document.querySelector('#k-newscap').innerText"); pg.click("#k-close")

def replay(pg, out, d):                       # a replay runs from the bell, then the clock goes back to real time
    pg.click("#replaybtn"); pg.wait_for_timeout(1500); out["in_replay"] = look(pg)
    pg.click("#replaybtn"); pg.wait_for_timeout(1500); out["after_skip"] = look(pg)

def notes(pg, out, d):
    pg.click("#deskbtn"); pg.wait_for_timeout(800)
    out["notes"] = [pg.evaluate("document.querySelector(s).innerText", ) if False else pg.evaluate("s=>document.querySelector(s).innerText", s) for s in ("#k-notesday", "#k-notes", "#k-notescap")]
    out["note_links"] = pg.evaluate("[...document.querySelectorAll('#k-notes a')].map(a=>a.href)")
    pg.evaluate("document.querySelector('#k-notes').scrollIntoView()"); pg.wait_for_timeout(200)

def sw(pg, out, d, fail=None):
    q = lambda s: pg.evaluate("s=>{const e=document.querySelector(s);return e&&!e.hidden?e.innerText:null}", s)
    pg.click("#deskbtn"); pg.wait_for_timeout(600)
    if fail: pg.evaluate(f"window.__fail={fail!r}")
    pg.click('#k-switches button[data-t="IWM"][data-k="chop_filter"]'); pg.wait_for_timeout(300)
    out["ask"] = q("#k-swask"); out["msg_before"] = q("#k-swmsg")
    if q("#k-swask"):
        pg.click("#k-swask button.go"); pg.wait_for_timeout(600)
    out["calls"] = pg.evaluate("window.__calls||null")
    out["chip"] = pg.evaluate("document.querySelector('#k-switches button[data-t=\"IWM\"][data-k=\"chop_filter\"]').innerText")
    out["msg"] = q("#k-swmsg"); out["link"] = pg.evaluate("[...document.querySelectorAll('#k-swmsg a')].map(a=>a.href)")
    out["cap"] = q("#k-swcap")
    pg.evaluate("document.querySelector('#k-switches').scrollIntoView()"); pg.wait_for_timeout(200)
    if not fail and out["calls"] is not None:       # the sent mark survives a reload of the same build
        pg.reload(wait_until="domcontentloaded"); pg.wait_for_function("window.__cityUp===true", timeout=120000); pg.wait_for_timeout(2000)
        pg.click("#deskbtn"); pg.wait_for_timeout(500)
        out["chip_after_reload"] = pg.evaluate("document.querySelector('#k-switches button[data-t=\"IWM\"][data-k=\"chop_filter\"]').innerText")
        pg.click('#k-switches button[data-t="ALL"][data-k="all_stop"]'); pg.wait_for_timeout(300)
        out["ask_allstop"] = q("#k-swask")
        pg.click("#k-swask button:not(.go)"); pg.wait_for_timeout(200)
        pg.click('#k-switches button[data-t="IWM"][data-k="chop_filter"]'); pg.wait_for_timeout(300)
        out["retap_within_4min"] = q("#k-swmsg")
        pg.clock.set_fixed_time("2026-12-15T15:05:00Z")          # five minutes later
        pg.click('#k-switches button[data-t="IWM"][data-k="chop_filter"]'); pg.wait_for_timeout(300)
        out["retap_later_ask"] = q("#k-swask")
        pg.click("#k-swask button.go"); pg.wait_for_timeout(600)
        out["calls_after_back_on"] = pg.evaluate("window.__calls.map(c=>c[2].text)")
        out["chip_back_on"] = pg.evaluate("document.querySelector('#k-switches button[data-t=\"IWM\"][data-k=\"chop_filter\"]').innerText")
        pg.click('#k-switches button[data-t="ALL"][data-k="all_stop"]'); pg.wait_for_timeout(300)
        pg.click("#k-swask button:not(.go)"); pg.wait_for_timeout(200)
        out["after_cancel"] = q("#k-swask")

def flip_file(d, tower, key, value, minute):
    j = json.loads((d / "data.json").read_text())
    j["toggles"]["towers"][tower][key] = value
    j["built"] = f"Dec 15, 2026 10:{minute:02d} AM ET"; j["built_at"] = j.get("built_at", 0) + 60000 * minute
    (d / "data.json").write_text(json.dumps(j))

def sw2(pg, out, d):                               # off, confirmed by a rebuilt file; back on, confirmed; then a change that never lands
    q = lambda s: pg.evaluate("s=>{const e=document.querySelector(s);return e&&!e.hidden?e.innerText:null}", s)
    chip = lambda: pg.evaluate("document.querySelector('#k-switches button[data-t=\"IWM\"][data-k=\"chop_filter\"]').innerText")
    pg.click("#deskbtn"); pg.wait_for_timeout(600)
    pg.click('#k-switches button[data-t="IWM"][data-k="chop_filter"]'); pg.wait_for_timeout(300)
    out["1_ask"] = q("#k-swask"); pg.click("#k-swask button.go"); pg.wait_for_timeout(500)
    out["1_sent"] = [chip(), q("#k-swmsg")]
    flip_file(d, "IWM", "chop_filter", False, 3)    # what the silent task publishes once GitHub has the change
    pg.wait_for_timeout(27000)
    out["1_confirmed"] = [chip(), q("#k-swmsg"), q("#k-swcap")]
    pg.click('#k-switches button[data-t="IWM"][data-k="chop_filter"]'); pg.wait_for_timeout(300)
    out["2_ask"] = q("#k-swask"); pg.click("#k-swask button.go"); pg.wait_for_timeout(500)
    out["2_sent"] = chip()
    flip_file(d, "IWM", "chop_filter", True, 6)
    pg.wait_for_timeout(27000)
    out["2_confirmed"] = [chip(), q("#k-swmsg")]
    pg.click('#k-switches button[data-t="SPY"][data-k="trend_filter"]'); pg.wait_for_timeout(300)
    pg.click("#k-swask button.go"); pg.wait_for_timeout(500)
    out["3_sent"] = pg.evaluate("document.querySelector('#k-switches button[data-t=\"SPY\"][data-k=\"trend_filter\"]').innerText")
    pg.clock.set_fixed_time("2026-12-15T15:08:00Z")  # 8 minutes on, nothing arrived
    pg.wait_for_timeout(27000)
    out["3_expired"] = [pg.evaluate("document.querySelector('#k-switches button[data-t=\"SPY\"][data-k=\"trend_filter\"]').innerText"), q("#k-swmsg")]
    out["calls"] = pg.evaluate("window.__calls.map(c=>c[2].text+' via '+c[2].trigger_id)")
    out["vault_after"] = pg.evaluate("document.querySelector('#vaulttotal').innerText")

which = sys.argv[1] if len(sys.argv) > 1 else "all"
real, test = HERE / "out", HERE / "test"
C = {
 "refresh":  lambda: case("C paused 3:45PM then record arrives", tmp_copy(real), "2026-12-15T20:45:00Z", after=refresh, shot="s-refreshed.png"),
 "weekend":  lambda: case("D Saturday 2PM", real, "2026-12-19T19:00:00Z"),
 "late":     lambda: case("E Tue 5:30PM, no record", real, "2026-12-15T22:30:00Z"),
 "premkt":   lambda: case("F Tue 7:10AM", real, "2026-12-15T12:10:00Z"),
 "fresh":    lambda: case("G Tue 3:50PM, record in (made-up test record)", test, "2026-12-15T20:50:00Z", after=replay),
 "evening":  lambda: case("H Tue 9:40PM, record in (test)", test, "2026-12-16T02:40:00Z"),
 "nextam":   lambda: case("I Wed 9:10AM paused, yesterday on show (test)", test, "2026-12-16T14:10:00Z", after=replay),
 "phone":    lambda: case("J phone night", real, "2026-12-15T05:53:00Z", w=390, h=844, shot="s-phone-night.png"),
 "phonep":   lambda: case("K phone paused", real, "2026-12-15T15:30:00Z", w=390, h=844),
 "notes":    lambda: case("L notes card (made-up notes)", test, "2026-12-16T02:40:00Z", after=notes, shot="s-notes.png"),
 "notesph":  lambda: case("M notes card phone", test, "2026-12-16T02:40:00Z", w=390, h=844, after=notes, shot="s-notes-phone.png"),
 "swnull":   lambda: case("S1 switch, no connector (plain browser)", real, "2026-12-15T15:00:00Z", after=sw, shot="s-sw-null.png"),
 "swok":     lambda: case("S2 switch, connector stand-in", real, "2026-12-15T15:00:00Z", after=sw, stub=True, shot="s-sw-ok.png"),
 "swphone":  lambda: case("S3 switch on phone", real, "2026-12-15T15:00:00Z", w=390, h=844, after=sw, stub=True, shot="s-sw-phone.png"),
 "swappr":   lambda: case("S4 switch, approval needed", real, "2026-12-15T15:00:00Z", after=lambda pg,o,d: sw(pg,o,d,"approval_required"), stub=True),
 "swvague":  lambda: case("S5 switch, no clear answer", real, "2026-12-15T15:00:00Z", after=lambda pg,o,d: sw(pg,o,d,"upstream_error"), stub=True),
 "swround":  lambda: case("S6 switch off and back on, confirmed by the page", tmp_copy(real), "2026-12-15T15:00:00Z", after=sw2, stub=True, shot="s-sw-round.png"),
 "holiday":  lambda: case("N Fri Dec 25 11AM (closed)", real, "2026-12-25T16:00:00Z"),
}
for k in (C if which == "all" else which.split(",")):
    C[k]()
