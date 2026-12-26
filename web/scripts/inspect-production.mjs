// Run after npm run build. Pass PLAYWRIGHT_PATH if Playwright isn't installed locally.
import { createRequire } from 'node:module';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { extname, sep } from 'node:path';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || 'playwright');
const dest = resolve('../out/phase3/screenshots');
await mkdir(dest, { recursive: true });
const dist = resolve('dist');
const mime = {'.html':'text/html', '.css':'text/css', '.js':'text/javascript',
              '.glb':'model/gltf-binary', '.json':'application/json', '.png':'image/png', '.webp':'image/webp', '.wasm':'application/wasm', '.gltf':'model/gltf+json', '.bin':'application/octet-stream'};
let browser;
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.setDefaultTimeout(120000);
  const errors = [];
  page.on('pageerror', e => { errors.push(e.message); console.error(e); });
  page.on('console', msg => {
    if (msg.type() !== 'error' || (omit.length && msg.text().includes('404'))) return;
    errors.push(msg.text());
    console.error(msg.text());
  });
  // Serve only the local production files from memory. No listening port or network.
  let omit = [];
  let releaseGLB;
  const glbGate = new Promise(resolveGate => { releaseGLB = resolveGate; });
  let glbRequests = 0;
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname !== 'watch.test') return route.fulfill({status: 204});
    if (omit.some(prefix => url.pathname.includes(prefix))) return route.fulfill({status: 404});
    if (url.pathname.endsWith('6000t.gltf')) {
      glbRequests++;
      await glbGate;
    }
    const file = resolve(dist, '.' + (url.pathname === '/' ? '/index.html' : url.pathname));
    if (!file.startsWith(dist + sep) || !mime[extname(file)]) return route.fulfill({status: 404});
    return route.fulfill({path: file, contentType: mime[extname(file)]});
  });
  await page.goto('https://watch.test/', { waitUntil: 'domcontentloaded' });
  await page.locator('.cover-photo img.is-active').evaluate(img => img.decode());
  assert.equal(glbRequests, 0, 'the Cycles cover must not download the 3D assembly');
  await page.getByRole('link', { name: /探索机械结构/ }).click();
  await page.getByRole('status').filter({hasText:'正在载入完整腕表'}).waitFor();
  await page.locator('canvas').first().waitFor();
  await page.waitForTimeout(700);
  await page.screenshot({path:resolve(dest, 'startup.png')});
  releaseGLB();
  await page.locator('.is-cad').filter({ hasText: 'V3b' }).waitFor();
  await page.locator('.watch-loading').waitFor({state:'detached'});
  assert.equal(glbRequests, 1, 'cold boot must fetch the master only once');
  const click = name => page.getByRole('button', { name, exact: true }).click();
  const shot = async (name, frames = 12) => {
    await page.evaluate(async count => {
      for (let i = 0; i < count; i++) await new Promise(requestAnimationFrame);
    }, frames);
    await page.waitForTimeout(1250);
    await page.screenshot({ path: resolve(dest, name + '.png') });
    console.log(name, 'ok');
  };
  const drawer = async theme => {
    await click('图层');
    const panel = page.locator('.layers-popover');
    await panel.waitFor();
    const box = await panel.boundingBox();
    const bar = await page.locator('.control-deck').boundingBox();
    assert(box.y > 0 && box.y + box.height < bar.y && box.x + box.width <= 1280);
    assert.equal(await panel.locator('input').count(), 6);
    console.log(theme, { box, bar });
    await shot('layers-' + theme, 2);
  };
  await click('暂停');
  await shot('dial-dark');
  const crop = () => page.screenshot({clip:{x:460,y:210,width:360,height:340}});
  const before = await crop();
  await page.mouse.move(610,390);
  await page.mouse.down({button:'left'});
  await page.mouse.move(670,420,{steps:3});
  await page.mouse.up({button:'left'});
  assert(before.equals(await crop()), 'left drag should leave the paused watch still');
  await page.mouse.move(610,390);
  await page.mouse.down({button:'middle'});
  await page.mouse.move(675,420,{steps:4});
  await page.mouse.up({button:'middle'});
  await shot('middle-orbit', 3);
  assert(!before.equals(await crop()), 'middle drag must move the paused watch');
  await click('正面表盘');
  await shot('reset-orbit', 8);
  await page.mouse.move(640,630);
  await page.mouse.down({button:'middle'});
  await page.mouse.move(640,150,{steps:10});
  await page.mouse.up({button:'middle'});
  await shot('flipped', 2);
  assert(!before.equals(await crop()), 'vertical drag must flip the dial');
  await click('背透机芯');
  await shot('caseback-dark');
  await page.locator('.watch-modes').getByText('轮系透视').click();
  await shot('train');
  await page.locator('.watch-modes').getByText('透明整表').click();
  await shot('transparent');
  const still = await crop();
  await click('运行');
  await shot('transparent-running', 8);
  await click('暂停');
  assert(!still.equals(await crop()), 'movement must animate under the transparent dial');
  await click('背透机芯');
  await shot('transparent-back');
  await click('图层');
  await click('完整腕表');
  await drawer('dark');
  await page.keyboard.press('Escape');
  await click('Toggle studio theme');
  await shot('dial-light', 4);
  await click('表冠侧面');
  await shot('profile');
  await click('背透机芯');
  await shot('caseback');
  await drawer('light');
  await click('裸机芯');
  await shot('movement');
  await click('图层');
  await click('完整腕表');
  await shot('dial-return');
  await click('陀飞轮微距');
  await shot('tourbillon');
  for (const [phase, badge] of [['phase3', 'Full GLB'], ['phase2', 'Phase 1 CAD GLB']]) {
    omit.push('/assets/' + phase + '/');
    await page.reload({waitUntil: 'domcontentloaded'});
    await page.locator('.is-cad').filter({hasText: badge}).waitFor();
    console.log('Fallback OK:', badge);
  }
  omit.push('/assets/phase1/');
  await page.reload({waitUntil: 'domcontentloaded'});
  await page.getByText('Procedural MVP', {exact:true}).waitFor();
  console.log('Fallback OK: procedural only after all assets fail');
  assert.deepEqual(errors, []);
} finally {
  await browser?.close();

}
