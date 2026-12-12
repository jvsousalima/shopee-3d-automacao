const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const userDataDir = path.join(__dirname, 'chrome-profile');
  const ctx = await chromium.launchPersistentContext(userDataDir, {
    channel: 'chrome',
    headless: false,
    viewport: { width: 1366, height: 860 },
    args: ['--disable-blink-features=AutomationControlled', '--no-sandbox'],
    ignoreDefaultArgs: ['--enable-automation'],
  });
  const page = ctx.pages()[0] || await ctx.newPage();

  const allItems = [];
  // Coleta paginas de Ativo(68)
  for (let pageNo = 1; pageNo <= 6; pageNo++) {
    const url = `https://seller.shopee.com.br/portal/product/list/live/all?page=${pageNo}&size=24`;
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(3500);
    if (page.url().includes('/account/signin')) {
      console.log('LOGIN_REQUIRED');
      await ctx.close();
      process.exit(2);
    }
    const items = await page.evaluate(() => {
      const rows = Array.from(document.querySelectorAll('.product-list-item, [class*="product-row"], tr, .eds-table__row, .product-card'));
      // Fallback via texto dos blocos contendo "ID do Item:"
      const bodyText = document.body.innerText;
      const cards = [];
      const allLinks = Array.from(document.querySelectorAll('a[href*="/portal/product/"]'));
      for (const a of allLinks) {
        const href = a.getAttribute('href') || '';
        const m = href.match(/\/portal\/product\/(\d+)/);
        if (!m) continue;
        const id = m[1];
        const container = a.closest('tr') || a.closest('[class*="row"]') || a.closest('[class*="item"]') || a.parentElement?.parentElement;
        const txt = (container ? container.innerText : a.innerText || '').trim();
        if (!cards.some(c => c.id === id)) {
          cards.push({ id, txt: txt.slice(0, 300) });
        }
      }
      return cards;
    });
    console.log(`Page ${pageNo}: found ${items.length} product links`);
    if (items.length === 0) break;
    let added = 0;
    for (const it of items) {
      if (!allItems.some(x => x.id === it.id)) {
        allItems.push({ ...it, list: 'active' });
        added++;
      }
    }
    if (added === 0) break;
  }

  // Inspeciona pagina de edicao do Pikachu (58222862980) para mapear seletores exatos do formulario
  await page.goto('https://seller.shopee.com.br/portal/product/58222862980', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(5000);

  const domMap = await page.evaluate(() => {
    const info = {};
    info.url = location.href;
    info.titleInput = Array.from(document.querySelectorAll('input')).filter(i => (i.value || '').includes('Pikachu')).map(i => ({
      placeholder: i.placeholder,
      cls: i.className,
      val: i.value,
      maxLen: i.maxLength
    }));
    info.fileInputs = Array.from(document.querySelectorAll('input[type="file"]')).map((f, idx) => ({
      idx,
      accept: f.accept,
      multiple: f.multiple,
      cls: f.className,
      parentText: (f.parentElement?.parentElement?.innerText || '').slice(0, 120)
    }));
    info.radios = Array.from(document.querySelectorAll('input[type="radio"]')).map((r, idx) => ({
      idx,
      name: r.name,
      value: r.value,
      checked: r.checked,
      label: (r.closest('label')?.innerText || '').trim()
    }));
    info.checkboxes = Array.from(document.querySelectorAll('input[type="checkbox"]')).map((c, idx) => ({
      idx,
      checked: c.checked,
      label: (c.closest('label')?.innerText || '').trim(),
      cls: c.closest('.two-tier-variation-item-without-gtin') ? 'variation-gtin' : (c.closest('[class*="gtin"]') ? 'gtin' : '')
    }));
    info.buttons = Array.from(document.querySelectorAll('button')).map(b => (b.innerText || '').trim()).filter(Boolean);
    info.attrRows = Array.from(document.querySelectorAll('[class*="attribute-item"], .attribute-row, [class*="spec"]')).slice(0, 30).map(el => (el.innerText || '').replace(/\s+/g, ' ').slice(0, 100));
    return info;
  });

  const outPath = path.join(__dirname, 'shopee_dom_map.json');
  fs.writeFileSync(outPath, JSON.stringify({ total_active_found: allItems.length, active_items: allItems, pikachu_dom: domMap }, null, 2), 'utf-8');
  console.log('SAVED_MAP:', outPath, 'Total active:', allItems.length);
  await ctx.close();
})();
