  // ---------- Evan's additions (December 2026) ----------
  // Four more things to find. Built like the finds above: small, dim, and they
  // each do something when tapped.

  // a roof with a ridge, square to the walls it sits on: w by d at the eaves, h high.
  // (The first roofs were four-sided cones turned 45 degrees and then stretched, which
  // sheared them into a diamond that sat crooked on the building.)
  const hipRoof=(w,d,h)=>{ const r=Math.max(0,(w-d)/2), x=w/2, z=d/2;
    const A=[-x,0,-z], B=[x,0,-z], C=[x,0,z], D=[-x,0,z], E=[-r,h,0], F=[r,h,0];
    const g=new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([D,C,F, D,F,E, B,A,E, B,E,F, A,D,E, C,B,F].flat(2), 3));
    g.computeVertexNormals(); return g; };

  // 14. the stadium becomes a football ground in Buffalo's colours: a canopy over
  // the stands, an outer wall, goalposts, and a sign that faces the towers
  const stadSilver=stdM(0xc9d3e6,{emissive:0x4a5674,emissiveIntensity:0.55, side:THREE.DoubleSide, metalness:0.6, roughness:0.4});
  const canopy=new THREE.Mesh(new THREE.RingGeometry(21.6,29.2,64,1), stadSilver);
  canopy.rotation.x=-Math.PI/2; canopy.position.y=11.4; canopy.scale.set(1,1.28,1); stG.add(canopy);
  const canopyEdge=new THREE.Mesh(new THREE.TorusGeometry(29.2,0.28,6,64), litM(0xb01c2e));
  canopyEdge.rotation.x=Math.PI/2; canopyEdge.position.y=11.4; canopyEdge.scale.set(1,1.28,1); stG.add(canopyEdge);
  const stWall=new THREE.Mesh(new THREE.CylinderGeometry(28.3,28.3,10.6,56,1,true),
    stdM(0x18245a,{emissive:0x17307a,emissiveIntensity:0.5, side:THREE.DoubleSide, flatShading:true}));
  stWall.position.y=5.5; stWall.scale.set(1,1,1.28); stG.add(stWall);
  for(const y of [3.2,6.4]){ const band=new THREE.Mesh(new THREE.TorusGeometry(28.4,0.12,4,64), litM(0x8fa2d8));
    band.rotation.x=Math.PI/2; band.position.y=y; band.scale.set(1,1.28,1); stG.add(band); }
  const postM=lit(0xf2c230);
  for(const s of [-1,1]){ const z=s*14.9;
    prim(stG, CY(0.09,0.09,1.7,6), postM, 0,1.1,z); part(stG, postM, 3.1,0.12,0.12, 0,1.95,z);
    for(const x of [-1.5,1.5]) part(stG, postM, 0.12,2.6,0.12, x,3.2,z); }
  const stadSign=textPanel('BUFFALO', 17, 3.2, '#ffffff', '#c8102e');
  stadSign.position.set(-28.8,6.4,0); stadSign.rotation.y=-Math.PI/2; stG.add(stadSign);   // on the outer wall, towards the towers
  egg(stG,'stadium');
  let stadT=0;

  // 15. a duel on a rooftop: the bull and the bear settle it with candlesticks,
  // a green candle against a red one
  const duelLot=face(new THREE.Group(), Q.duel);
  duelLot.add(block(20,46,20));
  part(duelLot, em(0x10173f), 20.8,0.5,20.8, 0,46.25,0);
  const duelGlow=new THREE.Mesh(new THREE.TorusGeometry(8.6,0.16,5,48), lit(0xcfd6ee)); duelGlow.rotation.x=Math.PI/2; duelGlow.position.y=46.6; duelLot.add(duelGlow);
  const duelSign=textPanel('BULL v BEAR', 17, 3.4, '#f4f6ff', '#3df0ad'); duelSign.position.set(0,37,10.1); duelLot.add(duelSign);
  const duelRing=new THREE.Group(); duelRing.position.y=46.5; duelRing.scale.setScalar(2.4); duelLot.add(duelRing);
  const mkFighter=(body, glow, horns)=>{ const f=new THREE.Group();
    part(f, body, 1.5,2.1,1.0, 0,2.55,0);                                          // chest
    for(const x of [-0.42,0.42]) part(f, body, 0.5,1.5,0.6, x,0.75,0);             // legs
    part(f, body, 1.1,0.95,1.0, 0,4.15,0.1); part(f, body, 0.6,0.45,0.5, 0,3.95,0.75);   // head, muzzle
    if(horns){ for(const x of [-0.7,0.7]){ const h=prim(f, new THREE.ConeGeometry(0.16,0.8,5), em(0xf1ecd8,0xb8b08a,0.6), x,4.85,0.1); h.rotation.z=-Math.sign(x)*0.5; } }
    else { for(const x of [-0.45,0.45]) prim(f, S8(0.26), body, x,4.78,0.1); }
    part(f, body, 0.4,1.3,0.4, -0.95,2.7,0);                                       // the other arm, at rest
    const arm=new THREE.Group(); arm.position.set(0.95,3.25,0.2); f.add(arm);
    part(arm, body, 0.4,0.4,1.3, 0,0,0.55);
    const blade=new THREE.Group(); blade.position.set(0,0,1.15); arm.add(blade);
    part(blade, lit(glow), 0.07,3.8,0.07, 0,1.7,0);                                // the wick
    part(blade, lit(glow), 0.36,1.8,0.36, 0,1.8,0);                                // the candle
    return {f, arm, blade}; };
  const bullF=mkFighter(em(0xd9a43a,0x8a5a10,0.8), 0x3df0ad, true), bearF=mkFighter(em(0x7a4a2a,0x3a1c0a,0.8), 0xff3f5e, false);
  bullF.f.position.set(-2.5,0,0); bullF.f.rotation.y=Math.PI/2;                    // facing each other across the roof
  bearF.f.position.set(2.5,0,0);  bearF.f.rotation.y=-Math.PI/2;
  bullF.arm.rotation.x=0.9; bearF.arm.rotation.x=0.9;
  duelRing.add(bullF.f, bearF.f);
  const duelSpark=prim(duelRing, S8(0.32), lit(0xfff3c4), 0,3.9,0.9); duelSpark.visible=false;
  scene.add(egg(duelLot,'duel'));
  let duelT=0;

  // 16. a quiet back yard somewhere in New Jersey: a pool, the ducks that moved
  // into it, and a pork store next door
  const yard=face(new THREE.Group(), Q.pool);
  part(yard, em(0x14301f,0x0a2014,0.5), 34,0.3,27, 0,0.15,0);                       // the lawn
  part(yard, em(0x8a7a66,0x3a3026,0.5), 14,6,8, -7,3.3,-8);                         // the house
  prim(yard, hipRoof(14.8,8.8,3.2), em(0x3a2a2a,0x1a1010,0.5), -7,6.3,-8);
  for(const x of [-11,-7,-3]) part(yard, lit(0xd9b77a), 1.4,1.4,0.1, x,3.6,-3.95);
  part(yard, em(0xcfd6ee,0x5a6288,0.5), 14.4,0.5,9.4, 6,0.35,4);                    // the pool's edge
  part(yard, lit(0x12637c), 12.8,0.2,7.8, 6,0.56,4);                                // the water
  part(yard, em(0x5a4034,0x2a1c14,0.5), 10,5,7, 11,2.8,-8.5);                       // the shop
  const porkName=textPanel("SATRIALE'S", 9.6, 2.0, '#ffe9d6', '#ff5a4a'); porkName.position.set(11,6.5,-4.95); yard.add(porkName);
  const porkSign=textPanel('PORK STORE', 7, 1.1, '#fff1c9', '#e0aa3c'); porkSign.position.set(11,4.7,-4.95); yard.add(porkSign);
  for(const [x,z] of [[-16,12],[16,12],[-16,-12],[0,12.6]]){ part(yard, em(0x10173f), 0.12,2.6,0.12, x,1.4,z); prim(yard, S8(0.3), lit(0xffe2a6), x,2.8,z); }   // garden lamps
  const poolDucks=[];
  for(let i=0;i<5;i++){ const d=new THREE.Group(), big=i===0, s=big?1.35:0.8;
    const bodyM=big?lit(0xb08a58):lit(0xf2d24a);
    const b=prim(d, S8(0.6*s), bodyM, 0,0.3*s,0); b.scale.set(1,0.75,1.4);
    prim(d, S8(0.34*s), big?lit(0x2f9a66):bodyM, 0,0.85*s,0.6*s);
    const bk=prim(d, new THREE.ConeGeometry(0.13*s,0.4*s,5), lit(0xe8842a), 0,0.8*s,1.0*s); bk.rotation.x=Math.PI/2;
    yard.add(d); poolDucks.push({d, a:i*1.26, r:0.55+(i%3)*0.22}); }
  yard.scale.setScalar(1.5);
  scene.add(egg(yard,'pool'));
  let poolT=0;

  // 17. Seton Hall: a stone hall with a tower in South Orange blue, and the motto
  const hallLot=face(new THREE.Group(), Q.hall);
  const hallStone=em(0x8f8a7c,0x3a3830,0.5), hallSlate=em(0x3b4252,0x1a1e2a,0.5), hallWin=lit(0xd9c48a);
  part(hallLot, em(0x122a1c,0x08180f,0.5), 32,0.3,24, 0,0.15,0);                    // the green
  part(hallLot, hallStone, 22,10,10, 0,5.2,-3);                                     // the hall
  prim(hallLot, hipRoof(22.8,10.8,4.2), hallSlate, 0,10.2,-3);
  part(hallLot, hallStone, 5,19,5, 0,9.7,0.4);                                      // the tower, with an open belfry
  for(const [x,z] of [[-2.2,-1.8],[2.2,-1.8],[-2.2,2.6],[2.2,2.6]]) part(hallLot, hallStone, 0.6,3.2,0.6, x,20.8,z);
  part(hallLot, hallStone, 5.4,0.5,5.4, 0,22.6,0.4);
  const hallSpire=prim(hallLot, new THREE.ConeGeometry(3.6,7,4), hallSlate, 0,26.3,0.4); hallSpire.rotation.y=Math.PI/4;
  for(const x of [-8.6,-5.6,5.6,8.6]) for(const y of [3.4,7.2]) part(hallLot, hallWin, 1.3,2.0,0.1, x,y,2.06);
  part(hallLot, hallWin, 1.4,3.0,0.1, 0,8,2.96); part(hallLot, em(0x2a1c10), 2.2,3.4,0.1, 0,1.9,2.96);   // tower window, the door
  const hallBell=new THREE.Group(); hallBell.position.set(0,22.2,0.4); hallLot.add(hallBell);       // hangs from the belfry roof
  prim(hallBell, CY(0.5,1.0,1.4,10), em(0xe0aa3c,0x8a5a10,0.9), 0,-1.1,0);
  part(hallLot, em(0x10173f), 0.12,7,0.12, 0,33.2,0.4);                             // the flagpole
  const hallFlag=part(hallLot, lit(0x0a4da2), 3.4,2.0,0.06, 1.75,35.2,0.4);
  const hallSign=textPanel('SETON HALL', 13, 2.5, '#ffffff', '#2a6fd6'); hallSign.position.set(0,3.6,8.6); hallLot.add(hallSign);
  const hallMotto=textPanel('HAZARD ZET FORWARD', 13, 1.5, '#cfe0ff', '#2a6fd6'); hallMotto.position.set(0,1.45,8.6); hallLot.add(hallMotto);
  for(const x of [-6.2,6.2]) part(hallLot, em(0x10173f), 0.3,4.6,0.3, x,2.3,8.5);
  for(const [x,z] of [[-14,10.5],[14,10.5],[-9,10.5],[9,10.5]]){ part(hallLot, em(0x10173f), 0.12,2.6,0.12, x,1.4,z); prim(hallLot, S8(0.3), lit(0xffe2a6), x,2.8,z); }
  hallLot.scale.setScalar(1.6);
  scene.add(egg(hallLot,'hall'));
  let hallT=0;

  // 18. two beams of light across the river, for September 11. Nothing happens
  // when it is tapped; it is just there.
  const tribLot=face(new THREE.Group(), Q.tribute);
  part(tribLot, em(0x0e1330,0x070a1e,0.4), 46,0.3,26, 0,0.15,0);
  const beamM=o=>new THREE.MeshBasicMaterial({color:0xbcd6ff, transparent:true, opacity:o, blending:THREE.AdditiveBlending, depthWrite:false, fog:false, side:THREE.DoubleSide});
  const beamOut=beamM(0.09), beamIn=beamM(0.26);
  for(const x of [-10,10]){
    part(tribLot, em(0x04060e,0,0), 13,0.1,13, x,0.36,0);                           // the footprint
    const edge=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(13.4,0.5,13.4)), new THREE.LineBasicMaterial({color:0x9fb8e8})); edge.position.set(x,0.55,0); tribLot.add(edge);
    prim(tribLot, new THREE.CylinderGeometry(3.3,3.3,900,18,1,true), beamOut, x,450,0);
    prim(tribLot, new THREE.CylinderGeometry(1.4,1.4,900,12,1,true), beamIn, x,450,0);
    prim(tribLot, CY(3.3,3.3,0.2,18), lit(0xdfe9ff), x,0.5,0); }
  scene.add(tribLot);

  // 19. where the park was: a memorial to the Second World War. An oval pool with
  // fountains, an arch at each end, pillars with wreaths in two arcs, and a wall of gold stars
  for(const c of parkG.children.slice()) if(c!==jet) parkG.remove(c);
  const mem=new THREE.Group(); mem.rotation.y=-PARK.a-Math.PI/2; parkG.add(mem);   // local +z looks at the hub
  const memStone=em(0xb9bbc2,0x6a6c76,0.42), memStoneD=em(0x7c7e88,0x34363e,0.5), memBronze=lit(0xc9a24a);
  prim(mem, CY(33,33,0.3,48), stdM(0x1f7a4a,{emissive:0x0c3a22,emissiveIntensity:0.75}), 0,0.15,0);
  const memPlaza=prim(mem, CY(30,30,0.5,56), memStoneD, 0,0.3,0); memPlaza.scale.set(1,1,0.78);
  const memPool=prim(mem, new THREE.CircleGeometry(15,48), lit(0x1d4aa8), 0,0.58,0); memPool.rotation.x=-Math.PI/2; memPool.scale.set(1,0.6,1);
  const memRim=prim(mem, new THREE.TorusGeometry(15,0.3,5,64), memStone, 0,0.62,0); memRim.rotation.x=Math.PI/2; memRim.scale.set(1,0.6,1);
  mem.add(jet); jet.position.set(-8,2.8,0);
  const jet2=jet.clone(); jet2.position.set(8,2.8,0); mem.add(jet2);
  const memJets=[]; for(let i=0;i<22;i++){ const a=i/22*TAU; const j=prim(mem, new THREE.ConeGeometry(0.2,1.7,5), jet.material, Math.cos(a)*13.4,1.4,Math.sin(a)*13.4*0.6); memJets.push(j); }
  for(const s of [-1,1]){
    // the arch at this end
    const ax=s*27.4; for(const [x,z] of [[-2.2,-2.2],[2.2,-2.2],[-2.2,2.2],[2.2,2.2]]) part(mem, memStone, 1.15,8.4,1.15, ax+x,4.7,z);
    part(mem, memStone, 6.6,1.7,6.6, ax,9.7,0); part(mem, memStone, 4.2,0.7,4.2, ax,10.9,0);
    const aw=prim(mem, new THREE.TorusGeometry(0.95,0.17,6,20), memBronze, ax,6.6,0); aw.rotation.y=Math.PI/2;
    // fourteen pillars either side of it, each with its wreath
    for(const side of [-1,1]) for(let i=0;i<14;i++){ const a=side*(0.2+i*0.078), x=s*(9.5+18.4*Math.cos(a)), z=20.6*Math.sin(a), rot=Math.atan2(x,z);
      const pil=part(mem, memStone, 0.95,4.8,0.75, x,2.9,z); pil.rotation.y=rot;
      const w=prim(mem, new THREE.TorusGeometry(0.3,0.08,5,14), memBronze, x-Math.sin(rot)*0.42,3.7,z-Math.cos(rot)*0.42); w.rotation.y=rot; } }
  const starTex=canvasTex(512,80,(g,w,h)=>{ g.fillStyle='#0e1a4a'; g.fillRect(0,0,w,h); g.fillStyle='#e8c458';
    for(let r=0;r<5;r++) for(let c=0;c<40;c++){ g.beginPath(); g.arc(10+c*12.6+(r%2)*6, 10+r*15, 2.6, 0, 7); g.fill(); } });
  const starWall=prim(mem, new THREE.PlaneGeometry(19,3), new THREE.MeshBasicMaterial({map:starTex.t}), 0,2.3,-21.2);
  part(mem, memStone, 20,3.6,0.6, 0,2.1,-21.6);
  const flagTex=canvasTex(96,56,(g,w,h)=>{ for(let i=0;i<7;i++){ g.fillStyle=i%2?'#f4f4f4':'#b22234'; g.fillRect(0,i*h/7,w,h/7+1); } g.fillStyle='#3c3b6e'; g.fillRect(0,0,w*0.42,h*4/7); });
  const memFlags=[]; for(const x of [-7,7]){ prim(mem, CY(0.1,0.1,11,6), em(0xcfd6ee), x,5.8,21.5);
    const f=prim(mem, new THREE.PlaneGeometry(2.8,1.6), new THREE.MeshBasicMaterial({map:flagTex.t, side:THREE.DoubleSide}), x+1.5,10.4,21.5); memFlags.push(f); }
  for(let i=0;i<14;i++){ const a=i/14*TAU; prim(mem, S8(0.3), lit(0xffe2a6), Math.cos(a)*31.4,1.4,Math.sin(a)*31.4*0.8); }
  egg(parkG,'memorial');
  let memT=0;

  function extrasUpdate(dt, tsec){
    // the memorial: the second fountain keeps time with the first; when prodded they all rise
    memT=Math.max(0,memT-dt);
    { const lift=1+Math.sin(Math.min(1,memT/1.2)*Math.PI/2)*1.4;
      if(!REDUCED || memT>0){ jet.scale.y=(0.8+0.25*Math.sin(tsec*3))*lift; jet.position.y=0.4+2.5*jet.scale.y;
        jet2.scale.y=(0.8+0.25*Math.sin(tsec*3+1.6))*lift; jet2.position.y=0.4+2.5*jet2.scale.y;
        for(let i=0;i<memJets.length;i++){ const s=(0.85+0.2*Math.sin(tsec*4+i))*lift; memJets[i].scale.y=s; memJets[i].position.y=0.6+0.85*s; } }
      if(!REDUCED) for(const f of memFlags) f.rotation.y=Math.sin(tsec*1.9)*0.25; }
    // the stadium: for a few seconds the big screen has something else to say
    if(stadT>0){ stadT-=dt; stadL.intensity=420*(1+0.5*Math.sin(tsec*14));
      if(stadT<=0){ stadL.intensity=420; jumboLast=''; paintJumbo(); } }
    // the duel: one presses, the other gives ground; faster when prodded
    duelT=Math.max(0,duelT-dt);
    if(!REDUCED){ const ph=tsec*(duelT>0?7.5:2.4), clash=Math.sin(ph*2.1);
      bullF.f.position.x=-2.5+Math.sin(ph)*0.7; bearF.f.position.x=2.5+Math.sin(ph)*0.7;
      bullF.arm.rotation.x=0.9+clash*0.5; bearF.arm.rotation.x=0.9+Math.sin(ph*2.1+2.2)*0.5;
      bullF.blade.rotation.z=Math.sin(ph*1.3)*0.45; bearF.blade.rotation.z=-Math.sin(ph*1.3+1)*0.45;
      bullF.f.position.y=bearF.f.position.y=Math.abs(Math.sin(ph*2))*0.18;
      duelSpark.visible=clash>0.86; duelSpark.position.x=Math.sin(ph)*0.7; if(duelSpark.visible) duelSpark.scale.setScalar(0.6+rnd()*0.9); }
    // the ducks: round the pool; when prodded they take off, circle, and come back
    poolT=Math.max(0,poolT-dt);
    const up=poolT>0?Math.sin((1-poolT/7)*Math.PI):0;
    for(const k of poolDucks){ if(!REDUCED) k.a+=dt*(0.35+up*1.6);
      const R=k.r*(1+up*5.5), x=6+Math.cos(k.a)*R*5.2, z=4+Math.sin(k.a)*R*3;
      k.d.position.set(x, 0.66+up*15+(REDUCED?0:Math.sin(tsec*2+k.a)*0.04), z);
      k.d.rotation.y=Math.atan2(-Math.sin(k.a)*5.2, Math.cos(k.a)*3); k.d.rotation.z=up*0.25; }
    // the hall: the flag moves in the wind; when prodded the bell rings and the windows turn blue
    if(!REDUCED) hallFlag.rotation.y=Math.sin(tsec*1.7)*0.22;
    if(hallT>0){ hallT=Math.max(0,hallT-dt); hallBell.rotation.z=Math.sin(tsec*9)*0.55*Math.min(1,hallT/2);
      hallWin.color.setHex(hallT>0 && Math.sin(tsec*6)>0 ? 0x8fbcff : 0xd9c48a);
      if(hallT<=0){ hallBell.rotation.z=0; hallWin.color.setHex(0xd9c48a); } }
  }
  function extrasPoke(kind){
    if(kind==='stadium'){ stadT=5; jumboLast=FMT.signed(units.reduce((s,b)=>s+b.value,0));   // so the usual repaint waits
      const g=jumbo.g; g.fillStyle='#050819'; g.fillRect(0,0,512,192);
      g.strokeStyle='rgba(200,16,46,.85)'; g.lineWidth=6; g.strokeRect(6,6,500,180);
      g.textAlign='center'; g.fillStyle='#ffffff'; g.font='700 78px "Chakra Petch",system-ui,sans-serif';
      g.fillText("LET'S GO", 256, 84, 470); g.fillStyle='#6fa8ff'; g.fillText('BUFFALO', 256, 164, 470);
      jumbo.t.needsUpdate=true; }
    if(kind==='duel') duelT=5;
    if(kind==='pool' && poolT<=0) poolT=7;
    if(kind==='hall') hallT=5;
    if(kind==='memorial') memT=6;
  }

