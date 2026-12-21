#!/usr/bin/env python3
"""Go inside the SPY and IWM towers and take a picture of each room (and after a tap, if asked)."""
import http.server, socketserver, sys, threading, functools, json
from pathlib import Path
from playwright.sync_api import sync_playwright
page_file=Path(sys.argv[1]).resolve(); shots=Path(sys.argv[2]); shots.mkdir(exist_ok=True)
W,H=(int(sys.argv[3]),int(sys.argv[4])) if len(sys.argv)>4 else (1280,800)
VENDOR=Path(__file__).resolve().parent/"vendor"/"node_modules"/"three"
handler=functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(page_file.parent)); handler.log_message=lambda *a,**k:None
srv=socketserver.TCPServer(("127.0.0.1",0),handler); port=srv.server_address[1]
threading.Thread(target=srv.serve_forever,daemon=True).start()
def route(r):
    u=r.request.url
    if "cdn.jsdelivr.net/npm/three@0.160.0/" in u:
        f=VENDOR/u.split("three@0.160.0/")[1].split("?")[0]
        return r.fulfill(status=200,content_type="text/javascript",body=f.read_bytes()) if f.exists() else r.fulfill(status=404,body="")
    return r.continue_() if "127.0.0.1" in u else r.abort()
errs=[]; out={}
with sync_playwright() as p:
    b=p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    for n,name in ((1,"qqq"),(2,"spy"),(3,"iwm")):
        pg=b.new_context(viewport={"width":W,"height":H},device_scale_factor=1).new_page()
        pg.on("pageerror",lambda e:errs.append("pageerror: "+str(e)[:300]))
        pg.on("console",lambda m:errs.append("console: "+m.text[:300]) if m.type=="error" and "net::" not in m.text and "ERR_FAILED" not in m.text else None)
        pg.route("**/*",route)
        pg.goto(f"http://127.0.0.1:{port}/{page_file.name}",wait_until="domcontentloaded")
        pg.wait_for_function("window.__cityUp===true",timeout=180000); pg.wait_for_timeout(2000)
        if n==3: pg.screenshot(path=str(shots/"r-city.png"))
        pg.click(f"#heat .tile:nth-child({n})"); pg.wait_for_timeout(900)
        out[name+"_card"]=pg.evaluate("(document.querySelector('#detail')||document.body).innerText.slice(0,160)")
        pg.click("#d-visit"); pg.wait_for_timeout(5500)
        out[name+"_mode"]=pg.evaluate("document.body.className")
        pg.screenshot(path=str(shots/f"r-{name}.png"))
        if pg.evaluate("!!(window.__T&&window.__T.officeCam)"):          # the test build: turn the camera round the room
            for deg in (90,180,270):
                pg.evaluate("""d=>{const T=window.__T,c=T.officeCam,t=T.officeControls.target,a=d*Math.PI/180;
                    const dx=c.position.x-t.x, dz=c.position.z-t.z, R=Math.hypot(dx,dz), a0=Math.atan2(dx,dz); void R; if(!T.__r){T.__r=[R,a0];} c.position.set(t.x+T.__r[0]*Math.sin(T.__r[1]+a), 5.0, t.z+T.__r[0]*Math.cos(T.__r[1]+a)); T.officeControls.update();}""",deg)
                pg.wait_for_timeout(1200); pg.screenshot(path=str(shots/f"r-{name}-{deg}.png"))
        for i,(x,y) in enumerate(json.loads(sys.argv[5]).get(name,[]) if len(sys.argv)>5 else []):
            pg.mouse.click(x,y); pg.wait_for_timeout(1800); pg.screenshot(path=str(shots/f"r-{name}-tap{i}.png"))
        pg.close()
    b.close()
out["errors"]=errs; print(json.dumps(out,indent=1))
