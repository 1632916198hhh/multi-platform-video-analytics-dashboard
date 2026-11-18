// Read the logged-in creator's complete content-management list, page by page.
const fs = await import('node:fs/promises');
const RAW = ROOT + 'data/raw/douyin/';
await fs.mkdir(RAW, {recursive:true});
const task = await taskSpace("multi-platform video data");
const page = task.page('p1');
await page.cdp('Network.enable', {});
await page.events();
try { await page.goto('https://creator.douyin.com/creator-micro/content/manage'); }
catch(e) { if (!String(e.message).includes('navigation committed')) throw e; }
await page.waitForTimeout(5000);
const byId = new Map();
let total = null, hasMore = true, maxWaits = 0;
async function collect() {
  const events = (await page.events()).filter(e => e.method === 'Network.responseReceived' && e.params.response.url.includes('/janus/douyin/creator/pc/work_list'));
  for (const e of events) {
    const url = new URL(e.params.response.url);
    if (Number(url.searchParams.get('count')) === 1) continue;
    let body;
    try { body = (await page.cdp('Network.getResponseBody', {requestId:e.params.requestId})).body; }
    catch { continue; }
    // Preserve 64-bit platform IDs before JSON.parse can round them.
    const data = JSON.parse(body.replace(/("(?:id|user_id)"\s*:\s*)(\d{16,})(?=\s*[,}])/g, '$1"$2"'));
    if (data.status_code !== 0 || !Array.isArray(data.items)) throw new Error('抖音作品列表返回异常');
    if (Number.isFinite(data.total)) total = data.total;
    for (const item of data.items) byId.set(String(item.id), item);
    hasMore = !!data.has_more;
  }
}
await collect();
if (total === null) throw new Error('未读取到抖音作品列表，请确认已登录创作者中心');
while (hasMore && byId.size < total) {
  const before = byId.size;
  await page.mouse.wheel(0, 4000);
  await page.waitForTimeout(2500);
  await collect();
  maxWaits = byId.size === before ? maxWaits + 1 : 0;
  if (maxWaits >= 5) throw new Error(`抖音翻页未完成：已读取 ${byId.size} / ${total} 条`);
}
if (byId.size !== total) throw new Error(`抖音数量未对齐：读取 ${byId.size} / 平台 ${total} 条`);
const items = [...byId.values()];
const fetchedAt = Date.now();
for (const item of items) {
  const m = item.metrics || {};
  const out = {fetchedAt, item_summarize:{item_list:[{statistics:{play_count:m.view_count, digg_count:m.like_count, comment_count:m.comment_count, collect_count:m.favorite_count, share_count:m.share_count}, summarize_data:{}}]}};
  await fs.writeFile(RAW + String(item.id) + '.json', JSON.stringify(out));
}
await fs.writeFile(RAW + '_list.json', JSON.stringify({fetchedAt, items, total}));
console.log(`抖音作品数量已核对：${items.length} / ${total}`);
