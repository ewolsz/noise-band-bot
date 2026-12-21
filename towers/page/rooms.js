//@@ empire-state
    // For the ironworkers who raised the building in 1930 and 1931: a riveting gang
    // on a hung beam. The heater tosses a hot rivet; the catcher takes it in his can.
    const iron=new THREE.Group(); iron.position.set(-2.0,5.25,-3.4); grp.add(iron);
    const oxide=std(0x9a4228,{roughness:0.7, metalness:0.4, emissive:0x4a1a0a, emissiveIntensity:0.9});
    add(bx(4.8,0.09,0.5), oxide, 0,0.21,0, iron); add(bx(4.8,0.09,0.5), oxide, 0,-0.21,0, iron); add(bx(4.8,0.36,0.08), oxide, 0,0,0, iron);
    const rivetM=std(0x5a2416,{metalness:0.6, emissive:0x2a0e06, emissiveIntensity:0.8});
    for(let x=-2.25;x<=2.25;x+=0.5) for(const y of [-0.21,0.21]) add(sph(0.035,6,4), rivetM, x,y,0.26, iron);
    for(const x of [-2.25,2.25]) add(cyl(0.015,0.015,1.5,4), blackM, x,1.0,0, iron);              // cables up to the ceiling
    const overall=std(0x4a5c86,{roughness:0.9, emissive:0x1c2640, emissiveIntensity:0.9}), skinM=std(0xd9b08a,{emissive:0x5a4030, emissiveIntensity:0.7}), capM=std(0x3a3a44,{emissive:0x14141a, emissiveIntensity:0.8});
    const ironMan=(x,face)=>{ const m=new THREE.Group(); m.position.set(x,0.255,0); m.rotation.y=face; iron.add(m);
      for(const s of [-0.09,0.09]) add(bx(0.12,0.42,0.14), overall, s,0.21,0, m);
      add(bx(0.34,0.42,0.2), overall, 0,0.63,0, m); add(sph(0.11,10,8), skinM, 0,0.96,0, m);
      add(cyl(0.13,0.13,0.05,12), capM, 0,1.06,0, m); add(bx(0.12,0.03,0.1), capM, 0,1.045,0.14, m);    // a flat cap
      const arm=new THREE.Group(); arm.position.set(0.21,0.8,0); m.add(arm); add(bx(0.09,0.36,0.09), overall, 0,-0.16,0, arm);
      add(bx(0.09,0.36,0.09), overall, -0.21,0.63,0, m);
      return {m, arm}; };
    const heater=ironMan(-1.6, Math.PI/2), catcher=ironMan(1.85, -Math.PI/2);
    add(bx(0.32,0.3,0.32), std(0x1a1a20,{roughness:0.8}), -2.1,0.4,0, iron);                     // the forge
    const coals=add(bx(0.24,0.04,0.24), glow(0xff7a1e), -2.1,0.57,0, iron);
    add(cyl(0.085,0.07,0.17,10), std(0x6a6e7a,{metalness:0.8, roughness:0.4, emissive:0x1a1c22, emissiveIntensity:0.8}), 0,-0.36,0.06, catcher.arm);   // the catching can
    catcher.arm.rotation.x=-1.9;
    const hotRivet=add(sph(0.05,8,6), glow(0xffb24a), 0,0,0, iron);
    // ----- the other half of the study: a sideboard with a radio, three framed
    // drawings of the steel frame going up, a game table, and a coat stand by the door
    const walnut=std(0x5a3518,{roughness:0.7, emissive:0x1c0f06, emissiveIntensity:0.6});
    add(bx(5.4,1.0,0.62), walnut, -3.6,0.5,7.25); add(bx(5.5,0.05,0.68), brass, -3.6,1.02,7.25);
    for(const x of [-5.4,-4.2,-3.0,-1.8]) add(sph(0.045,8,6), brass, x,0.55,6.93);
    add(bx(0.8,0.55,0.42), walnut, -5.3,1.32,7.25);                                              // a cathedral radio
    const rtop=add(new THREE.CylinderGeometry(0.4,0.4,0.42,20,1,false,Math.PI/2,Math.PI), walnut, -5.3,1.6,7.25); rtop.rotation.x=Math.PI/2;
    const dial=add(cyl(0.12,0.12,0.02,16), glow(0xffc86a), -5.3,1.42,7.03); dial.rotation.x=Math.PI/2;
    add(bx(0.4,0.26,0.02), std(0x2a1a0c), -5.3,1.76,7.03);
    add(bx(0.9,0.03,0.4), chrome, -2.4,1.06,7.2);                                                // decanter and glasses
    add(cyl(0.11,0.14,0.34,10), std(0xb8742a,{transparent:true, opacity:0.85, roughness:0.1, emissive:0x5a3210, emissiveIntensity:0.9}), -2.65,1.25,7.2); add(cyl(0.04,0.04,0.14,8), chrome, -2.65,1.49,7.2);
    for(const x of [-2.35,-2.2,-2.05]) add(cyl(0.05,0.045,0.11,8), std(0xdfe6ff,{transparent:true, opacity:0.55, roughness:0.1, emissive:0x4a5270, emissiveIntensity:0.6}), x,1.13,7.2+(x+2.2)*0.4);
    const framePrint=stage=>tex(256,360,1,1,(g,w,h)=>{ g.fillStyle='#17335c'; g.fillRect(0,0,w,h); g.strokeStyle='rgba(220,232,255,.85)'; g.lineWidth=1.6;
      const base=h-44, floors=[8,16,26][stage], tiers=[[0,86],[5,70],[9,52],[20,34],[24,20]];
      for(let f=0;f<floors;f++){ let half=86; for(const [from,hw] of tiers) if(f>=from) half=hw; const y=base-f*10.5, n=Math.max(2,Math.round(half/14));
        g.beginPath(); g.moveTo(w/2-half,y); g.lineTo(w/2+half,y); g.stroke();
        for(let k=0;k<=n*2;k++){ const x=w/2-half+k*half/n; g.beginPath(); g.moveTo(x,y); g.lineTo(x,y+10.5); g.stroke(); } }
      g.beginPath(); g.moveTo(18,base+10.5); g.lineTo(w-18,base+10.5); g.stroke();
      g.fillStyle='rgba(220,232,255,.9)'; g.font='600 14px "IBM Plex Mono",ui-monospace,monospace'; g.textAlign='center'; g.fillText(['THE FRAME · FIRST TIERS','THE FRAME · HALFWAY','THE FRAME · TOPPED OUT'][stage], w/2, h-12); });
    [-0.9,0.9,2.7].forEach((x,i)=>{ add(bx(1.5,2.1,0.07), brass, x,3.6,7.56);
      add(new THREE.PlaneGeometry(1.32,1.9), glow(0xb8b8b8,{map:framePrint(i)}), x,3.6,7.515).rotation.y=Math.PI;
      add(bx(0.8,0.05,0.14), brass, x,4.82,7.48); add(bx(0.7,0.02,0.08), warmM, x,4.79,7.46); });
    const gt=new THREE.Group(); gt.position.set(3.2,0,5.3); grp.add(gt);                        // the game table, on its own rug
    add(cyl(2.3,2.3,0.02,36), std(0x4a2032,{roughness:1}), 0,0.03,0, gt);
    add(cyl(0.85,0.85,0.07,28), walnut, 0,1.0,0, gt); add(cyl(0.09,0.09,0.95,10), walnut, 0,0.5,0, gt); add(cyl(0.45,0.5,0.06,16), walnut, 0,0.06,0, gt);
    const chess=tex(64,64,1,1,(g,w,h)=>{ for(let r=0;r<8;r++) for(let c=0;c<8;c++){ g.fillStyle=(r+c)%2?'#3a2412':'#d8c9a0'; g.fillRect(c*8,r*8,8,8); } });
    add(new THREE.PlaneGeometry(0.8,0.8), std(0xffffff,{map:chess, roughness:0.6, emissive:0x2a2418, emissiveIntensity:0.5}), 0,1.045,0, gt).rotation.x=-Math.PI/2;
    [[-0.35,-0.25,1],[-0.15,-0.35,1],[0.05,-0.25,1],[0.25,-0.35,1],[-0.25,0.05,1],[0.35,0.25,0],[0.15,0.35,0],[-0.05,0.25,0],[-0.25,0.35,0],[0.15,-0.05,0]].forEach(([x,z,w])=>
      add(cyl(0.025,0.04,0.13,8), std(w?0xe8dcc0:0x2a1a10,{roughness:0.5, emissive:w?0x5a5240:0x0a0604, emissiveIntensity:0.6}), x,1.11,z, gt));
    for(const s of [-1,1]){ const ch2=new THREE.Group(); ch2.position.set(s*1.6,0,0); ch2.rotation.y=-s*Math.PI/2; gt.add(ch2);
      add(bx(0.95,0.45,0.9), fabricM, 0,0.55,0, ch2); add(bx(0.95,1.0,0.2), fabricM, 0,1.05,-0.42, ch2);
      for(const x of [-0.5,0.5]) add(bx(0.14,0.42,0.9), fabricM, x,0.9,0, ch2); }
    add(cyl(0.035,0.035,4.0,8), brass, 7.7,2.0,7.0); add(cyl(0.3,0.34,0.06,14), brass, 7.7,0.03,7.0);       // the coat stand
    for(const a of [0,1.57,3.14,4.71]){ const hk=add(bx(0.34,0.03,0.03), brass, 7.7+Math.cos(a)*0.17,3.85,7.0+Math.sin(a)*0.17); hk.rotation.y=-a; }
    add(bx(0.55,1.5,0.2), std(0x26304e,{roughness:0.95, emissive:0x0c1020, emissiveIntensity:0.8}), 7.36,3.0,7.0);   // a work coat
    const fcap=add(cyl(0.2,0.2,0.07,14), capM, 7.7,3.92,6.66); fcap.rotation.x=0.5;                          // a flat cap on a hook
    const pailM=std(0x8a8f9c,{metalness:0.8, roughness:0.45, emissive:0x24262c, emissiveIntensity:0.8});
    add(bx(0.42,0.24,0.24), pailM, 7.1,0.12,7.15);                                                           // and a lunch pail
    add(new THREE.CylinderGeometry(0.12,0.12,0.42,12,1,false,0,Math.PI), pailM, 7.1,0.24,7.15).rotation.z=Math.PI/2;
    const ironTick=(dt,T)=>{
      const u=(T%2.8)/1.0;                                    // one toss every 2.8 seconds; the rivet is in the air for the first of them
      hotRivet.visible=u<1;
      if(u<1){ hotRivet.position.set(-1.35+u*3.0, 0.95+Math.sin(u*Math.PI)*0.85, 0.02); heater.arm.rotation.x=-2.4+Math.min(1,u*3)*1.6; }
      else heater.arm.rotation.x+=(-0.3-heater.arm.rotation.x)*Math.min(1,dt*3);
      coals.scale.setScalar(0.9+0.15*Math.sin(T*9)+0.08*Math.sin(T*23));
    };
//@@ willis
    // Two tributes. For the Bears: navy and orange pennants and a football. For
    // Mr Capone: the pool table is reserved in his name under a billiard lamp, and
    // he has left his hat, a cigar and a violin case behind.
    const pennants=[]; for(let i=0;i<11;i++){ const p=add(new THREE.ConeGeometry(0.2,0.5,3), glow(i%2?0xe0621a:0x2a4cae), -5.0+i*0.42,4.7,-2.0); p.rotation.x=Math.PI; p.scale.z=0.12; pennants.push(p); }
    add(bx(4.4,0.02,0.02), blackM, -2.9,4.96,-2.0); for(const x of [-5.1,-0.7]) add(cyl(0.012,0.012,2.04,4), blackM, x,5.98,-2.0);
    const ballM=std(0x7a4322,{roughness:0.8, emissive:0x3a1e0e, emissiveIntensity:0.8});
    const fb=add(sph(0.2,14,10), ballM, -6.3,0.69,1.75); fb.scale.set(1.65,1,1); fb.rotation.y=0.5;
    add(bx(0.26,0.02,0.05), std(0xf0f0f0,{emissive:0x8a8a8a, emissiveIntensity:0.8}), -6.3,0.89,1.75).rotation.y=0.5;
    // the lamp over the table, and the sign on it
    const shade=std(0x1f6a44,{roughness:0.5, emissive:0x0e3a22, emissiveIntensity:0.9});
    add(bx(2.5,0.24,0.6), shade, 0,2.75,0, pt); add(bx(2.3,0.03,0.46), glow(0xffe2a6), 0,2.62,0, pt);
    for(const x of [-0.95,0.95]) add(cyl(0.012,0.012,4.1,4), brass, x,4.92,0, pt);
    const reserved=tex(1024,160,1,1,(g,w,h)=>{ g.fillStyle='#0c2a1a'; g.fillRect(0,0,w,h); g.strokeStyle='#c79a3a'; g.lineWidth=8; g.strokeRect(8,8,w-16,h-16);
      g.fillStyle='#e8c46a'; g.font='700 84px "Chakra Petch",system-ui,sans-serif'; g.textAlign='center'; g.textBaseline='middle'; g.fillText('RESERVED · A. CAPONE', w/2, h/2+5, w-70); });
    add(new THREE.PlaneGeometry(2.4,0.38), glow(0xd8d8d8,{map:reserved}), 0,2.75,0.31, pt);
    // his hat on the corner of the table
    const felt=std(0x4a4a54,{roughness:0.9, emissive:0x1c1c22, emissiveIntensity:0.9});
    add(cyl(0.3,0.3,0.03,20), felt, -1.12,1.13,-0.42, pt); add(cyl(0.16,0.19,0.2,16), felt, -1.12,1.24,-0.42, pt); add(cyl(0.195,0.195,0.05,16), blackM, -1.12,1.17,-0.42, pt);
    // a cigar, still lit
    add(cyl(0.12,0.1,0.04,14), chrome, 1.22,1.13,0.5, pt);
    const cigar=add(cyl(0.022,0.022,0.24,6), std(0x5a3a1c,{roughness:0.9}), 1.22,1.17,0.5, pt); cigar.rotation.z=Math.PI/2;
    const ember=add(sph(0.03,8,6), glow(0xff7a1e), 1.35,1.17,0.5, pt);
    // and the violin case, leaning on the end of the table
    const vcase=add(bx(0.38,1.3,0.17), std(0x1c1612,{roughness:0.6, emissive:0x0c0906, emissiveIntensity:0.9}), -1.82,0.66,0.15, pt); vcase.rotation.z=-0.2;
    for(const y of [0.35,0.95]) add(bx(0.06,0.05,0.02), brass, -1.82+(y-0.66)*0.2,y,0.245, pt);
    // ----- the other half of the loft: a jukebox, a dartboard and a neon sign on
    // the front wall, an upright piano, a high table, and kegs by the door
    const dkwood=std(0x3a2414,{roughness:0.7, emissive:0x140c06, emissiveIntensity:0.7});
    const jb=new THREE.Group(); jb.position.set(-6.4,0,7.15); jb.rotation.y=Math.PI; grp.add(jb);          // it faces the room
    add(bx(1.5,1.9,0.8), dkwood, 0,0.95,0, jb);
    const jtop=add(new THREE.CylinderGeometry(0.75,0.75,0.8,24,1,false,Math.PI/2,Math.PI), dkwood, 0,1.9,0, jb); jtop.rotation.x=Math.PI/2;
    const jtubes=[];
    for(const r of [0.64,0.5]) jtubes.push(add(new THREE.TorusGeometry(r,0.045,8,24,Math.PI), glow(0xffa64a), 0,1.9,0.42, jb));
    for(const x of [-0.64,0.64]) jtubes.push(add(bx(0.09,1.5,0.05), glow(0xffa64a), x,1.15,0.42, jb));
    add(bx(0.86,0.42,0.02), glow(0xfff1c9), 0,1.52,0.415, jb);
    for(let i=0;i<5;i++) jtubes.push(add(bx(0.1,0.7,0.03), glow(0x6fb6ff), -0.36+i*0.18,0.62,0.415, jb));
    const dartT=tex(256,256,1,1,(g,w,h)=>{ const c=w/2; g.fillStyle='#14110f'; g.fillRect(0,0,w,h);
      for(let i=0;i<20;i++){ const a0=i/20*Math.PI*2-Math.PI/20, a1=a0+Math.PI/10;
        for(const [r0,r1,odd,even] of [[118,106,'#b8322e','#2f7a4a'],[106,70,'#e8dcc0','#1a1612'],[70,60,'#b8322e','#2f7a4a'],[60,16,'#e8dcc0','#1a1612']]){
          g.beginPath(); g.arc(c,c,r0,a0,a1); g.arc(c,c,r1,a1,a0,true); g.closePath(); g.fillStyle=i%2?odd:even; g.fill(); } }
      g.fillStyle='#2f7a4a'; g.beginPath(); g.arc(c,c,16,0,7); g.fill(); g.fillStyle='#b8322e'; g.beginPath(); g.arc(c,c,7,0,7); g.fill(); });
    add(new THREE.CircleGeometry(0.62,40), glow(0xb4b4b4,{map:dartT}), -0.6,4.3,7.53).rotation.y=Math.PI;
    for(const [x,y] of [[-0.52,4.42],[-0.7,4.2],[-0.38,4.12]]){ const dart=add(cyl(0.012,0.012,0.3,5), chrome, x,y,7.38); dart.rotation.x=Math.PI/2; add(bx(0.09,0.09,0.01), glow(0xffcf5c), x,y,7.22); }
    const neonT=tex(1024,256,1,1,(g,w,h)=>{ g.fillStyle='#0c0810'; g.fillRect(0,0,w,h); g.textAlign='center'; g.textBaseline='middle';
      g.font='700 150px "Chakra Petch",system-ui,sans-serif'; g.shadowColor='#ff4fa0'; g.shadowBlur=38; g.fillStyle='#ffd6ea'; g.fillText('WINDY CITY', w/2, h/2-6, w-80);
      g.shadowColor='#3df0e0'; g.fillStyle='#bafaf4'; g.fillRect(170,h-52,w-340,8); });
    const neonM=glow(0xffffff,{map:neonT}); add(new THREE.PlaneGeometry(3.6,0.9), neonM, 1.9,4.9,7.53).rotation.y=Math.PI;
    add(bx(0.7,1.6,2.5), dkwood, -8.6,0.8,4.4); add(bx(0.42,0.1,2.3), dkwood, -8.08,0.95,4.4);              // the piano, on the left wall
    add(bx(0.3,0.03,2.2), std(0xe8e6da,{roughness:0.4, emissive:0x6a6860, emissiveIntensity:0.7}), -8.04,1.02,4.4);
    for(let i=0;i<15;i++) if(i%7!==2 && i%7!==6) add(bx(0.18,0.04,0.07), blackM, -8.11,1.05,3.38+i*0.146);
    add(new THREE.PlaneGeometry(0.7,0.5), glow(0xd8d4c4), -8.22,1.85,4.4).rotation.y=Math.PI/2;              // sheet music
    add(cyl(0.3,0.3,0.1,14), leather, -7.25,0.62,4.4); add(cyl(0.05,0.05,0.56,8), chrome, -7.25,0.3,4.4); add(cyl(0.24,0.24,0.04,12), chrome, -7.25,0.02,4.4);
    add(cyl(0.55,0.55,0.05,20), dkwood, 2.8,1.5,5.4); add(cyl(0.05,0.05,1.5,8), chrome, 2.8,0.75,5.4); add(cyl(0.36,0.36,0.04,14), chrome, 2.8,0.02,5.4);   // the high table
    for(const x of [1.8,3.8]){ add(cyl(0.28,0.28,0.1,14), leather, x,1.05,5.4); add(cyl(0.04,0.04,1.0,6), chrome, x,0.5,5.4); add(cyl(0.24,0.24,0.04,12), chrome, x,0.02,5.4); }
    for(const [x,z] of [[2.6,5.3],[3.0,5.5]]) add(cyl(0.06,0.05,0.2,8), std(0xd6a21e,{transparent:true, opacity:0.8, roughness:0.1, emissive:0x6a4a08, emissiveIntensity:0.9}), x,1.63,z);
    add(bx(0.13,0.03,0.19), std(0xf0f0f0,{emissive:0x8a8a8a, emissiveIntensity:0.7}), 2.85,1.54,5.22);
    const kegM=std(0x9aa0b0,{metalness:0.85, roughness:0.4, emissive:0x24262e, emissiveIntensity:0.8});
    for(const [x,z] of [[7.9,7.0],[7.15,7.15]]){ add(cyl(0.36,0.36,0.9,16), kegM, x,0.45,z); for(const y of [0.2,0.7]) add(cyl(0.375,0.375,0.05,16), steel, x,y,z); }
    // ----- a game in progress (Evan, 21 December): a warm light over the felt, a second
    // cue against the rail, chalk, two glasses, a stool with a jacket over it, and the
    // house rules chalked up on the left wall
    const tableL=new THREE.PointLight(0xffd9a0, 9, 6.5, 2); tableL.position.set(0,2.45,0); pt.add(tableL);
    const cue2=add(cyl(0.02,0.03,2.1,6), std(0xb58a4a,{emissive:0x3a2a12, emissiveIntensity:0.6}), 0.95,1.0,0.927, pt); cue2.rotation.x=-0.313;   // foot on the floor, resting on the rail
    add(bx(0.07,0.06,0.07), std(0x3f7fd0,{roughness:0.9, emissive:0x14305a, emissiveIntensity:0.9}), -0.55,1.11,0.81, pt);        // chalk
    const whisky=std(0xb8742a,{transparent:true, opacity:0.85, roughness:0.1, emissive:0x5a3210, emissiveIntensity:0.9});
    for(const x of [0.25,0.5]) add(cyl(0.05,0.045,0.12,8), whisky, x,1.14,-0.81, pt);
    add(cyl(0.28,0.28,0.1,14), leather, -0.6,1.05,1.5, pt); add(cyl(0.04,0.04,1.0,6), chrome, -0.6,0.5,1.5, pt); add(cyl(0.24,0.24,0.04,12), chrome, -0.6,0.02,1.5, pt);
    const coat=std(0x2c3550,{roughness:0.95, emissive:0x0e1220, emissiveIntensity:0.9});
    add(bx(0.52,0.07,0.46), coat, -0.6,1.135,1.5, pt); add(bx(0.52,0.46,0.06), coat, -0.6,0.92,1.75, pt);
    const rulesT=tex(512,384,1,1,(g,w,h)=>{ g.fillStyle='#14231b'; g.fillRect(0,0,w,h); g.strokeStyle='#8a6a3a'; g.lineWidth=14; g.strokeRect(7,7,w-14,h-14);
      g.fillStyle='#ece8d8'; g.textAlign='center'; g.font='700 56px "Chakra Petch",system-ui,sans-serif'; g.fillText('HOUSE RULES', w/2, 92, w-60);
      g.font='500 32px "IBM Plex Mono",ui-monospace,monospace'; ['Call your shot','Loser racks','Winner buys the round','No drinks on the felt'].forEach((t,i)=>g.fillText(t, w/2, 164+i*54, w-60)); });
    add(bx(0.06,1.9,2.5), dkwood, -8.94,3.3,-2.7); add(new THREE.PlaneGeometry(2.4,1.8), glow(0xb4b4b4,{map:rulesT}), -8.9,3.3,-2.7).rotation.y=Math.PI/2;
    // ----- a tommy gun on the left wall over the piano, between the flag and the poster (Evan, 21 December), on a wooden
    // board with a picture light, and a brass plate: "Chicago typewriter"
    const tg=new THREE.Group(); tg.position.set(-8.86,3.75,3.65); tg.rotation.y=Math.PI/2; tg.scale.setScalar(1.6); grp.add(tg);
    const gunM=std(0x3a3f4a,{metalness:0.8, roughness:0.35, emissive:0x1c2028, emissiveIntensity:1.0});
    const stockM=std(0x8a4a22,{roughness:0.55, emissive:0x3a1c0c, emissiveIntensity:1.0});
    add(bx(1.3,0.62,0.04), std(0x5a3c22,{roughness:0.7, emissive:0x24160c, emissiveIntensity:0.9}), 0,-0.04,-0.06, tg);   // the board
    for(const x of [-0.3,0.3]) add(bx(0.04,0.04,0.08), brass, x,-0.02,-0.01, tg);               // two pegs
    add(bx(0.36,0.12,0.06), stockM, -0.45,-0.02,0.04, tg).rotation.z=0.08;                      // stock
    add(bx(0.42,0.1,0.07), gunM, -0.06,0.02,0.04, tg);                                          // receiver
    add(bx(0.06,0.14,0.05), stockM, -0.17,-0.09,0.04, tg).rotation.z=0.25;                      // pistol grip
    add(bx(0.07,0.015,0.03), gunM, -0.07,-0.065,0.04, tg);                                      // trigger guard
    add(bx(0.05,0.13,0.05), stockM, 0.17,-0.08,0.04, tg);                                       // front grip
    add(cyl(0.11,0.11,0.06,20), gunM, 0.02,-0.12,0.04, tg).rotation.x=Math.PI/2;                // drum
    add(cyl(0.03,0.03,0.24,6), brass, 0.02,-0.12,0.075, tg).rotation.x=Math.PI/2;               // drum hub
    add(cyl(0.028,0.028,0.36,10), gunM, 0.33,0.03,0.04, tg).rotation.z=Math.PI/2;               // barrel
    for(let x=0.2;x<=0.43;x+=0.032) add(cyl(0.042,0.042,0.012,12), gunM, x,0.03,0.04, tg).rotation.z=Math.PI/2;   // cooling fins
    add(cyl(0.036,0.036,0.07,10), gunM, 0.53,0.03,0.04, tg).rotation.z=Math.PI/2;              // muzzle
    add(bx(0.03,0.03,0.02), gunM, -0.22,0.085,0.04, tg);                                        // rear sight
    const plateT=tex(512,96,1,1,(g,w,h)=>{ g.fillStyle='#8a6a2a'; g.fillRect(0,0,w,h); g.strokeStyle='#4a3410'; g.lineWidth=6; g.strokeRect(4,4,w-8,h-8);
      g.fillStyle='#1c1206'; g.textAlign='center'; g.textBaseline='middle'; g.font='700 40px "Chakra Petch",system-ui,sans-serif'; g.fillText('CHICAGO TYPEWRITER', w/2, h/2+2, w-40); });
    add(new THREE.PlaneGeometry(0.72,0.135), glow(0xb4b4b4,{map:plateT}), 0,-0.29,-0.035, tg);
    add(bx(0.7,0.04,0.06), brass, 0,0.36,0.05, tg); add(bx(0.62,0.012,0.04), glow(0xffe2a6), 0,0.34,0.07, tg);   // picture light
    const gunL=new THREE.PointLight(0xffd9a0, 4, 2.6, 2); gunL.position.set(0,0.25,0.55); tg.add(gunL);
    return (dt,T)=>{
      jtubes.forEach((m,i)=>{ m.material.color.setHSL((T*0.07+i*0.11)%1, 0.85, 0.58); });
      neonM.color.setScalar(Math.sin(T*23)>0.96 || Math.sin(T*1.3)>0.985 ? 0.45 : 1);
      pennants.forEach((p,i)=>{ p.rotation.z=Math.sin(T*1.6+i*0.6)*0.14; });
      ember.scale.setScalar(0.85+0.3*Math.sin(T*3.1)+0.1*Math.sin(T*11));
    };
//@@ one-wtc
    // ----- the other half of the lobby: a stone console, a skyline of steel bars
    // with a line of light under it, three clocks for three markets, two chairs
    add(bx(5.6,0.85,0.7), whiteM, -3.4,0.425,7.2); add(bx(5.7,0.04,0.74), chrome, -3.4,0.87,7.2);
    add(cyl(0.16,0.12,0.5,12), whiteM, -5.6,1.14,7.2);                                           // an orchid
    for(const [dx,h] of [[0,1.1],[0.1,0.85],[-0.09,0.7]]){ add(cyl(0.012,0.012,h,4), leafM, -5.6+dx,1.39+h/2,7.2); for(let k=0;k<3;k++) add(sph(0.07,8,6), whiteM, -5.6+dx+0.05*k,1.39+h-k*0.18,7.2-0.05*k); }
    add(cyl(0.03,0.03,0.6,8), chrome, -1.3,1.19,7.2); add(cyl(0.16,0.16,0.03,14), chrome, -1.3,0.9,7.2); add(sph(0.2,14,10), glow(0xfff1d6), -1.3,1.62,7.2);   // a lamp
    [0x2f4f8f,0xcfd6ee,0x7a8ab8].forEach((c,k)=>add(bx(0.52-k*0.05,0.08,0.36), std(c,{roughness:0.8, emissive:0x10182c, emissiveIntensity:0.7}), -3.4,0.93+k*0.08,7.15));
    add(bx(5.5,0.04,0.03), glow(0x9fb8dd), 1.3,1.92,7.55);
    for(let i=0;i<24;i++){ const h=0.6+2.6*Math.abs(Math.sin(i*1.7)*Math.cos(i*0.6+1)); add(bx(0.16,h,0.07), i%4?chrome:whiteM, -1.3+i*0.226,2.0+h/2,7.54); }
    const clockHands=[];
    // hours ahead of New York today, asked of the calendar so daylight saving is right
    const ahead=(tz,usual)=>{ try{ const f=z=>+new Intl.DateTimeFormat('en-US',{timeZone:z,hour:'numeric',hourCycle:'h23'}).format(new Date()); return (f(tz)-f('America/New_York')+24)%24; }catch(e){ return usual; } };
    [['NEW YORK',0],['LONDON',ahead('Europe/London',5)],['TOKYO',ahead('Asia/Tokyo',14)]].forEach(([city,off],i)=>{ const x=-8.0+i*1.4;
      add(new THREE.TorusGeometry(0.5,0.035,8,40), chrome, x,4.3,7.55);
      add(new THREE.CircleGeometry(0.5,32), std(0xe9ecff,{roughness:0.6, emissive:0x5a6288, emissiveIntensity:0.7}), x,4.3,7.56).rotation.y=Math.PI;
      const hh=new THREE.Group(), mm=new THREE.Group(); hh.position.set(x,4.3,7.52); mm.position.set(x,4.3,7.5); grp.add(hh,mm);
      add(bx(0.045,0.26,0.02), blackM, 0,0.13,0, hh); add(bx(0.03,0.4,0.02), blackM, 0,0.2,0, mm); clockHands.push({hh,mm,off});
      const lab=tex(256,64,1,1,(g,w,h)=>{ g.fillStyle='#0a0f24'; g.fillRect(0,0,w,h); g.fillStyle='#cfd6ee'; g.font='600 30px "IBM Plex Mono",ui-monospace,monospace'; g.textAlign='center'; g.textBaseline='middle'; g.fillText(city, w/2, h/2+2); });
      add(new THREE.PlaneGeometry(1.0,0.25), glow(0xc8c8c8,{map:lab}), x,3.5,7.55).rotation.y=Math.PI; });
    for(const [x,s] of [[-0.7,1],[2.0,-1]]){                                                     // two cube chairs facing each other, clear of the door (x 4.1 to 6.9)
      add(bx(1.3,0.42,1.3), whiteM, x,0.55,5.7); add(bx(0.24,0.95,1.3), whiteM, x-s*0.55,0.95,5.7);
      add(bx(1.36,0.06,1.36), chrome, x,0.31,5.7); for(const dx of [-0.6,0.6]) for(const dz of [-0.6,0.6]) add(cyl(0.03,0.03,0.3,6), chrome, x+dx,0.15,5.7+dz); }
    add(cyl(0.55,0.55,0.05,24), std(0x9fc4ff,{transparent:true, opacity:0.35, roughness:0.05}), 0.65,0.6,5.7); add(cyl(0.05,0.2,0.58,10), chrome, 0.65,0.29,5.7);
    add(cyl(0.04,0.04,4.4,8), chrome, 8.45,2.2,7.1); add(cyl(0.34,0.34,0.05,16), chrome, 8.45,0.03,7.1);     // a floor lamp in the corner, clear of the door
    add(sph(0.3,16,12), glow(0xfff1d6), 8.45,4.55,7.1);
    const lobbyTick=(dt,T)=>{ const [h,m]=clockStr(simT).split(':').map(Number); if(!Number.isFinite(h)||!Number.isFinite(m)) return;
      // the three faces read the same shift clock, moved on by each city's hours ahead of New York
      for(const c of clockHands){ c.mm.rotation.z=m/60*Math.PI*2; c.hh.rotation.z=(((h+c.off)%12)+m/60)/12*Math.PI*2; } };
