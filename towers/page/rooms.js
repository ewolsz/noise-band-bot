//@@ empire-state
    // For the ironworkers who raised the building in 1930 and 1931: a riveting gang
    // on a hung beam. The heater tosses a hot rivet; the catcher takes it in his can.
    const iron=new THREE.Group(); iron.position.set(-2.0,5.25,-1.2); grp.add(iron);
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
    const ironPlate=tex(1024,112,1,1,(g,w,h)=>{ g.fillStyle='#1a1208'; g.fillRect(0,0,w,h); g.strokeStyle='#c79a3a'; g.lineWidth=5; g.strokeRect(6,6,w-12,h-12);
      g.fillStyle='#e8c46a'; g.font='600 46px "Chakra Petch",system-ui,sans-serif'; g.textAlign='center'; g.textBaseline='middle';
      g.fillText('FOR THE IRONWORKERS WHO RAISED IT · 1930–31', w/2, h/2+3, w-50); });
    add(new THREE.PlaneGeometry(4.2,0.46), glow(0xcfcfcf,{map:ironPlate}), 0,-0.58,0.05, iron);
    for(const x of [-2.0,2.0]) add(cyl(0.01,0.01,0.2,4), brass, x,-0.34,0.05, iron);
    const ironTick=(dt,T)=>{
      const u=(T%2.8)/1.0;                                    // one toss every 2.8 seconds; the rivet is in the air for the first of them
      hotRivet.visible=u<1;
      if(u<1){ hotRivet.position.set(-1.35+u*3.0, 0.95+Math.sin(u*Math.PI)*0.85, 0.02); heater.arm.rotation.x=-2.4+Math.min(1,u*3)*1.6; }
      else heater.arm.rotation.x+=(-0.3-heater.arm.rotation.x)*Math.min(1,dt*3);
      coals.scale.setScalar(0.9+0.15*Math.sin(T*9)+0.08*Math.sin(T*23));
    };
//@@ willis
    // Two tributes. For the Bears: navy and orange pennants and a banner. For
    // Mr Capone: the pool table is reserved in his name under a billiard lamp, and
    // he has left his hat, a cigar and a violin case behind.
    const cheer=tex(1024,224,1,1,(g,w,h)=>{ g.fillStyle='#0b1a3a'; g.fillRect(0,0,w,h); g.strokeStyle='#e0621a'; g.lineWidth=14; g.strokeRect(12,12,w-24,h-24);
      g.fillStyle='#f0742a'; g.font='700 118px "Chakra Petch",system-ui,sans-serif'; g.textAlign='center'; g.textBaseline='middle'; g.fillText('BEAR DOWN · CHICAGO', w/2, h/2+6, w-80); });
    add(new THREE.PlaneGeometry(4.6,1.0), glow(0xd8d8d8,{map:cheer}), -2.9,5.5,-2.0);
    for(const x of [-5.0,-0.8]) add(cyl(0.012,0.012,1.0,4), blackM, x,6.5,-2.0);
    const pennants=[]; for(let i=0;i<11;i++){ const p=add(new THREE.ConeGeometry(0.2,0.5,3), glow(i%2?0xe0621a:0x2a4cae), -5.0+i*0.42,4.7,-2.0); p.rotation.x=Math.PI; p.scale.z=0.12; pennants.push(p); }
    add(bx(4.4,0.02,0.02), blackM, -2.9,4.96,-2.0);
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
    return (dt,T)=>{
      pennants.forEach((p,i)=>{ p.rotation.z=Math.sin(T*1.6+i*0.6)*0.14; });
      ember.scale.setScalar(0.85+0.3*Math.sin(T*3.1)+0.1*Math.sin(T*11));
    };
