#!/usr/bin/env python3
"""Open the built page in a headless browser and look at it.
    python3 shoot.py out/index.html shots [steps...]
"""
import http.server, os, socketserver, sys, threading, time, functools, json
from pathlib import Path
from playwright.sync_api import sync_playwright

page_file = Path(sys.argv[1]).resolve(); shots = Path(sys.argv[2]); shots.mkdir(exist_ok=True)
VENDOR = Path(__file__).resolve().parent / "vendor" / "node_modules" / "three"
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(page_file.parent))
handler.log_message = lambda *a, **k: None
srv = socketserver.TCPServer(("127.0.0.1", 0), handler); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

def route(r):
    u = r.request.url
    if "cdn.jsdelivr.net/npm/three@0.160.0/" in u:
        rel = u.split("three@0.160.0/")[1].split("?")[0]
        f = VENDOR / rel
        return r.fulfill(status=200, content_type="text/javascript", body=f.read_bytes()) if f.exists() else r.fulfill(status=404, body="")
    if "127.0.0.1" in u:
        return r.continue_()
    return r.abort()            # fonts, weather: not reachable from here

def run(name, w, h, scheme, actions):
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, device_scale_factor=1)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:300]))
        pg.on("console", lambda m: errs.append("console: " + m.text[:300]) if m.type == "error" and "ERR_FAILED" not in m.text and "net::" not in m.text else None)
        pg.route("**/*", route)
        if os.environ.get("SC_NOW"):            # pretend it is this moment, e.g. 2026-12-15T05:53:00Z
            pg.clock.set_fixed_time(os.environ["SC_NOW"])
        t0 = time.time()
        pg.goto(f"http://127.0.0.1:{port}/{page_file.name}", wait_until="domcontentloaded")
        pg.wait_for_function("window.__cityUp===true", timeout=120000)
        pg.wait_for_timeout(2500)
        out = {"boot_s": round(time.time() - t0, 1)}
        actions(pg, out, lambda tag: pg.screenshot(path=str(shots / f"{name}-{tag}.png")))
        body = pg.evaluate("document.body.innerText")
        out["bad_text"] = [w for w in ("undefined", "NaN", "[object Object]", "null") if w in body]
        out["errors"] = errs
        out["overflow_x"] = pg.evaluate("document.documentElement.scrollWidth > innerWidth")
        b.close()
    print(name, json.dumps(out, indent=1))

def txt(pg, sel):
    return pg.evaluate("s=>{const e=document.querySelector(s);return e?e.innerText:null}", sel)

def basic(pg, out, shot):
    out["clock"] = txt(pg, "#mktclock"); out["vault"] = [txt(pg, "#vaultlabel"), txt(pg, "#vaulttotal"), txt(pg, "#vaultsub"), txt(pg, "#vaultnote")]
    out["note"] = txt(pg, "#simnote"); out["tape"] = txt(pg, "#tape"); out["replaybtn"] = txt(pg, "#replaybtn")
    out["badges"] = txt(pg, "#badges")
    shot("city")
    pg.click("#deskbtn"); pg.wait_for_timeout(400)
    out["desk_sub"] = txt(pg, "#k-sub"); out["desk_kpis"] = txt(pg, "#k-kpis"); out["desk_bots"] = txt(pg, "#k-bots")
    out["desk_sw"] = txt(pg, "#k-switches"); out["desk_sig"] = txt(pg, "#k-sig"); out["desk_caps"] = [txt(pg, "#k-chartcap"), txt(pg, "#k-botcap"), txt(pg, "#k-swcap")]
    out["desk_scroll_inside"] = pg.evaluate("(()=>{const t=document.querySelector('.k-table').parentElement;return [t.scrollWidth,t.clientWidth]})()")
    shot("desk")
    pg.evaluate("document.querySelector('#desk .h-body').scrollTo(0, 9999)"); pg.wait_for_timeout(200); shot("desk-bottom")
    news = lambda: {"day": txt(pg, "#k-newsday"), "cap": txt(pg, "#k-newscap"), "flags": txt(pg, "#k-newsbar"),
                    "rows": pg.evaluate("document.querySelectorAll('#k-news tr').length"),
                    "first": pg.evaluate("(()=>{const r=document.querySelectorAll('#k-news tr')[1];return r?[r.innerText,r.querySelector('a').href]:null})()")}
    out["news"] = news()
    if pg.evaluate("document.querySelectorAll('#k-newsbar .k-flag').length") > 1:
        pg.click("#k-newsbar .k-flag:nth-child(2)"); pg.wait_for_timeout(200); out["news_filtered"] = news(); shot("desk-news")
        pg.click("#k-newsbar .k-flag:nth-child(1)"); pg.wait_for_timeout(100); out["news_all_again"] = news()["rows"]
    out["notes"] = [txt(pg, "#k-notesday"), (txt(pg, "#k-notes") or "")[:400], txt(pg, "#k-notescap")]
    out["news_scroll_inside"] = pg.evaluate("(()=>{const t=document.querySelector('.k-newslist');return [t.scrollWidth,t.clientWidth,t.scrollHeight,t.clientHeight]})()")
    pg.click("#k-close")

if __name__ == "__main__":
    which = sys.argv[3] if len(sys.argv) > 3 else "all"
    if which in ("all", "desktop"): run("desktop-dark", 1280, 800, "dark", basic)
    if which in ("all", "mobile"):  run("mobile-light", 390, 844, "light", basic)

def replay(pg, out, shot):
    out["end_vault"] = txt(pg, "#vaulttotal"); out["end_badges"] = txt(pg, "#badges"); out["end_tape"] = (txt(pg, "#tape") or "")[:160]
    out["leaderboard"] = txt(pg, "#board")
    shot("end")
    pg.click("#deskbtn"); pg.wait_for_timeout(400); out["desk_kpis"] = txt(pg, "#k-kpis"); out["desk_bots"] = txt(pg, "#k-bots"); out["desk_sig"] = txt(pg, "#k-sig"); shot("desk"); pg.click("#k-close")
    pg.click("#replaybtn"); pg.wait_for_timeout(300)
    out["replay_start"] = [txt(pg, "#mktclock"), txt(pg, "#vaulttotal"), txt(pg, "#replaybtn")]
    for _ in range(4): pg.click("#speedbtn")
    out["speed"] = txt(pg, "#speedbtn")
    pg.wait_for_timeout(14000)
    out["replay_mid"] = [txt(pg, "#mktclock"), txt(pg, "#vaulttotal"), txt(pg, "#badges")]
    pg.click("#heat .tile"); pg.wait_for_timeout(1200)
    out["detail"] = [txt(pg, "#d-name"), txt(pg, "#d-sub"), txt(pg, "#d-sig"), txt(pg, "#d-earned"), txt(pg, "#d-trades"), txt(pg, "#d-win")]
    out["detail_log"] = (txt(pg, "#d-log") or "")[:500]
    shot("detail")
    pg.click("#d-close")
    pg.click("#replaybtn"); pg.wait_for_timeout(600)
    out["after_skip"] = [txt(pg, "#mktclock"), txt(pg, "#vaulttotal"), txt(pg, "#replaybtn")]
    pg.click("#heat .tile"); pg.wait_for_timeout(800); shot("detail-end"); out["detail_end"] = [txt(pg, "#d-earned"), txt(pg, "#d-trades"), txt(pg, "#d-win")]

if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "replay":
    run("test-replay", 1280, 800, "dark", replay)

def rooms(pg, out, shot):
    # into the Vault, open History, pick the earlier day from the calendar, then into a tower's office
    pg.mouse.click(640, 515); pg.wait_for_timeout(6000)       # the Vault dome sits at the centre of the view
    out["in_vault"] = pg.evaluate("document.body.className"); shot("vault")
    if pg.is_visible("#histbtn"):
        pg.click("#histbtn"); pg.wait_for_timeout(700)
        out["hist_title"] = [txt(pg, "#h-title"), txt(pg, "#h-prog")]; out["hist_kpis"] = txt(pg, "#h-kpis")
        out["hist_cells"] = pg.evaluate("[...document.querySelectorAll('#h-cal .h-cell')].map(c=>c.dataset.k)")
        shot("history")
        pg.click("#h-cal .h-cell"); pg.wait_for_timeout(1500)
        out["after_pick"] = txt(pg, "#mktclock")
    pg.click("#backbtn"); pg.wait_for_timeout(3500)
    pg.click("#replaybtn") if "SKIP" in (txt(pg, "#replaybtn") or "") else None
    pg.wait_for_timeout(1200); out["picked_day_end"] = [txt(pg, "#mktclock"), txt(pg, "#vaulttotal")]; out["tape_after_skip"] = (txt(pg, "#tape") or "")[:120]
    pg.click("#heat .tile"); pg.wait_for_timeout(900); pg.click("#d-visit"); pg.wait_for_timeout(5000)
    out["in_office"] = pg.evaluate("document.body.className"); shot("office")

if __name__ == "__main__" and len(sys.argv) > 3 and sys.argv[3] == "rooms":
    run("test-rooms", 1280, 800, "dark", rooms)
