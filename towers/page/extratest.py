#!/usr/bin/env python3
"""Look at Evan's additions in a headless browser: one picture of each, before and after a tap."""
import http.server, socketserver, sys, threading, functools, json, math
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
TAU=math.pi*2
spot=lambda f,r:(math.cos(f*TAU)*r, math.sin(f*TAU)*r)
VIEWS={"stadium":(spot(0.87,330),60,70,8), "duel":(spot(0.215,215),46,66,50), "pool":(spot(0.345,210),40,44,1), "hall":(spot(0.085,215),62,40,18),
       "memorial":(spot(0.15,172),52,48,2), "tribute":(spot(0.50,300),150,60,60)}
errs=[]; out={}
with sync_playwright() as p:
    b=p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    pg=b.new_context(viewport={"width":W,"height":H},device_scale_factor=1).new_page()
    pg.on("pageerror",lambda e:errs.append("pageerror: "+str(e)[:300]))
    pg.on("console",lambda m:errs.append("console: "+m.text[:300]) if m.type=="error" and "net::" not in m.text and "ERR_FAILED" not in m.text else None)
    pg.route("**/*",route)
    pg.goto(f"http://127.0.0.1:{port}/{page_file.name}",wait_until="domcontentloaded")
    pg.wait_for_function("window.__cityUp===true",timeout=180000); pg.wait_for_timeout(2500)
    pg.screenshot(path=str(shots/"x-city.png"))
    for tag,(f,r,up) in {"wide-a":(0.72,330,150),"wide-b":(0.95,300,120)}.items():      # the whole city from two sides, as someone orbiting would see it
        cx,cz=spot(f,r)
        pg.evaluate("([cx,cy,cz])=>{const T=window.__T; T.camera.position.set(cx,cy,cz); T.controls.target.set(0,30,0); T.camera.lookAt(0,30,0); T.controls.update&&T.controls.update();}",[cx,up,cz])
        pg.wait_for_timeout(900); pg.screenshot(path=str(shots/f"x-{tag}.png"))
    out["eggs"]=pg.evaluate("[...new Set(window.__T.CITY.eggs.map(e=>{let k;e.traverse(o=>{k=o.userData.egg});return k}))]")
    for name,((x,z),back,up,ty) in VIEWS.items():
        r=math.hypot(x,z); k=(r-back)/r                       # camera on the hub side of the find, looking out at it
        pg.evaluate("([cx,cy,cz,tx,ty,tz])=>{const T=window.__T; T.controls.enabled=false; T.camera.position.set(cx,cy,cz); T.controls.target.set(tx,ty,tz); T.camera.lookAt(tx,ty,tz); T.controls.update&&T.controls.update();}",[x*k,up,z*k,x,ty,z])
        pg.wait_for_timeout(1200); pg.screenshot(path=str(shots/f"x-{name}.png"))
        pg.evaluate("k=>window.__T.CITY.poke(k)",name); pg.wait_for_timeout(2600); pg.screenshot(path=str(shots/f"x-{name}-tapped.png"))
        # a real tap in the middle of the picture must reach the find
        out[name+"_hit"]=pg.evaluate("""([tx,ty,tz])=>{const T=window.__T, ray=new T.THREE.Raycaster(); ray.setFromCamera(new T.THREE.Vector2(0,0),T.camera);
            const h=ray.intersectObjects(T.CITY.eggs,true)[0]; return h?h.object.userData.egg:null}""",[x,ty,z])
        pg.wait_for_timeout(5500)
    body=pg.evaluate("document.body.innerText"); out["bad_text"]=[w for w in ("undefined","NaN","[object Object]") if w in body]
    out["errors"]=errs; out["overflow_x"]=pg.evaluate("document.documentElement.scrollWidth > innerWidth")
    b.close()
print(json.dumps(out,indent=1))
