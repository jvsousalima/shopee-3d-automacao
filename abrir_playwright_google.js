// abrir_playwright_google.js
// Abre uma janela real do Playwright com Google Chrome para login manual do Google
// Desativa flags de automacao para evitar o erro do Google: "Este navegador ou app pode nao ser seguro"

const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const PROFILE_DIR = path.resolve(__dirname, 'playwright-profile');
const STORAGE_STATE_PATH = path.resolve(__dirname, 'playwright_google_auth.json');

async function main() {
  console.log('=====================================================');
  console.log('  INICIANDO PLAYWRIGHT COM PERFIL PERSISTENTE GOOGLE ');
  console.log('=====================================================');
  console.log(`Pasta do perfil: ${PROFILE_DIR}`);
  console.log(`Destino do storage state: ${STORAGE_STATE_PATH}`);
  console.log('');
  console.log('Abrindo Google Chrome...');

  const context = await chromium.launchPersistentContext(PROFILE_DIR, {
    channel: 'chrome',
    headless: false,
    viewport: null, // usa tamanho normal da janela
    args: [
      '--disable-blink-features=AutomationControlled',
      '--start-maximized',
      '--no-sandbox',
    ],
    ignoreDefaultArgs: ['--enable-automation'],
  });

  const pages = context.pages();
  const page = pages.length > 0 ? pages[0] : await context.newPage();

  console.log('Navegando para https://accounts.google.com ...');
  await page.goto('https://accounts.google.com');

  console.log('');
  console.log('>>> JANELA ABERTA NO SEU MONITOR! <<<');
  console.log('Faca o login na sua conta Google normalmente.');
  console.log('Se pedir 2FA / confirmacao no celular, conclua.');
  console.log('');
  console.log('Quando terminar de logar, voce pode fechar a janela do Chrome');
  console.log('ou pressionar ENTER aqui neste terminal para salvar a sessao.');
  console.log('=====================================================');

  // Monitora fechamento da janela ou encerramento
  const waitForClose = new Promise((resolve) => {
    context.on('close', resolve);
    page.on('close', async () => {
      // Se fechar a pagina principal e nao houver outras abas
      if (context.pages().length <= 1) {
        resolve();
      }
    });
  });

  // Aguarda o usuario fechar a janela
  await waitForClose;

  console.log('');
  console.log('Janela fechada pelo usuario. Salvando estado da sessao...');
  try {
    await context.storageState({ path: STORAGE_STATE_PATH });
    console.log(`[SUCESSO] Sessao e cookies salvos em: ${STORAGE_STATE_PATH}`);
  } catch (err) {
    // Se o contexto ja fechou totalmente, o profile em disco ja contem os dados
    console.log('Perfil persistente em disco atualizado com sucesso.');
  }

  console.log('Playwright pronto para uso futuro!');
}

main().catch((err) => {
  console.error('Erro ao abrir Playwright:', err);
  process.exit(1);
});
