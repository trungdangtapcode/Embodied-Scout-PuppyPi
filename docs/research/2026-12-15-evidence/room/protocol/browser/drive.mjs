import {readFileSync as readFile, appendFileSync as append} from 'node:fs';
import {basename} from 'node:path';
import {expect} from '../../web/node_modules/@playwright/test/index.mjs';
import {openBrowser} from '../../tests/acceptance/world_model/console.mjs';
import {observeBody,measurePage} from './observer.mjs';
import {forwardTravelCm,planarDistanceCm} from '../../tests/acceptance/fleet/support/measured-motion.mjs';
const [dir,name]=process.argv.slice(2);
const root=process.env.RUN, out=root+'/'+name;
const m=JSON.parse(readFile(dir+'/manifest.json','utf8'));
expect(m.profile).toMatchObject({app_port:18093,relay_port:18794,backend:'hiwonder_sdk_qemu_v1',scene:'furnished_room_v1',vendor_sdk_profile:'joystick-autogait'});
expect(m.container_name).toBe('puppypi-gazebo-'+basename(dir));
const url='http://127.0.0.1:18093';
const {browser,page,api,evidence,until,errors}=await openBrowser(url,out);
await page.addInitScript(measurePage);
const shot=label=>page.screenshot({path:out+'/'+label+'.png',animations:'disabled'});
const button=name=>page.getByRole('button',{name,exact:true});
const result={source:basename(dir),actions:[],errors};
const report=()=>evidence('result',result);
let observer,armed=false;
async function read(){
  const {mode,simulation:s,control:c,telemetry:{measured_pose:t},camera:k}=await api('/state');
  expect(mode).toBe('simulation');
  expect(s.backend).toBe(m.profile.backend);
  expect(c.drive_mode).toBe('vendor_joystick');
  expect(t.source).toBe('gazebo_model_states_world_diagnostic_only');
  const v={t:Date.now(),pose:t.pose,poseFresh:t.fresh,frame:k.frame_id,armed:c.armed,vx:c.command.vx_cm_s,yaw:c.command.yaw_rate_rad_s,stopAck:c.stop_acknowledged,reason:c.reason,ack:c.last_ack_at,sdk:s.backend_status?.latest_sdk_target?.command_count,fault:c.fault||s.fault};
  append(out+'/state.jsonl',JSON.stringify(v)+'\n');
  expect(v.fault).toBeFalsy();expect(s.ready).toBe(true);
  return v;
}
try{
  await page.goto(url);await page.getByLabel('Pairing code').fill(readFile(dir+'/pairing-code.txt','utf8').trim());
  await button('Open Field Console').click();await button('Drive').click();
  await expect(page.getByAltText('Robot camera view')).toBeVisible();

  expect((await api('/waypoints')).follow.active).toBe(false);
  expect((await read()).armed).toBe(false);
  observer=await observeBody(dir,out+'/poses.jsonl');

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
} catch(e) {result.error=String(e);console.error(e);await shot('failure').catch(()=>{});process.exitCode=1}
finally{if(armed)await button('STOP').click({timeout:2500}).catch(()=>{});report();if(observer)await observer.close();await browser.close()}
