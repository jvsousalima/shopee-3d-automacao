#!/usr/bin/env node
/**
 * Atualiza anuncios na Shopee Seller Center (headless: false, chrome-profile)
 * aplicando SHOPEE_RULES.md:
 * - Titulo SEO e Descricao limpa
 * - Exclusao de imagens antigas + upload de 5-8 fotos 1:1 (shopee_ready_*.jpg)
 * - Upload de video.mp4
 * - Preenchimento de Especificacoes (Marca: Sem marca, Material, Origem, Garantia, Quantidade)
 * - Marcacao de "Item sem GTIN" em todas as linhas / variacoes
 * - Desativacao de Pre-encomenda (Sob encomenda: Nao)
 */

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

function parseArgs() {
  const args = process.argv.slice(2);
  const out = { ids: [], pilotos: false, todos: false, pularOk: false, limit: 0, start: 0 };
  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--ids' && args[i + 1]) {
      out.ids = args[++i].split(',').map(s => s.trim()).filter(Boolean);
    } else if (args[i] === '--pilotos') {
      out.pilotos = true;
    } else if (args[i] === '--todos') {
      out.todos = true;
    } else if (args[i] === '--pular-ok') {
      out.pularOk = true;
    } else if (args[i] === '--limit' && args[i + 1]) {
      out.limit = parseInt(args[++i], 10) || 0;
    } else if (args[i] === '--start' && args[i + 1]) {
      out.start = parseInt(args[++i], 10) || 0;
    }
  }
  return out;
}

const PILOTO_MAP = {
  '58222862980': 'anuncios/2026-11-12/pikachu-round-6-squid-game-3d',
  '58272891436': 'anuncios/2026-11-12/dummy-13-articulado-classico-3d',
  '58222862576': 'anuncios/2026-11-12/goku-kamehameha-dragon-ball-3d',
  '23595385967': 'anuncios/2026-11-12/kit-2-dragao-bebe-articulado-3d',
  '22099916327': 'anuncios/2026-11-10/yotei-ghost-suporte-ps5',
};

function loadLocalData(pastaRel) {
  if (!pastaRel) return null;
  const pastaAbs = path.resolve(__dirname, pastaRel);
  const jpath = path.join(pastaAbs, 'anuncio.json');
  if (!fs.existsSync(jpath)) return null;
  const data = JSON.parse(fs.readFileSync(jpath, 'utf-8'));
  const sh = data.shopee && typeof data.shopee === 'object' ? data.shopee : {};
  const titulo = sh.titulo || data.titulo || '';
  const descricao = sh.descricao || data.descricao || '';
  const readyImgs = fs.readdirSync(pastaAbs)
    .filter(f => /^shopee_ready_\d+\.jpg$/i.test(f))
    .sort()
    .map(f => path.join(pastaAbs, f));
  const videoPath = path.join(pastaAbs, 'video.mp4');
  return {
    pastaAbs,
    titulo,
    descricao,
    readyImgs,
    videoPath: fs.existsSync(videoPath) ? videoPath : null,
  };
}

function corrigirTituloFallback(t) {
  let res = (t || '').trim();
  res = res.replace(/^(Impress[aã]o\s*3D|PLA|PETG|3D)\s*[-•:]?\s*/i, '').trim();
  const m = res.match(/^(Kit\s+\d+\s+)(.+)$/i);
  if (m && m[2].length > 10 && !m[2].toLowerCase().includes('kit')) {
    res = `${m[2].trim()} ${m[1].trim()}`;
  }
  return res.slice(0, 115);
}

async function scrollFullPage(page) {
  for (let y = 0; y <= 6500; y += 750) {
    await page.evaluate(yy => window.scrollTo(0, yy), y);
    await page.waitForTimeout(250);
  }
}

async function selectDropdownOption(page, attrItemLocator, preferredWords) {
  try {
    const selectorBox = attrItemLocator.locator('.eds-selector, .eds-select, [class*="selector"]').first();
    if (await selectorBox.count() === 0) return false;
    const currentText = (await selectorBox.innerText().catch(() => '')).trim();
    if (currentText && !/^Selecione$/i.test(currentText)) {
      return true; // Ja preenchido
    }
    await selectorBox.scrollIntoViewIfNeeded();
    await selectorBox.click({ timeout: 3000 });
    await page.waitForTimeout(400);

    // Procura opcoes visiveis no popover/dropdown ativo
    const picked = await page.evaluate((words) => {
      const pops = Array.from(document.querySelectorAll('.eds-popper, .eds-select__options, .eds-dropdown, [role="listbox"]'))
        .filter(el => el.offsetParent !== null);
      if (!pops.length) return null;
      const pop = pops[pops.length - 1];
      const opts = Array.from(pop.querySelectorAll('.eds-option, li, [class*="option-item"]'))
        .filter(o => o.offsetParent !== null && !o.className.includes('disabled'));
      if (!opts.length) return null;

      let chosen = null;
      for (const w of words) {
        const wl = w.toLowerCase();
        chosen = opts.find(o => (o.innerText || '').toLowerCase().includes(wl));
        if (chosen) break;
      }
      if (!chosen) chosen = opts[0];
      const text = (chosen.innerText || '').trim();
      chosen.click();
      return text;
    }, preferredWords);

    await page.waitForTimeout(250);
    // Se for multi-select, verifica se ha botao Confirmar no popper e clica
    const confirmBtn = page.locator('.eds-popper:visible button:has-text("Confirm"), .eds-popper:visible button:has-text("OK")').first();
    if (await confirmBtn.count() > 0) {
      await confirmBtn.click().catch(() => {});
    } else {
      await page.keyboard.press('Escape').catch(() => {});
    }
    return Boolean(picked);
  } catch {
    await page.keyboard.press('Escape').catch(() => {});
    return false;
  }
}

async function fillAttributes(page) {
  const attrMap = [
    { label: 'Marca', words: ['Sem marca', 'Genérico'] },
    { label: 'País de Origem', words: ['Brasil'] },
    { label: 'Material', words: ['Plástico', 'PLA', 'Resina', 'PVC'] },
    { label: 'Tipo de Garantia', words: ['Sem garantia', 'Garantia do Vendedor'] },
    { label: 'Estilo', words: ['Moderno', 'Modern', 'Casual', 'Minimalista', 'Clássico', 'Classic'] },
    { label: 'Produto personalizado', words: ['Sim', 'Não'] },
    { label: 'Idade recomendada', words: ['14', '12', '8', 'Adulto', 'Todas'] },
    { label: 'Conjunto de Pacotes', words: ['Não', 'Sim'] },
    { label: 'Contém Bluetooth', words: ['Não'] },
  ];

  // Clica "Exibir mais" se existir para revelar mais campos
  const exibirMais = page.locator('button:has-text("Exibir mais"), span:has-text("Exibir mais")').first();
  if (await exibirMais.count() > 0 && await exibirMais.isVisible().catch(() => false)) {
    await exibirMais.click().catch(() => {});
    await page.waitForTimeout(500);
  }

  let filledCount = 0;
  for (const rule of attrMap) {
    const row = page.locator('.attribute-select-item').filter({ hasText: rule.label }).first();
    if (await row.count() === 0) continue;
    // Se for input numerico (ex: Quantidade) pula aqui
    const ok = await selectDropdownOption(page, row, rule.words);
    if (ok) filledCount++;
  }

  // Preenche "Quantidade da embalagem" se existir e estiver vazio
  const qtdRow = page.locator('.attribute-select-item').filter({ hasText: 'Quantidade da embalagem' }).first();
  if (await qtdRow.count() > 0) {
    const inp = qtdRow.locator('input').first();
    if (await inp.count() > 0) {
      const cur = await inp.inputValue().catch(() => '');
      if (!cur) {
        await inp.fill('1').catch(() => {});
        filledCount++;
      }
    }
  }
  return filledCount;
}

async function dismissVisibleModals(page, itemId, tag, result) {
  for (let m = 0; m < 5; m++) {
    const visibleModal = page.locator('.eds-modal__container:visible, .eds-modal__box:visible').last();
    if (await visibleModal.count() === 0) break;
    const modalText = (await visibleModal.innerText().catch(() => '')).slice(0, 200).replace(/\s+/g, ' ');
    console.log(`  [MODAL ${tag}#${m}]`, modalText);
    result.actions.push(`modal(${tag}):${modalText.slice(0, 60)}`);
    await page.screenshot({ path: path.join(__dirname, `debug_modal_${itemId}_${tag}_${m}.png`) }).catch(() => {});

    // Prioridade estrita por botao de confirmacao (nunca misturar Confirmar com Cancelar no mesmo selector!)
    const priorityLabels = [
      'No, Just Update',
      'Confirmar',
      'Confirm',
      'Salvar',
      'Save',
      'Aplicar',
      'OK',
      'Entendi',
      'Fechar',
      'Cancelar',
    ];
    let clickedBtn = false;
    for (const lbl of priorityLabels) {
      const btn = visibleModal.locator(`button:has-text("${lbl}")`).first();
      if (await btn.count() > 0 && await btn.isVisible().catch(() => false)) {
        await btn.click({ force: true }).catch(() => {});
        await page.waitForTimeout(800);
        clickedBtn = true;
        break;
      }
    }
    if (!clickedBtn) {
      const closeX = visibleModal.locator('.eds-modal__close, [class*="close"], button').last();
      if (await closeX.count() > 0) {
        await closeX.click({ force: true }).catch(() => {});
        await page.waitForTimeout(600);
      } else {
        await page.keyboard.press('Escape').catch(() => {});
        await page.waitForTimeout(500);
        break;
      }
    }
  }
}

async function processProduct(page, itemId, localInfo, result) {
  const url = `https://seller.shopee.com.br/portal/product/${itemId}`;
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(4000);
  await dismissVisibleModals(page, itemId, 'open', result);

  if (page.url().includes('/account/signin')) {
    throw new Error('Sessao expirada - login necessario');
  }

  // Espera o input do titulo aparecer
  const titleInput = page.locator('input[placeholder*="Nome da marca"]').first();
  await titleInput.waitFor({ state: 'visible', timeout: 20000 });

  // 1. Titulo SEO
  const currentTitle = await titleInput.inputValue();
  const targetTitle = (localInfo && localInfo.titulo) ? localInfo.titulo : corrigirTituloFallback(currentTitle);
  if (targetTitle && targetTitle !== currentTitle) {
    await titleInput.click();
    await titleInput.fill(targetTitle);
    result.actions.push(`titulo->${targetTitle.slice(0, 45)}`);
  }

  // 2. Fotos 1:1 (substitui somente se tivermos >=5 shopee_ready locais)
  if (localInfo && localInfo.readyImgs.length >= 5) {
    try {
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.waitForTimeout(400);
      // Encontra o bloco principal de imagens (o que contem "Imagens do Produto" / "Adicionar Imagem")
      const mainImgSection = page.locator('.edit-row, [class*="form-item"]').filter({ hasText: /Imagens do Produto|Foto de capa/i }).first();
      const delIcons = mainImgSection.locator('.shopee-image-manager__icon--delete');
      let existingCount = await delIcons.count();
      if (existingCount === 0) {
        // Fallback: pega todas exceto variation table
        const altDel = page.locator('.basic-info .shopee-image-manager__icon--delete, .product-edit-section:first-of-type .shopee-image-manager__icon--delete');
        existingCount = await altDel.count();
      }
      // Deleta imagens antigas da galeria principal (ate 9)
      for (let d = 0; d < 9; d++) {
        const countNow = await mainImgSection.locator('.shopee-image-manager__icon--delete').count();
        if (countNow === 0) break;
        await mainImgSection.locator('.shopee-image-manager__icon--delete').first().click({ force: true }).catch(() => {});
        await page.waitForTimeout(250);
      }
      const imgInput = page.locator('input[type="file"][accept*="image"][multiple]').first();
      if (await imgInput.count() > 0) {
        await imgInput.setInputFiles(localInfo.readyImgs);
        await page.waitForTimeout(4500);
        // Aguarda thumbnails subirem
        for (let w = 0; w < 12; w++) {
          const uploadedNow = await mainImgSection.locator('.shopee-image-manager__image').count();
          if (uploadedNow >= localInfo.readyImgs.length) break;
          await page.waitForTimeout(1000);
        }
        result.actions.push(`fotos=${localInfo.readyImgs.length}`);
      }
    } catch (e) {
      result.errors.push(`fotos_err:${e.message}`);
    }
  }

  // 3. Video MP4 (se faltar no anuncio ou substituivel e temos video local)
  if (localInfo && localInfo.videoPath) {
    try {
      const vidInput = page.locator('input[type="file"][accept*="video/mp4"]').first();
      if (await vidInput.count() > 0) {
        // Verifica se ja existe botao delete no bloco de video
        const vidSection = page.locator('.edit-row, [class*="form-item"]').filter({ hasText: /Vídeo do Produto/i }).first();
        const hasVideoAlready = (await vidSection.locator('.video-container, video').count()) > 0;
        if (!hasVideoAlready) {
          await vidInput.setInputFiles(localInfo.videoPath);
          await page.waitForTimeout(4500);
          await dismissVisibleModals(page, itemId, 'video', result);
          for (let w = 0; w < 25; w++) {
            const done = (await vidSection.locator('.video-container').count()) > 0;
            if (done) break;
            await page.waitForTimeout(1000);
          }
          await dismissVisibleModals(page, itemId, 'video_after', result);
          const confirmed = (await vidSection.locator('.video-container').count()) > 0;
          result.actions.push(confirmed ? 'video=uploaded_confirmed' : 'video=upload_timeout');
        } else {
          result.actions.push('video=already_ok');
        }
      }
    } catch (e) {
      result.errors.push(`video_err:${e.message}`);
    }
  }

  // 4. Descricao limpa
  if (localInfo && localInfo.descricao) {
    try {
      const editor = page.locator('.ql-editor').first();
      if (await editor.count() > 0) {
        await editor.scrollIntoViewIfNeeded();
        await editor.click();
        await page.keyboard.press('Control+A');
        await page.keyboard.press('Backspace');
        await editor.fill(localInfo.descricao).catch(async () => {
          await page.evaluate((txt) => {
            const ed = document.querySelector('.ql-editor');
            if (ed) {
              ed.innerText = txt;
              ed.dispatchEvent(new Event('input', { bubbles: true }));
            }
          }, localInfo.descricao);
        });
        result.actions.push('descricao=atualizada');
      }
    } catch (e) {
      result.errors.push(`desc_err:${e.message}`);
    }
  }

  // 5. Scroll completo para montar Especificacao, Lista de Variacoes e Envio
  await scrollFullPage(page);

  // 6. Preenche atributos (Material, Origem, Estilo, Garantia, etc.)
  const attrFilled = await fillAttributes(page);
  result.actions.push(`attrs_checked=${attrFilled}`);

  // 7. Marca TODAS as checkboxes "Item sem GTIN" e "Item Agrupado sem GTIN"
  const gtinChecked = await page.evaluate(() => {
    let clicked = 0;
    const labels = Array.from(document.querySelectorAll('label.eds-checkbox'));
    for (const lbl of labels) {
      const txt = (lbl.innerText || '').trim();
      if (/Item sem GTIN|Item Agrupado sem GTIN/i.test(txt)) {
        const inp = lbl.querySelector('input[type="checkbox"]');
        if (inp && !inp.checked) {
          lbl.click();
          clicked++;
        }
      }
    }
    return clicked;
  });
  result.actions.push(`gtin_sem=${gtinChecked}`);

  // 8. Desativa Pre-encomenda (Sob encomenda: Nao)
  const envioFix = await page.evaluate(() => {
    let changed = false;
    const radios = Array.from(document.querySelectorAll('input[type="radio"][value="false"]'));
    for (const r of radios) {
      const sec = (r.closest('.edit-row, [class*="form-item"], [class*="section"]')?.innerText || '').toLowerCase();
      if (sec.includes('sob encomenda') && !r.checked) {
        const lbl = r.closest('label') || r;
        lbl.click();
        changed = true;
      }
    }
    return changed;
  });
  if (envioFix) result.actions.push('sob_encomenda=Nao');

  // 9. Fecha qualquer modal residual e salva ("Atualizar")
  await dismissVisibleModals(page, itemId, 'pre_save', result);
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(500);
  const updateBtn = page.locator('button:has-text("Atualizar")').last();
  await updateBtn.click({ timeout: 10000 });
  await page.waitForTimeout(3000);

  // Caso abra modal de "Update and Nominate" / "No, Just Update"
  await dismissVisibleModals(page, itemId, 'post_save', result);
  await page.waitForTimeout(2000);

  // Checa se salvou ou se ha alerta de erro em vermelho
  const saveCheck = await page.evaluate(() => {
    const errs = Array.from(document.querySelectorAll('.eds-form-item__error, [class*="error-msg"], .error-tip'))
      .filter(el => el.offsetParent !== null)
      .map(el => (el.innerText || '').trim())
      .filter(Boolean);
    return { url: location.href, errs };
  });

  if (saveCheck.url.includes('/product/list') || saveCheck.errs.length === 0) {
    result.ok = true;
  } else {
    result.errors.push(...saveCheck.errs);
  }
  return result;
}

(async () => {
  const args = parseArgs();
  let targets = [];

  if (args.ids.length > 0) {
    const matchPath = path.join(__dirname, 'shopee_match_map.json');
    const matched = fs.existsSync(matchPath) ? JSON.parse(fs.readFileSync(matchPath, 'utf-8')).matched : [];
    for (const id of args.ids) {
      const m = matched.find(x => x.shopee_id === id);
      const pasta = m ? m.pasta : PILOTO_MAP[id];
      targets.push({ id, pasta });
    }
  } else if (args.pilotos) {
    for (const [id, pasta] of Object.entries(PILOTO_MAP)) {
      targets.push({ id, pasta });
    }
  } else if (args.todos) {
    const matchData = JSON.parse(fs.readFileSync(path.join(__dirname, 'shopee_match_map.json'), 'utf-8'));
    for (const m of matchData.matched) {
      targets.push({ id: m.shopee_id, pasta: m.pasta });
    }
    for (const u of (matchData.unmatched || [])) {
      targets.push({ id: u.shopee_id, pasta: null });
    }
  } else {
    console.error('Use --ids ID1,ID2 | --pilotos | --todos');
    process.exit(1);
  }

  const progFile = path.join(__dirname, 'otimizacao_progresso.json');
  let progMap = {};
  if (fs.existsSync(progFile)) {
    progMap = JSON.parse(fs.readFileSync(progFile, 'utf-8'));
  } else {
    const prevOut = path.join(__dirname, 'otimizacao_resultados.json');
    if (fs.existsSync(prevOut)) {
      const prev = JSON.parse(fs.readFileSync(prevOut, 'utf-8'));
      for (const r of (prev.results || [])) {
        if (r.ok) progMap[r.id] = r;
      }
      fs.writeFileSync(progFile, JSON.stringify(progMap, null, 2), 'utf-8');
    }
  }

  if (args.pularOk) {
    const before = targets.length;
    targets = targets.filter(t => !(progMap[t.id] && progMap[t.id].ok));
    console.log(`Pulando ${before - targets.length} ja concluidos; restam ${targets.length}.`);
  }

  if (args.start > 0) targets = targets.slice(args.start);
  if (args.limit > 0) targets = targets.slice(0, args.limit);

  console.log(`Processando ${targets.length} produtos...`);
  const ctx = await chromium.launchPersistentContext(path.join(__dirname, 'chrome-profile'), {
    channel: 'chrome',
    headless: false,
    viewport: { width: 1366, height: 860 },
    args: ['--disable-blink-features=AutomationControlled', '--no-sandbox'],
    ignoreDefaultArgs: ['--enable-automation'],
  });
  const page = ctx.pages()[0] || await ctx.newPage();

  const results = [];
  for (let i = 0; i < targets.length; i++) {
    const t = targets[i];
    const localInfo = loadLocalData(t.pasta);
    console.log(`[${i + 1}/${targets.length}] ID=${t.id} pasta=${t.pasta || 'SEM_PASTA'}`);
    const result = { id: t.id, ok: false, actions: [], errors: [] };
    try {
      await processProduct(page, t.id, localInfo, result);
      results.push(result);
      progMap[t.id] = result;
      fs.writeFileSync(progFile, JSON.stringify(progMap, null, 2), 'utf-8');
      console.log('  ->', JSON.stringify(result));
    } catch (e) {
      result.errors.push(e.message);
      results.push(result);
      progMap[t.id] = result;
      fs.writeFileSync(progFile, JSON.stringify(progMap, null, 2), 'utf-8');
      console.log('  -> ERRO:', JSON.stringify(result));
    }
  }

  const outFile = path.join(__dirname, 'otimizacao_resultados.json');
  fs.writeFileSync(outFile, JSON.stringify({ timestamp: new Date().toISOString(), results }, null, 2), 'utf-8');
  console.log('CONCLUIDO:', outFile);
  await ctx.close();
})();
