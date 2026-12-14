import {readFileSync as readFile, appendFileSync as append} from 'node:fs';
import {basename} from 'node:path';
import {expect} from '../../web/node_modules/@playwright/test/index.mjs';
import {openBrowser} from '../../tests/acceptance/world_model/console.mjs';
import {observeBody,measurePage} from './observer.mjs';
import {forwardTravelCm,planarDistanceCm} from '../../tests/acceptance/fleet/support/measured-motion.mjs';
const [dir,name]=process.argv.slice(2);
const root=process.env.RUN, out=root+'/'+name;
const prev=JSON.parse(readFile(root+'/forward/result.json','utf8'));
const m=JSON.parse(readFile(dir+'/manifest.json','utf8'));
expect(m.profile).toMatchObject({app_port:18093,relay_port:18794,backend:'hiwonder_sdk_qemu_v1',scene:'furnished_room_v1',vendor_sdk_profile:'joystick-autogait'});
expect(prev.source).toBe(basename(dir));
expect(prev.finished.reason).toBe('INVALID_MOTION');
expect(m.container_name).toBe('puppypi-gazebo-'+basename(dir));
const url='http://127.0.0.1:18093';
const {browser,page,api,evidence,until,errors}=await openBrowser(url,out);
await page.addInitScript(measurePage);
const shot=label=>page.screenshot({path:out+'/'+label+'.png',animations:'disabled'});
const button=name=>page.getByRole('button',{name,exact:true});
const result={source:prev.source,errors};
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
  expect((await api()).local.stream_state).toBe('paused');
  expect((await api('/waypoints')).follow.active).toBe(false);
  expect((await read()).armed).toBe(false);
  observer=await observeBody(dir,out+'/poses.jsonl');
  await expect(button('Arm controls')).toBeEnabled();
  armed=true;
  await button('Arm controls').click();
  const key=button('Forward');
  await expect(key).toBeEnabled({timeout:9000});
  await key.hover();await shot('01-before');
  result.before=await read();expect(result.before.armed).toBe(true);expect(result.before.poseFresh).toBe(true);
  result.started=Date.now();
  await page.mouse.down();
  try{
    result.moving=await until(read,x=>x.vx>0&&x.armed,'nonzero host',1000);
    while(Date.now()-result.started<1450){
      const status=await read();
      expect(status.vx).toBeGreaterThan(0);expect(status.armed).toBe(true);
      if(!result.held&&Date.now()-result.started>860){result.held=status;await shot('02-held')}
      await page.waitForTimeout(50);
    }
  }finally{await page.mouse.up();result.release=Date.now()}
  result.neutral=await until(read,x=>x.vx===0&&x.yaw===0,'neutral',3000);
  await button('STOP').click();
  result.stop=await until(read,x=>!x.armed&&x.stopAck&&x.vx===0&&x.yaw===0,'stopped',5500);
  armed=false;
  await page.waitForTimeout(1200);result.settled=await read();await shot('03-stopped');
  expect(result.settled.poseFresh&&result.settled.stopAck&&!result.settled.armed).toBe(true);
  result.travelCm=forwardTravelCm(result.before.pose,result.settled.pose);
  result.displacementCm=planarDistanceCm(result.before.pose,result.settled.pose);
  result.gestures=await page.evaluate(()=>window.gestures);
  result.afterMapping=(await api()).local.stream_state;
  expect(result.afterMapping).toBe('paused');
  console.log(result);
  expect(result.travelCm).toBeGreaterThan(0.5);
} catch(e) {result.error=String(e);console.error(e);await shot('failure').catch(()=>{});process.exitCode=1}
finally{if(armed)await button('STOP').click({timeout:2500}).catch(()=>{});report();if(observer)await observer.close();await browser.close()}
