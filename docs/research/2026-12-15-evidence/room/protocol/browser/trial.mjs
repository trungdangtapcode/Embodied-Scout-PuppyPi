import {readFileSync as read, writeFileSync as write, appendFileSync as append, mkdirSync as mkdir} from 'node:fs';
import {resolve,basename} from 'node:path';
import {createHash} from 'node:crypto';
import {expect} from '../../web/node_modules/@playwright/test/index.mjs';
import {openBrowser,inspectTopDown,inspectRender} from '../../tests/acceptance/world_model/console.mjs';
import {openWorkspaceTool} from '../../tests/acceptance/common/workspace-tools.mjs';
import {observeBody} from './observer.mjs';
import {planarDistanceCm,yawChangeRad} from '../../tests/acceptance/fleet/support/measured-motion.mjs';

const [dir,trial]=process.argv.slice(2);
const root=process.env.RUN, output=resolve(root,trial);
const identity=JSON.parse(read(dir+'/manifest.json','utf8'));
const p=identity.profile;
expect(p).toMatchObject({app_port:18093,relay_port:18794,backend:'hiwonder_sdk_qemu_v1',scene:'furnished_room_v1',vendor_sdk_profile:'joystick-autogait'});
expect(identity.container_name).toBe('puppypi-gazebo-'+basename(dir));
const text=read(root+'/forward.txt','utf8').trim();
const base='http://127.0.0.1:'+p.app_port;
const {page,browser,api,action,button,evidence,snapshot,until,ready,errors}=await openBrowser(base,output);
const nav=(name)=>page.getByRole('button',{name,exact:true});
const world=async()=>{await nav('Memory').click();await openWorkspaceTool(page,'3D World');await expect(button('New map')).toBeVisible()};
const shot=async(name)=>{await page.mouse.move(0,0);await page.screenshot({path:output+'/'+name+'.png',animations:'disabled',timeout:9000})};
const result={source:basename(dir),rgbHz:p.camera_hz,dropEvery:p.camera_drop_every,task:'vlnce',text,errors,completion:'unverified',jobs:[],requests:[]};
const save=()=>evidence('result',result);
let paired=false, active=false, mapping=false, observer=null, lastId, start;
const jobs=new Set();
async function state(){
  const v=await api('/state'), c=v.control, t=v.telemetry.measured_pose;
  expect(v.mode).toBe('simulation');
  expect(v.simulation.backend).toBe(p.backend);
  expect(t.source).toBe('gazebo_model_states_world_diagnostic_only');
  const status={t:Date.now(),frame:v.camera.frame_id,pose:t.pose,poseFresh:t.fresh,armed:c.armed,vx:c.command.vx_cm_s,yaw:c.command.yaw_rate_rad_s,stopAck:c.stop_acknowledged,reason:c.reason,ack:c.last_ack_at,source:v.camera.provenance?.source,callbacks:v.simulation.camera_callbacks,omitted:v.simulation.camera_omissions,fault:c.fault??v.simulation.fault,sdk:v.simulation.backend_status?.latest_sdk_target?.command_count};
  append(output+'/state.jsonl',JSON.stringify(status)+'\n');
  if(status.fault || !v.simulation.ready)throw Error('Simulation controller unavailable: '+JSON.stringify(status.fault));
  return status;
}
async function poll(){
  const [w,s]=await Promise.all([api('/waypoints'),state()]);
  const f=w.follow,j=w.latest;
  append(output+'/follow.jsonl',JSON.stringify({at:Date.now(),...f})+'\n');
  if(j?.result && !jobs.has(j.id) && j.id!==lastId){
    jobs.add(j.id);
    const response=await page.request.get(base+'/api/waypoints/'+j.id+'/image');
    try {
      if(!response.ok())throw Error('Input JPEG '+response.status());
      const buf=await response.body(), sha=createHash('sha256').update(buf).digest('hex');
      const key=String(jobs.size).padStart(2,'0');
      write(output+'/inputs/'+key+'.jpg',buf);
      evidence('inputs/'+key,{...j,sha256:sha});
      const item={key,at:Date.now(),id:j.id,frame:j.frame_id,sha256:sha,stop:j.result.stop,endpoint:j.result.waypoints.at(-1),waypoints:j.result.waypoints.length,roundtrip_ms:j.roundtrip_ms,server_ms:j.result.server_latency_ms,command:[s.vx,s.yaw]};
      result.jobs.push(item);save();
      console.log(key,j.frame_id.split(':').at(-1),item.stop,item.endpoint?.map(x=>+x.toFixed(3)),item.command);
    }finally{await response.dispose()}
  }
  return {f,s};
}
async function run(){
  await page.goto(base);
  await page.getByLabel('Pairing code').fill(read(dir+'/pairing-code.txt','utf8').trim());
  await nav('Open Field Console').click();
  await expect(page.getByAltText('Robot camera view')).toBeVisible({timeout:30000});
  const s=await state();expect(s.armed).toBe(false);paired=true;
  page.on('request',r=>{if(r.method()!=='GET'&&!r.url().endsWith('/api/control-observations'))result.requests.push({t:Date.now(),path:new URL(r.url()).pathname,method:r.method()})});
  await nav('Drive').click();
  result.initial=await state();await shot('01-start');
  const cfg=await api('/exploration/settings');evidence('profile',cfg);
  expect(cfg.host.follow_enabled&&cfg.host.mapping_enabled).toBe(true);
  const backend=await api('/waypoints/backend?task=vlnce');result.backend=backend;
  expect(backend).toMatchObject({task:'vlnce',ready:true,horizon:10,model:'LightNav-0.5'});
  const gpu=(await api()).worker;
  expect(gpu.ready).toBe(true);expect(gpu.device).toMatch(/^cuda/);
  console.log('Ready:',backend,gpu.device);
  await nav('Console settings').click();await nav('Exploration settings').click();
  const dialog=page.getByRole('dialog',{name:'Exploration settings'});
  await expect(dialog.getByLabel('Max VLA loops')).toBeVisible();await dialog.getByLabel('Loops per target',{exact:true}).fill('3');
  await dialog.getByRole('button',{name:'Save changes',exact:true}).click();
  await expect(dialog.getByText('Saved to Scout')).toBeVisible();
  const updated=await api('/exploration/settings');
  expect(updated.settings.vla.max_loops_per_target).toBe(3);
  evidence('control-profile',updated);await shot('02-budget');
  await dialog.getByRole('button',{name:'Mission',exact:true}).click();
  await expect(dialog.getByText('Automatic room exploration is unavailable.')).toBeVisible();
  await shot('03-mission');await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();
  await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).toHaveCount(0);
  await world();await page.getByLabel('Checkpoint name').fill('room_'+trial);
  await action('New map','maps/new');await action('Start stream','stream/start');mapping=true;
  await until(api,ready,'ARTDECO warmup',60000);
  const warm=await snapshot('04-map-initial'); result.mapBefore=warm.local.integrated_frames;
  await nav('Missions').click();await openWorkspaceTool(page,'Waypoints');
  await page.getByLabel('Target instruction').fill(text);
  const trigger=nav('Run VLA');
  await expect(trigger).toBeEnabled({timeout:18000});await shot('05-query');
  lastId=(await api('/waypoints')).latest?.id;
  observer=await observeBody(dir,output+'/poses.jsonl');
  result.before=await state();expect(result.before.armed).toBe(false);
  mkdir(output+'/inputs');
  const ack=page.waitForResponse(r=>r.url()===base+'/api/waypoints/follow'&&r.request().method()==='POST');
  start=Date.now();result.started=start;active=true;
  await trigger.click();
  const rx=await ack;result.response={at:Date.now(),code:rx.status(),body:await rx.json()};save();
  console.log('Signal',result.response);
  expect(rx.status()).toBe(200);
  const captures=[1,4,10,16,24,29];
  let lastStatus;
  do{
    const {f,s}=await poll();
    if(s.vx>0 && !result.mobileAt) result.mobileAt=Date.now();
    if(f.active && result.mobileAt && !result.sentStop && Date.now()-result.mobileAt>=1450){
      result.sentStop=Date.now(); await nav("STOP").click({timeout:1600}); result.clicked=Date.now();save();
    }
    lastStatus=f;
    if(captures.length && jobs.size>=captures[0]){
      const n=captures.shift();await shot('06-follow-'+String(n).padStart(2,'0'));
    }
    if(!f.active)break;
    await page.waitForTimeout(30);
  }while(Date.now()-start<92000);
  if(lastStatus.active)throw Error('Diagnostic deadline exceeded');
  result.ended=Date.now();result.finished=lastStatus;save();
  console.log('Follow stop',lastStatus);
  await page.waitForTimeout(1100);result.after=await state();await poll();
  expect(result.after.armed).toBe(false);expect(result.after.vx).toBe(0);expect(result.after.yaw).toBe(0);
  active=false;
  await shot('07-result');
  const prev=result.after;
  await page.waitForTimeout(900);result.settled=await state();
  expect(result.settled.armed).toBe(false);expect(result.settled.vx).toBe(0);expect(result.settled.yaw).toBe(0);
  const poses=observer.samples;await observer.close();observer=null;
  const a=poses.findLast(s=>s.body_at<=start)??poses[0],b=poses.at(-1);
  result.motion={start:a,finish:b,samples:poses.length,distance_from_start_cm:planarDistanceCm(a.pose,b.pose),max_radius_cm:Math.max(...poses.map(e=>planarDistanceCm(a.pose,e.pose))),yaw_delta_deg:yawChangeRad(a.pose,b.pose)*180/Math.PI,settled_cm:planarDistanceCm(prev.pose,result.settled.pose)};
  console.log('Motion',result.motion);save();
  if(await nav('Probe input').isEnabled()){
    await nav('Probe input').click();
    await page.getByAltText('Exact waypoint inference input').waitFor({state:'visible',timeout:3000}).then(()=>shot('08-input')).catch(e=>{result.inputError=String(e)});
  }
  await world();await action('Pause','sessions/pause');mapping=false;
  const snap=await snapshot('09-paused');
  result.mapAfter=snap.local;result.keyframes=snap.worker.world_keyframes;result.gaussians=snap.worker.gaussians;
  await page.waitForTimeout(1300);await inspectTopDown(page,button,output+'/10-map.png');
  const grid=await api('/world-model/nav-grid?resolution=0.05&known_cam_height_m=0.12');
  evidence('navgrid',grid);result.grid={counts:grid.counts,frontiers:grid.frontiers?.length};save();
  console.log('Grid diagnostics',result.grid);
  await button('3DGS View').click();
  await page.waitForTimeout(1300);
  const label=snap.worker.sessions[snap.local.default_agent_id].consecutive_lost ? 'Snap to last pose' : 'Snap to robot';
  const render=await action(label,'render');
  result.renderCoverage=render.coverage;
  await inspectRender(page);await shot('11-render');
  await nav('Drive').click();await page.waitForTimeout(1300);await shot('12-after');
  result.final=await state();result.walkthrough='completed';save();
}
try{await run()}catch(e){
  result.failure=String(e);console.error(e);process.exitCode=1;
  if(paired)await shot('failure').catch(()=>{});
}finally{
  if(paired&&active)await nav('STOP').click({timeout:2600}).catch(()=>{});
  if(observer)await observer.close().catch(()=>{});
  if(paired&&mapping)await world().then(async()=>{if(await button('Pause').isEnabled()) await action('Pause','sessions/pause')}).catch(()=>{});
  save();await browser.close();
}
