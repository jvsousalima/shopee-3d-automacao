# Próxima Execução e Plano de Ação — Loja Impacto 3d JP (`jv_sousa_jp`)

> **Status do lote diário:** **Adiado para mais tarde (NÃO cancelado).** Quando a automação for retomada, executar a criação dos **3 novos anúncios** + aplicar as correções nos **12 anúncios recentes** e otimizar a conta.

---

## 1. Como a automação vai funcionar daqui para frente

1. **Busca Multi-Site (não apenas MakerWorld):**
   - Fontes configuradas em `regras.json`:
     - MakerWorld (se passar sem bloqueio Cloudflare; caso bloqueie, priorizar os outros sites sem travar)
     - Printables (`trending` e `popular`)
     - Thingiverse (`popular`)
     - CrealityCloud (`pt-BR/model`)
     - Nexprint (`en/models`)
     - Cults3D (`only_free=true`)
     - Thangs (`trending`)
2. **Planilha Automática (`planilha_modelos.xlsx` e `planilha_modelos.csv`):**
   - Toda execução registra **todos** os modelos avaliados (publicados, rascunhos, preparados e descartados) via `planilha.py` (sincronizado automaticamente em `historico.py add` e via `planilha.py add` / `planilha.py sync`).
   - Colunas registradas: Data, Status, Site, Título Original, Título Shopee, Link, Peso (g), Tempo (h), Dimensões, Custo Filamento, Custo Total, Preço Shopee, Lucro Líquido, Margem (%), ID Shopee, Pasta e Anotações.
3. **Filtro e Publicação:**
   - Selecionar **3 modelos novos** fora de `historico.json`, compatíveis com `Bambu Lab A1` (`256×256×256 mm`), alta demanda no Brasil, viáveis no `calc_preco.py`, gerando imagens de estúdio/uso real + vídeo curto (quando possível) + atributos completos na Shopee.

---

## 2. Diagnóstico dos Anúncios Atuais (Por que estão com `0` impressões / visitas)

Auditoria feita na Central do Vendedor (`jv_sousa_jp` / loja `Impacto 3d JP`):

### Dados observados na conta
- **Produtos na loja:** `23` cadastrados (`20 Ativos`, `3 Inativos/Não publicados`, `0 Violações`, `0 Sob análise`).
- **Modo Férias:** Desligado (`Desligado`).
- **Desempenho da Conta:** `Excelente` (`0` pontos de penalidade, `1` avaliação de loja `5.0/5` em `17/08/2026`).
- **Histórico real:** Apenas **2 vendas anteriores** (`Porta-Chaves One Piece` com `182` impressões e `Porta Cápsulas Nespresso` com `165` impressões, ambos em R$ 34,90 e com vídeo/atributos).

### Causas reais para os 12 anúncios novos estarem zerados
1. **Janela de indexação + processamento noturno da Shopee:**
   - Os 12 anúncios foram publicados entre `10/11 23:00` e `11/11 02:07` (~24h atrás) e o painel está na janela de processamento (`00:00 às 10:00`). Anúncios novos de conta sem giro recente levam de **24h a 72h** para estabilizar indexação na busca.
2. **Preços 2× a 3× acima da concorrência na Shopee:**
   - A fórmula atual de `calc_preco.py` exige **50% de margem líquida sobre o preço final** (`1 - 20% comissão - 50% lucro = 30%`), multiplicando `(custo + R$ 4,00)` por **`3,33×`**, além de cobrar **`R$ 1,50/h`** de energia/desgaste (o custo real de energia da A1 é ~R$ 0,10/h + ~R$ 0,25/h desgaste = ~R$ 0,35/h).
   - Resultado: `Suporte Headset` a **R$ 77,90**, `Cobra Articulada` a **R$ 60,90**, `Suporte Celular Gatinho` a **R$ 51,90**, `Vaso Suculenta` a **R$ 43,90** — enquanto concorrentes na Shopee vendem os mesmos itens entre **R$ 19,90 e R$ 34,90**.
3. **Zero Promoções / Tag de Desconto (`% OFF`) / Cupons:**
   - Em `Central de Marketing > Desconto` e `Cupons`, não há **nenhuma promoção ou cupom ativo** (os únicos expiraram em julho e agosto/2026). Na vitrine da Shopee, anúncios sem tarja vermelha de desconto (`-25%` / `-30%`) perdem cliques drasticamente.
4. **Falta de Vídeo do Produto (`0/1`) e poucas fotos (`2` ou `3` de `9`):**
   - O `Porta Cápsulas Nespresso` (que vendeu e teve 165 impressões) **tinha vídeo de 10s**, `11/22` atributos preenchidos e preço de `R$ 34,90`.
   - Os 12 novos anúncios têm `0 vídeos`, apenas `2–3 imagens` e atributos incompletos (ex.: a `Cobra Víbora` está com apenas **`2/12` atributos**, sem `Material`, `Idade recomendada` etc., e aparece com **`-`** no diagnóstico em vez de `Aumento De Tráfego Para Novo Item`).
5. **Shopee Ads parado (saldo `R$ 0,00`) + Frete saindo de João Pessoa (PB) como CPF:**
   - Conta configurada em `Shopee Xpress CPF` / `Não-Turbo`. Para compradores do Sudeste/Sul, um frete de R$ 15–28 somado a um produto de R$ 52–78 inviabiliza o clique.
   - `Shopee Ads` está com aviso de **anúncios interrompidos por saldo zerado** (havia uma campanha `GMV Max` de loja e anúncio nas `30 Taças Copa do Mundo`).

---

## 3. Solução de Problemas (Ações para executar quando retomar)

1. **Corrigir atributos e diagnóstico dos 12 anúncios ativos:**
   - Preencher pelo menos `70%+` dos atributos (`Material: PLA`, `Origem: Brasil`, `Dimensões`, `Uso/Estilo`), principalmente na **Cobra Víbora (`58272786503`)** que está com `2/12`.
2. **Estratégia de Preço Ancorado + Promoção "Minha Promoção":**
   - Ajustar o preço base dos anúncios mais caros e aplicar promoção de **20% a 35% OFF** via `Central de Marketing > Desconto` (para aparecer a tarja vermelha de desconto na busca) + criar **Cupom da Loja** (ex.: R$ 3 OFF acima de R$ 40 / R$ 5 OFF acima de R$ 70).
   - Revisar `regras.json` (avaliar com o usuário baixar `custo_energia_desgaste_por_hora_brl` de `1.5` para `0.40` e aceitar `margem_liquida_alvo_pct` em `35%–40%` nos produtos de entrada para destravar vendas e avaliações).
3. **Adicionar Vídeo Curto (10s–15s) e Fotos de Medida/Cor:**
   - Gravar vídeos rápidos girando as peças impressas (ou vídeo demonstrando flexibilidade/uso) e subir nos anúncios principais para atingir o selo `Excelente` no Otimizador de Produtos.
   - Subir fotos específicas para cada variação (`Preto Fosco`, `Branco`, `Cinza`).
4. **Avaliar Remoção/Limpeza dos 3 Inativos:**
   - `Chaveiro Stray Kids e BTS` está inativo e envolve PI/marca sensível — manter desativado ou excluir para não gerar risco na conta.
   - Reativar ou corrigir `PORTA LATAS` e `BACIA LAVADORA` apenas se tiverem preço competitivo.
5. **Próximos Modelos (Foco em Kit e Ticket R$ 24,90–R$ 39,90):**
   - Priorizar **kits** (ex.: Kit 3 Vasos, Kit 4 Organizadores de Cabo, Kit Suportes) para diluir a taxa fixa de `R$ 4,00` da Shopee e entregar percepção de valor alto com custo baixo de PLA.
