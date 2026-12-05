import {createHash} from 'node:crypto';
import {readFile, stat, writeFile} from 'node:fs/promises';
import {chromium, expect} from '../../../../web/node_modules/@playwright/test/index.mjs';
import {admin, artifacts as dir, button as namedButton, credential as credentials, operator, simulator} from '../browser.mjs';

// Run through the hosted UI. The launcher scopes interruption and cleanup
// to the new Compose projects created for this invocation.
const browser = await chromium.launch({args:['--disable-gpu']});
const context = await browser.newContext({viewport:{width:1000,height:500}, locale:'vi-VN', hasTouch:true});
const translations = JSON.parse(await readFile('web/src/shared/locales/vi.json','utf8'));
const page = await context.newPage();
const dashboard = await context.newPage();
const button = name => namedButton(page, name);
const state = async () => (await context.request.get(operator+'/api/state')).json();
const captureDigest = async (id) => {
  const response = await context.request.get(operator+'/api/recordings/'+id+'/frames/0');
  expect(response.ok()).toBe(true);
  return createHash('sha256').update(await response.body()).digest('hex');
};
const record = {};
const save = () => writeFile(dir+'/exploratory-result.json', JSON.stringify(record,null,2)+'\n');
const photo = (view, name) => view.screenshot({path:dir+'/'+name+'.png'});
async function visibleBounds(locator) {
  await expect(locator).toBeVisible();
  const rect = await locator.boundingBox();
  const {width, height} = page.viewportSize();
  expect(rect.x).toBeGreaterThanOrEqual(-1);
  expect(rect.y).toBeGreaterThanOrEqual(-1);
  expect(rect.x+rect.width).toBeLessThanOrEqual(width+1);
  expect(rect.y+rect.height).toBeLessThanOrEqual(height+1);
  return rect;
}
let step = 'operator pairing';
try {
  await page.goto(operator);
  const code = page.getByLabel('Pairing code');
  await expect(page.locator('html')).toHaveAttribute('lang','en');
  await expect(code).toHaveAttribute('type','password');
  await code.fill('invalid-codé');
  await code.press('Enter');
  record.wrongCode = await page.getByRole('alert').innerText({timeout:5000});
  expect(record.wrongCode).toBe('Pairing code is incorrect.');
  await photo(page,'01-wrong-code');
  await code.fill(credentials('pairing-code.txt'));
  await code.press('Enter');
  await button('Drive').click();
  await expect(button('Arm controls')).toBeEnabled({timeout:10000});
  const before = await state();
  record.initial = {frame:before.camera.frame_id, measured:before.telemetry.measured_pose, armed:before.control.armed, backend:before.simulation.backend};
  await page.reload();
  await button('Drive').click();
  await expect(button('Arm controls')).toBeEnabled({timeout:10000});
  record.pairedAfterReload = true;
  await photo(page,'02-ready-after-reload');
  await save();

  step = 'admin sign-in with only operator auth in the browser';
  await dashboard.goto(admin);
  record.operatorCannotAccessModules = (await context.request.get(admin+'/api/modules')).status();
  record.operatorCannotStopArchive = (await context.request.post(admin+'/api/modules/telemetry/stop')).status();
  expect(record.operatorCannotAccessModules).toBe(401);
  expect(record.operatorCannotStopArchive).toBe(401);
  const adminCode = dashboard.getByLabel('Admin access code', {exact:true});
  const openAdmin = dashboard.getByRole('button',{name:'Open administration',exact:true});
  await adminCode.fill('invalid-codé');
  const [adminReject] = await Promise.all([
    dashboard.waitForResponse(r => r.url() === admin+'/api/session' && r.request().method() === 'POST'),
    openAdmin.click(),
  ]);
  record.adminWrongCodeStatus = adminReject.status();
  expect(adminReject.status()).toBe(401);
  await adminCode.fill(credentials('admin-access-code.txt'));
  await openAdmin.click();
  const row = dashboard.locator('.module-row').filter({hasText:'psutil and MCAP'});
  await row.locator('summary').click();
  await expect(row.locator('.module-runtime')).toHaveText('Active');
  const live = async () => (await context.request.get(operator+'/api/telemetry/live')).json();
  const archive = async () => (await context.request.get(operator+'/api/telemetry')).json();
  const original = (await archive()).active_id;
  await row.getByRole('button',{name:'Stop recording',exact:true}).click();
  await expect(row.locator('.module-runtime')).toHaveText('Idle');
  const idle = await live();
  await expect.poll(async () => (await live()).current.received_ns).toBeGreaterThan(idle.current.received_ns);
  await photo(dashboard,'03-archive-idle');
  await row.getByRole('button',{name:'Start recording',exact:true}).click();
  await expect(row.locator('.module-runtime')).toHaveText('Active');
  record.archive = {original, newArchive:(await archive()).active_id, liveAdvancedWhileIdle:true};
  expect(original).toBeTruthy();
  expect(record.archive.newArchive).toBeTruthy();
  expect(record.archive.newArchive).not.toEqual(original);
  await save();

  step = 'hold Forward in Drive';
  await page.bringToFront();
  await page.getByRole('slider',{name:'Joystick speed'}).fill('16');
  await button('Arm controls').click();
  await expect(button('Forward')).toBeEnabled();
  await button('Forward').hover();
  const started = performance.now();
  await page.mouse.down();
  await expect.poll(async () => (await state()).control.command.vx_cm_s,{timeout:1050,intervals:[40,60]}).toBeGreaterThan(0);
  await page.waitForTimeout(Math.max(0,800-(performance.now()-started)));
  await page.mouse.up();
  await expect.poll(async () => (await state()).control.command.vx_cm_s).toBe(0);
  await button('STOP').click();
  await expect.poll(async () => (await state()).control.stop_acknowledged).toBe(true);
  const stopped = await state();
  expect(stopped.control.armed).toBe(false);
  expect(stopped.telemetry.measured_pose?.fresh).toBe(true);
  record.afterDrive = {pose:stopped.telemetry.measured_pose, stopAcknowledged:stopped.control.stop_acknowledged};
  const initialPose=before.telemetry.measured_pose.pose;
  const finalPose=record.afterDrive.pose.pose;
  record.forwardDisplacementCm=100*((finalPose.x_m-initialPose.x_m)*Math.cos(initialPose.yaw_rad)+(finalPose.y_m-initialPose.y_m)*Math.sin(initialPose.yaw_rad));
  expect(record.forwardDisplacementCm).toBeGreaterThan(0.5);
  await save();

  step = 'save a capture before restarting the simulator';
  await button('Camera tools').click();
  const tools = page.getByRole('dialog', {name:'Camera tools', exact:true});
  const [capture] = await Promise.all([
    page.waitForResponse(r => r.url() === operator+'/api/captures' && r.request().method() === 'POST'),
    tools.getByRole('button', {name:'Capture', exact:true}).click(),
  ]);
  expect(capture.status()).toBe(201);
  const captured = await capture.json();
  record.capture = {id:captured.id, frame:captured.frame_id, sha256:await captureDigest(captured.id)};
  await expect(tools).toBeHidden();
  await save();

  step = 'stop both simulator containers while Scout browser stays open';
  const previous = await state();
  simulator('stop','--timeout','6','gazebo','sdk');
  await expect(button('Arm controls')).toBeDisabled({timeout:10000});
  await expect.poll(async () => (await state()).camera.fresh).toBe(false);
  const offline = await state();
  record.offline = {connected:offline.connected, cameraFresh:offline.camera.fresh, error:offline.error, armed:offline.control.armed, banner:await page.locator('main').innerText()};
  await expect(page.getByText('Simulator disconnected', {exact:true})).toBeVisible();
  await expect(page.getByText('No live link', {exact:true})).toBeVisible();
  await photo(page,'04-simulator-offline');
  await save();

  step = 'start both simulator containers again in place';
  simulator('up','-d','--wait','--wait-timeout','60');
  await expect(button('Arm controls')).toBeEnabled({timeout:12000});
  const recovered = await state();
  record.recovered = {camera:recovered.camera.frame_id, previous:previous.camera.frame_id, armed:recovered.control.armed, backend:recovered.simulation.backend};
  expect(recovered.camera.frame_id.split(':')[0]).not.toEqual(previous.camera.frame_id.split(':')[0]);
  expect(recovered.control.armed).toBe(false);
  await photo(page,'05-simulator-recovered');
  await save();

  step = 'open the pre-restart capture in Replay';
  await button('Replay').click();
  await page.locator('.replay-list').getByRole('button', {name:/^Capture/}).click();
  const image = page.getByAltText('Recorded source frame');
  await expect(image).toHaveAttribute('data-source-url', '/api/recordings/'+record.capture.id+'/frames/0');
  await expect.poll(() => image.evaluate(el => el.naturalWidth)).toBeGreaterThan(0);
  expect(await captureDigest(record.capture.id)).toBe(record.capture.sha256);
  expect((await state()).control.armed).toBe(false);
  record.capture.reopenedAfterRestart = true;
  await photo(page,'06-replay-after-restart');
  await save();

  step = 'kill only the original SDK during hosted monitoring';
  await button('Drive').click();
  await expect(button('Arm controls')).toBeEnabled();
  simulator('kill','-s','SIGKILL','sdk');
  await expect(button('Arm controls')).toBeDisabled({timeout:10000});
  await expect.poll(async () => (await state()).simulation.fault).toContain('ORIGINAL_SDK_FAILED');
  const sdkFault = await state();
  record.sdkLoss = {
    fault:sdkFault.simulation.fault,
    cameraFresh:sdkFault.camera.fresh,
    armed:sdkFault.control.armed,
    socketLeftByCrash:(await stat(process.env.SCOUT_SIMULATOR_DIR+'/vendor-sdk.sock')).isSocket(),
  };
  expect(record.sdkLoss.armed).toBe(false);
  expect(record.sdkLoss.socketLeftByCrash).toBe(true);
  await photo(page,'07-sdk-fault');
  await save();

  step = 'recreate the simulator connection after SDK failure';
  simulator('stop','--timeout','6','gazebo');
  simulator('up','-d','--wait','--wait-timeout','60');
  await expect(button('Arm controls')).toBeEnabled({timeout:12000});
  const sdkRecovered = await state();
  expect(sdkRecovered.camera.frame_id.split(':')[0]).not.toEqual(sdkFault.camera.frame_id.split(':')[0]);
  expect(sdkRecovered.simulation.fault).toBeNull();
  expect(sdkRecovered.control.armed).toBe(false);
  record.sdkLoss.recoveredFrame = sdkRecovered.camera.frame_id;
  await photo(page,'08-sdk-recovered');
  await save();

  step = 'walk the supported workspace navigation after relaunch';
  await button('Observe').click();
  await expect(page.getByRole('heading',{name:'Observe', exact:true, level:1})).toBeVisible();
  await expect(page.getByRole('img',{name:'Robot camera view'})).toBeVisible();
  await button('Missions').click();
  await button('Checklists').click();
  await expect(page.getByRole('heading',{name:'Checklist assessment'})).toBeVisible();
  await button('Memory').click();
  await expect(button('Upload references')).toBeVisible();
  await button('Drive').click();
  await expect(button('Arm controls')).toBeEnabled();
  expect((await state()).control.armed).toBe(false);
  record.workspaceWalk = ['Observe', 'Missions / Checklists', 'Memory / Library', 'Drive'];
  await save();

  step = 'touch settings, change language, Escape and reload in landscape';
  await page.setViewportSize({width:844,height:390});
  await button('Console settings').tap();
  const settings = page.getByRole('dialog',{name:'Console settings'});
  const settingsBounds = await visibleBounds(settings);
  await settings.getByRole('combobox').selectOption('vi');
  await expect(page.locator('html')).toHaveAttribute('lang','vi');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang','vi');
  await button(translations['Console settings'] ?? 'Console settings').tap();
  await page.getByRole('dialog').getByRole('combobox').selectOption('en');
  await page.keyboard.press('Escape');
  await expect(page.locator('html')).toHaveAttribute('lang','en');
  await expect(button('Arm controls')).toBeEnabled();
  expect((await state()).control.armed).toBe(false);

  step = 'open Telemetry by keyboard and close from Connection';
  const telemetryAction = page.getByRole('button').filter({hasText:/^Telemetry$/});
  record.telemetryButtonName = await telemetryAction.getAttribute('aria-label');
  await telemetryAction.focus();
  await expect(telemetryAction).toBeFocused();
  await page.keyboard.press('Enter');
  const telemetry = page.getByRole('dialog',{name:'Telemetry Console'});
  const telemetryBounds = await visibleBounds(telemetry);
  await telemetry.getByRole('button',{name:'Connection',exact:true}).tap();
  await expect(telemetry.getByRole('button',{name:'Connection',exact:true})).toHaveAttribute('aria-pressed','true');
  await photo(page,'09-landscape-telemetry');
  await page.keyboard.press('Escape');
  await expect(telemetry).toBeHidden();

  step = 'open the persisted Capture in landscape Replay by touch';
  await button('Replay').tap();
  await expect(page.getByRole('heading',{name:'Replay',exact:true,level:1})).toBeVisible();
  const captureRow = page.getByRole('button').filter({hasText:/^Capture/}).first();
  await captureRow.tap();
  const replayFrame = page.getByRole('img',{name:'Recorded source frame'});
  await visibleBounds(replayFrame);
  await expect.poll(() => replayFrame.evaluate(el => el.naturalWidth)).toBeGreaterThan(0);
  const replayImage = await replayFrame.evaluate(el => ({width:el.naturalWidth,height:el.naturalHeight,source:el.getAttribute('data-source-url')}));
  expect(replayImage.source).toContain(record.capture.id);
  await photo(page,'10-landscape-replay');
  await button('Drive').tap();
  await expect(button('Arm controls')).toBeEnabled();
  const returned = await state();
  expect(returned.control.armed).toBe(false);
  record.landscapeNavigation = {settingsBounds, telemetryBounds, replayImage, finalFrame:returned.camera.frame_id, armed:false};
  await save();
  step = 'verify the visible Telemetry label matches its accessible name';
  expect(record.telemetryButtonName).toBe('Telemetry');
} catch (error) {
  record.firstDivergence = {step, message:String(error)};
  const current=await state().catch(()=>null);
  if (current) record.lastState={camera:current.camera, connected:current.connected, fault:current.simulation?.fault, armed:current.control?.armed, reason:current.control?.reason};
  await photo(page,'exploration-failure').catch(()=>{});
  await save();
  throw error;
} finally {
  await page.mouse.up().catch(()=>{});
  await context.request.post(operator+'/api/stop',{timeout:2000}).catch(()=>{});
  await browser.close();
}
