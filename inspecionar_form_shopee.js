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

  async function inspectOne(itemId) {
    await page.goto(`https://seller.shopee.com.br/portal/product/${itemId}`, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForTimeout(4500);
    // Scroll gradually to trigger all lazy-mounted sections
    for (let y = 0; y <= 6000; y += 700) {
      await page.evaluate(yy => window.scrollTo(0, yy), y);
      await page.waitForTimeout(350);
    }
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(500);

    return await page.evaluate(() => {
      // 1. Imagens atuais e botoes de deletar imagem
      const imgThumbs = Array.from(document.querySelectorAll('.image-item, [class*="image-box"], [class*="upload-image"], [class*="media-image"]')).map(el => ({
        cls: el.className,
        imgs: el.querySelectorAll('img').length,
        hasDel: Boolean(el.querySelector('[class*="delete"], [class*="remove"], [class*="trash"], .eds-icon'))
      })).slice(0, 12);

      // 2. Especificacao (atributos) - todos os labels
      const attrItems = Array.from(document.querySelectorAll('[class*="attribute-select-item"], [class*="attribute-item"], .product-edit-attribute-item')).map(el => {
        const lbl = (el.querySelector('[class*="label"], label, .title')?.innerText || '').trim();
        const val = (el.querySelector('input')?.value || el.querySelector('[class*="selector"], [class*="select"]')?.innerText || '').trim();
        return { lbl, val: val.slice(0, 60), hasInput: Boolean(el.querySelector('input')) };
      });

      // 3. Todos inputs/checkboxes/radios apos scroll completo
      const radios = Array.from(document.querySelectorAll('input[type="radio"]')).map((r, i) => ({
        i,
        name: r.name,
        val: r.value,
        checked: r.checked,
        label: (r.closest('label')?.innerText || '').trim(),
        section: (r.closest('[class*="section"], [class*="edit-row"], .eds-form-item')?.innerText || '').slice(0, 80).replace(/\s+/g, ' ')
      }));

      const checkboxes = Array.from(document.querySelectorAll('input[type="checkbox"]')).map((c, i) => ({
        i,
        checked: c.checked,
        label: (c.closest('label')?.innerText || '').trim(),
        parentCls: c.parentElement?.parentElement?.className || ''
      }));

      // 4. Textarea / Rich text description
      const ta = Array.from(document.querySelectorAll('textarea')).map(t => ({
        cls: t.className,
        len: t.value.length,
        head: t.value.slice(0, 80)
      }));
      const richDesc = Array.from(document.querySelectorAll('[contenteditable="true"]')).map(e => ({
        cls: e.className,
        len: (e.innerText || '').length,
        head: (e.innerText || '').slice(0, 80)
      }));

      // 5. Envio dias input
      const inputs = Array.from(document.querySelectorAll('input')).map(inp => ({
        type: inp.type,
        placeholder: inp.placeholder,
        val: inp.value,
        cls: inp.className.slice(0, 50)
      })).filter(x => x.type !== 'hidden');

      return { imgThumbs, attrCount: attrItems.length, attrSample: attrItems.slice(0, 26), radios, checkboxes, ta, richDesc, inputsCount: inputs.length, inputsSample: inputs.slice(0, 35) };
    });
  }

  const pikachu = await inspectOne('58222862980');
  const cortina = await inspectOne('58273052953');
  fs.writeFileSync(path.join(__dirname, 'shopee_form_detail.json'), JSON.stringify({ pikachu, cortina }, null, 2), 'utf-8');
  console.log('SAVED_DETAIL_JSON');
  await ctx.close();
})();
