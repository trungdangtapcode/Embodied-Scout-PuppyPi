import pathlib,os
r=pathlib.Path(os.environ['RUN'])
s=(r/'manual.mjs').read_text()
s=s[:s.index('const prev=')]+s[s.index('const m='):]
s=s[:s.index('expect(prev.source)')]+s[s.index('expect(m.container_name)'):]
s=s.replace('source:prev.source','source:basename(dir),actions:[]')
s=s.replace("  expect((await api()).local.stream_state).toBe('paused');","")
s=s[:s.index("  await expect(button('Arm controls'))")]+"""
  let idx=0;
  const gestures=JSON.parse(process.env.GESTURES);
  for (const [direction,ms] of gestures) {
    const info={index:++idx,direction,ms};
    result.actions.push(info);
    await expect(button('Arm controls')).toBeEnabled({timeout:8000});
    armed=true;
    await button('Arm controls').click();
    const key=button(direction);
    await expect(key).toBeEnabled({timeout:9000});
    await key.hover();await shot(idx+'-before');
    info.before=await read();
    expect(info.before.armed&&info.before.poseFresh).toBe(true);
    info.started=Date.now();
    await page.mouse.down();
    try{
      info.moving=await until(read,x=>x.armed&&(x.vx!==0||x.yaw!==0),'host nonzero',1300);
      while(Date.now()-info.started<ms){
        const sample=await read();
        expect(sample.armed).toBe(true);
        if(!info.held&&Date.now()-info.started>ms*.53) {info.held=sample;await shot(idx+'-held')}
        await page.waitForTimeout(40);
      }
    }finally{await page.mouse.up();info.release=Date.now()}
    info.neutral=await until(read,x=>x.vx===0&&x.yaw===0,'neutral',3000);
    await button('STOP').click();
    info.stop=await until(read,x=>!x.armed&&x.stopAck&&x.vx===0&&x.yaw===0,'stopped',5500);
    armed=false;
    await page.waitForTimeout(1800);
    info.settled=await read();
    await shot(idx+'-settled');
    expect(info.settled.poseFresh&&info.settled.stopAck&&!info.settled.armed).toBe(true);
    const a=info.before.pose,b=info.settled.pose, yaw=b.yaw_rad-a.yaw_rad;
    info.travelCm=forwardTravelCm(a,b);
    info.displacementCm=planarDistanceCm(a,b);
    info.leftCm=100*((b.y_m-a.y_m)*Math.cos(a.yaw_rad)-(b.x_m-a.x_m)*Math.sin(a.yaw_rad));
    info.turnDeg=Math.atan2(Math.sin(yaw),Math.cos(yaw))*180/Math.PI;
    info.heldMs=info.release-info.started;
    info.heldForwardCm=forwardTravelCm(a,info.neutral.pose);
    console.log(idx,direction,info.heldMs,info.moving.vx,info.moving.yaw,info.heldForwardCm,info.travelCm,info.leftCm,info.turnDeg);
    report();
  }
  result.gestures=await page.evaluate(()=>window.gestures);
""" +s[s.index('} catch(e) {result.error='):]
(r/'drive.mjs').write_text(s)
