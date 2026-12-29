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
    s = extras(s)
    s = rooms(s)
    s = look_round(s)
    s = redesign(s)
    s = la_tower(s)
    if data is not None:
        blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        s = swap(s, '<script type="importmap">', "<script>window.__DATA__=" + blob + ";</script>\n\n"
                 '<script type="importmap">')
    return s


def extras(s: str) -> str:
    """Evan's additions to the city (20 and 21 December 2026): the stadium as a
    football ground in Buffalo's colours, a rooftop duel, a New Jersey back yard,
    a Seton Hall building, two beams of light for September 11, and a Second World
    War memorial where the park was. The design file is left as it is; the changes are made here."""
    # room for three more finds among the far blocks
    s = swap(s, "wolf:spot(0.22,450), fine:spot(0.62,320) };",
             "wolf:spot(0.22,450), fine:spot(0.62,320),\n"
             "           duel:spot(0.215,215), pool:spot(0.345,210), hall:spot(0.085,215), tribute:spot(0.50,300) };")   # close in, where the blocks are low
    s = swap(s, "keepOut.push([Q[k].x,Q[k].z,k==='ufo'?24:19]);",
             "keepOut.push([Q[k].x,Q[k].z,k==='ufo'?24:(k==='pool'||k==='hall')?38:k==='tribute'?32:k==='duel'?23:19]);")   # the yard and the hall are wide lots
    # the stadium: royal blue stands, a red rim, and a gridiron in place of the soccer pitch
    s = swap(s, "stdM(0x27306a,{emissive:0x1a2a8a,emissiveIntensity:0.55, side:THREE.DoubleSide, flatShading:true}));\n  bowl.scale.set(1,1,1.28);",
             "stdM(0x1b3a9a,{emissive:0x12308f,emissiveIntensity:0.6, side:THREE.DoubleSide, flatShading:true}));\n  bowl.scale.set(1,1,1.28);")
    s = swap(s, "new THREE.TorusGeometry(25.8,0.3,6,64), litM(0x2f4a8c)); stRim.rotation.x", "new THREE.TorusGeometry(25.8,0.3,6,64), litM(0xb01c2e)); stRim.rotation.x")
    a = s.index("const pitch=canvasTex(256,384,(g,w,h)=>{")
    b = s.index("const field=new THREE.Mesh(new THREE.PlaneGeometry(19,28.5)")
    s = s[:a] + GRIDIRON + s[b:]
    # the new pieces, their animation and what a tap does
    s = swap(s, "  // ---------- per-frame ----------\n  const dummy=new THREE.Object3D();",
             (HERE / "extras.js").read_text() + "  // ---------- per-frame ----------\n  const dummy=new THREE.Object3D();")
    s = swap(s, "jumboT+=dt; if(jumboT>1){ jumboT=0; paintJumbo(); }", "jumboT+=dt; if(jumboT>1){ jumboT=0; paintJumbo(); }\n    extrasUpdate(dt, tsec);")
    s = swap(s, "  CITY.poke=kind=>{\n", "  CITY.poke=kind=>{\n    extrasPoke(kind);\n")
    return s


def rooms(s: str) -> str:
    """Evan, 21 December 2026: the third tower is the Sears Tower (the design calls it
    by its later name), the Empire State room honours the ironworkers who built it,
    and the Sears Tower room has tributes to the Bears and to Al Capone."""
    parts = (HERE / "rooms.js").read_text().split("//@@ ")
    snip = {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1] for p in parts if p.strip()}
    s = swap(s, "'willis':{ name:'Willis Tower'", "'willis':{ name:'Sears Tower'")
    s = swap(s, "    plant(add, 8.0,5.9,1.0, brass);\n    return (dt,T,e)=>{\n      const hot=e>1.5?1.4:1;\n      ball.rotation.y+=dt*0.22;",
             "    plant(add, 8.0,5.9,1.0, brass);\n" + snip["empire-state"] +
             "    return (dt,T,e)=>{\n      const hot=e>1.5?1.4:1;\n      ball.rotation.y+=dt*0.22; ironTick(dt,T);")
    s = swap(s, "    return (dt,T)=>{ spin.rotation.y+=dt*0.3; beamM.opacity=0.2+0.05*Math.sin(T*0.8); };",
             snip["one-wtc"] + "    return (dt,T)=>{ spin.rotation.y+=dt*0.3; beamM.opacity=0.2+0.05*Math.sin(T*0.8); lobbyTick(dt,T); };")
    # every room: the door on the front wall gets a frame, a handle and a light over it
    s = swap(s, "  art.rotation.y=Math.PI/2;\n",
             "  art.rotation.y=Math.PI/2;\n"
             "  mk(bx(3.0,0.2,0.18), metalM, 5.5,5.1,7.5); for(const x of [4.1,6.9]) mk(bx(0.2,5.1,0.18), metalM, x,2.55,7.5);\n"
             "  mk(bx(0.08,0.5,0.1), metalM, 4.6,2.5,7.44); mk(bx(1.3,0.07,0.06), warmM, 5.5,5.42,7.5);\n")
    s = swap(s, "    im.instanceColor.needsUpdate=true; grp.add(im);\n  });\n\n  // ===== Empire State Building",
             "    im.instanceColor.needsUpdate=true; grp.add(im);\n" + snip["willis"] + "  });\n\n  // ===== Empire State Building")
    return s


def look_round(s: str) -> str:
    """Evan, 21 December 2026: the offices can be looked round in a full circle. The
    camera now orbits a point in the front half of the room, on a circle small enough
    to stay inside the walls and in front of the desk, so turning right round shows the
    whole front wall. The opening view is the same as before (same place, same direction).
    The Vault room keeps its own limits."""
    s = swap(s, "officeControls.target.set(0.3, 2.7, -2.6);", "officeControls.target.set(-0.2, 3.95, 2.6);")
    s = swap(s, "else { officeCam.position.set(-0.6,5.0,7.0); officeControls.target.set(0.3,2.7,-2.6); }",
             "else { officeCam.position.set(-0.6,5.0,7.0); officeControls.target.set(-0.2,3.95,2.6); }\n"
             "  { const v=room==='vault';   // a tower's office turns all the way round; the Vault keeps its half circle\n"
             "    officeControls.minDistance=v?4.5:2.6; officeControls.maxDistance=v?10.4:4.6;\n"
             "    officeControls.minAzimuthAngle=v?-1.05:-Infinity; officeControls.maxAzimuthAngle=v?1.05:Infinity; }")
    return s


def redesign(s: str) -> str:
    """Evan, 21 December 2026 (after seeing the page): the pool table moves to the back
    of the room, square to the window, in the clear space between the desk and the
    server racks on the right (first half a step back; later the same day, at his
    request, all the way to the back); and every
    tower has its windows lit, not only a tower that is ahead on the day. A winning day
    is still brighter, and a losing run dims the windows a little instead of putting
    most of them out. The roofs and the furniture are changed in extras.js and rooms.js."""
    s = swap(s, "const pt=new THREE.Group(); pt.position.set(-2.6,0,1.2); pt.rotation.y=0.22;", "const pt=new THREE.Group(); pt.position.set(5.7,0,-5.7); pt.rotation.y=0;")
    s = swap(s, "const want = 0.6 + clamp(b.value/1600, -0.35, 1.5);", "const want = 0.85 + clamp(b.value/1600, 0, 1.25);")
    s = swap(s, "const cold = t.streak<=-2 ? Math.max(0.35, 1+0.2*(t.streak+1)) : 1;", "const cold = t.streak<=-2 ? 0.85 : 1;")
    return s


def la_tower(s: str) -> str:
    """Evan, 28 December 2026: "I want four towers, one for each strategy (SPY, QQQ low,
    QQQ med, QQQ high)", "I still want the sears tower there", and the new tower is "that
    tall building in LA" (the U.S. Bank Tower). So each bot has a tower of its own:
    QQQ Low in One World Trade Center, QQQ Mod in the Sears Tower, QQQ High in the new
    U.S. Bank Tower, SPY in the Empire State Building. Every building he already had
    keeps its room and stays on its side of the Vault; the new tower stands in the gap
    between the Empire State Building and the Sears Tower and uses the West Coast room
    the design already had (the greenhouse), which no tower was using."""
    # two round parts for the building kit: a windowed drum and a thin lit ring
    s = swap(s, """      m.rotation.x=Math.PI/2; m.rotation.z=Math.PI/8; m.position.y=y+0.05; g.add(m); return m;
    },
  };
  return kit;""", """      m.rotation.x=Math.PI/2; m.rotation.z=Math.PI/8; m.position.y=y+0.05; g.add(m); return m;
    },
    // a round, windowed mass
    drum(r,h,y,x=0,z=0){
      const m=new THREE.Mesh(new THREE.CylinderGeometry(r,r,h,32,1), [wallMat(r*Math.PI*2, h), roofMat, roofMat]);
      m.position.set(x, y+h/2, z); return add(m);
    },
    // a thin round lit ring in the state colour
    ring(r,y){
      const m=new THREE.Mesh(new THREE.TorusGeometry(r,0.085,6,48), trimMat);
      m.rotation.x=Math.PI/2; m.position.y=y+0.05; g.add(m); return m;
    },
  };
  return kit;""")
    s = swap(s, "  'empire-state':{ name:'Empire State Building', build(k){", """  'us-bank':{ name:'U.S. Bank Tower', build(k){
    // Los Angeles: a round shaft laid over a square one, stepping in four times
    // to a ringed glass crown with a flat deck on top
    const offY=10, y1=offY+OFF_H;
    k.box(12.4,offY,12.4,0); k.trim(12.4,12.4,offY);           // the podium
    k.box(9.0,12,9.0,y1);    k.trim(9.0,9.0,y1+12);            // the square's corners stand proud of the circle
    k.box(7.4,7,7.4,y1+12);  k.trim(7.4,7.4,y1+19);
    let y=y1;
    for(const [r,h] of [[5.6,12],[4.9,7],[4.2,5],[3.5,3.5]]){ k.drum(r,h,y); y+=h; k.ring(r+0.05,y); }
    k.drum(3.0,2.2,y);                                         // the crown, lit at night
    k.ring(3.06,y+0.7); k.ring(3.06,y+1.4); k.ring(3.06,y+2.15);
    const top=y+2.2;
    k.mast(2.3,2.3,0.22,top);                                  // the deck
    return {offY, topY:top};
  }},
  'empire-state':{ name:'Empire State Building', build(k){""")
    s = swap(s, "  // outlines of the five buildings, as half-profiles mirrored about the centre line\n  const SIL={",
             "  THEMES['us-bank']=THEMES['transamerica'];   // the U.S. Bank Tower uses the West Coast room no tower was using\n\n"
             "  // outlines of the buildings, as half-profiles mirrored about the centre line\n  const SIL={\n"
             "    'us-bank':{half:[[-.13,0],[-.13,.3],[-.115,.3],[-.115,.48],[-.1,.48],[-.1,.66],[-.086,.66],[-.086,.79],[-.072,.79],[-.072,.88],[-.062,.88],[-.062,.94],[0,.94]],"
             " lines:[[[-.062,.9],[.062,.9]],[[-.062,.92],[.062,.92]],[[-.092,0],[-.092,.3]],[[.092,0],[.092,.3]]]},")
    s = swap(s, "three towers for QQQ, SPY and IWM around a central Vault", "four towers, three for QQQ and one for SPY, around a central Vault")
    s = swap(s, "Three towers, five bots: QQQ (QQQ low, QQQ OG moderate, QQQ Trend high),\n   SPY and IWM.",
             "Four towers, one bot in each: QQQ Low, QQQ Mod, QQQ High and SPY.")
    # a tower may say where it stands in the ring, so the lists can run Low, Mod, High, SPY
    # while each building stays on the side of the Vault it has always been on
    s = swap(s, "  id:t.id.toLowerCase(), name:t.name, landmark:t.landmark,\n", "  id:t.id.toLowerCase(), name:t.name, landmark:t.landmark, spot:t.spot,\n")
    s = swap(s, "  const a=(i/units.length)*Math.PI*2 - Math.PI/2;", "  const a=((bot.spot==null?i:bot.spot)/units.length)*Math.PI*2 - Math.PI/2;")
    s = swap(s, "cap.textContent='Solid: QQQ (low). Dashed: QQQ OG (moderate). Dotted: QQQ Trend (high). As filled on paper.';",
             "cap.textContent='Solid: QQQ Low. Dashed: QQQ Mod. Dotted: QQQ High. As filled on paper.';")
    return s


GRIDIRON = """const pitch=canvasTex(256,384,(g,w,h)=>{ const ez=h/12, yd=(h-2*ez)/20;
    for(let i=0;i<20;i++){ g.fillStyle=i%2?'#1f8a4a':'#27a05a'; g.fillRect(0,ez+i*yd,w,yd+1); }
    g.fillStyle='#0c3c9c'; g.fillRect(0,0,w,ez); g.fillRect(0,h-ez,w,ez);
    g.strokeStyle='rgba(255,255,255,.85)'; g.lineWidth=3; g.strokeRect(8,4,w-16,h-8);
    g.lineWidth=2; for(let i=0;i<=20;i++){ g.beginPath(); g.moveTo(8,ez+i*yd); g.lineTo(w-8,ez+i*yd); g.stroke(); }
    g.lineWidth=4; g.beginPath(); g.moveTo(8,h/2); g.lineTo(w-8,h/2); g.stroke();
    g.fillStyle='#ffffff'; g.textAlign='center'; g.textBaseline='middle'; g.font='700 22px "Chakra Petch",system-ui,sans-serif';
    g.fillText('BUFFALO', w/2, ez/2+1, w-30);
    g.save(); g.translate(w/2,h-ez/2-1); g.rotate(Math.PI); g.fillText('BUFFALO', 0, 0, w-30); g.restore(); });
  """


if __name__ == "__main__":
    design, out = Path(sys.argv[1]), Path(sys.argv[2])
    data = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(design.read_text(), data))
    print(f"{out}: {out.stat().st_size:,} bytes" + (" (data inside)" if data is not None else " (loads data.json)"))
