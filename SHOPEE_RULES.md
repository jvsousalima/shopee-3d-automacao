# SHOPEE_RULES.md — Regras Obrigatórias da Loja Impacto 3D JP

Este documento define o padrão técnico e de SEO obrigatório para criação, edição e auditoria de todos os anúncios da loja **Impacto 3D JP** (`jv_sousa_jp`) na Shopee Brasil.

---

## 1. Fórmula de Título SEO Shopee (Primeiras 40 Letras Críticas)
- **Estrutura obrigatória:**
  `[Produto / Tipo] + [Personagem / Modelo / Tema] + [Tamanho / Diferencial] + [Uso / Decoração / Presente]`
- **Regra das primeiras 40 letras:** Os primeiros 40 caracteres devem conter exatamente o que o comprador digita na barra de busca em português (sem códigos internos, SKU ou jargão técnico).
- **Proibido iniciar título com:**
  - `"Impressão 3D"` / `"Impressao 3D"`
  - `"PLA"` / `"PETG"`
  - `"3D"` isolado no início
  - Códigos internos ou SKU
  - Prefixos genéricos fracos antes do objeto (preferir `"Dragão Articulado Bebê Kit 2..."` em vez de `"Kit 2 Mini Dragões..."`, `"Suporte Controle PS5..."` em vez de `"Suporte 3D..."`).
- **Tamanho recomendado:** 65 a 110 caracteres (limite Shopee: 120), sem excesso de emojis ou palavras repetidas.

---

## 2. Mídia Obrigatória (Anti-Bloqueio do Otimizador Shopee)
- **Quantidade mínima:** **5 a 8 fotos** por anúncio + **1 vídeo curto (`video.mp4`)**.
  - Anúncios com `< 2` fotos entram automaticamente na fila *Imagem* de *"Para revisar os detalhes da Listagem"* e sofrem **`Tráfego Bloqueado Para Novo Item (90 Dias)`**.
  - Anúncios sem vídeo entram em *Falta de informações chave (`Enviar vídeo`)*.
- **Formato das fotos:**
  - Proporção exata **1:1 (`1080x1080 px` ou `1200x1200 px`)**, JPEG nítido de alta qualidade (`quality >= 92`).
  - **Proibido** bordas brancas (`#FFFFFF`) ao redor de fotos retangulares — a Shopee reprova como *"Imagem com tamanho inadequado ou bordas brancas"*.
  - **Capa (Foto 1):** fundo limpo, claro/neutro de estúdio ou cenário real nítido (`Garanta um fundo limpo`), sem texto em inglês ou marcas d'água, mostrando o produto inteiro centralizado (~75–85% do quadro).
  - **Fotos 2 a 5+:** escala real (na mão ou com medidas em cm), ângulos diferentes, detalhes de encaixe/articulação e variações de cor disponíveis.
- **Vídeo (`video.mp4`):**
  - Proporção `1080x1080`, duração entre **12s e 15s** (mínimo Shopee: 10s), `< 30 MB`.
  - Selo superior: **`IMPRESSAO 3D PREMIUM • PRONTA ENTREGA`** (nunca mencionar *"Sob Encomenda"*).

---

## 3. Categoria, Marca, Atributos e GTIN/EAN (DOM Shopee)
- **Marca (`* Marca`):** Sempre selecionar **`Sem marca`** (ou `"Genérico"` se indisponível na categoria).
- **Especificação (Atributos):** Preencher **100% dos campos obrigatórios e recomendados** da categoria (Material: `PLA / Plástico Biodegradável`, Origem: `Brasil`, Estilo, Personagem, Idade recomendada, Dimensões, Peso, Tipo de Garantia: `Sem garantia` ou `Garantia do Vendedor`, Quantidade/Conjunto de Pacotes) para maximizar a barra *Qualificado / Excelente*.
- **GTIN (EAN) — Dois layouts no formulário da Shopee:**
  1. **Produto sem variações:** marcar a checkbox **`Item sem GTIN`** no bloco de `GTIN (EAN)` logo abaixo de `* Categoria` (e, quando existir em *Informações adicionais do produto*, marcar também **`Item Agrupado sem GTIN`**).
  2. **Produto com variações (`Lista de Variações`):** percorrer **todas as linhas** da tabela de variações e marcar individualmente a checkbox **`Item sem GTIN`** dentro de `.two-tier-variation-item-without-gtin` na coluna `* GTIN (EAN)`.

---

## 4. Envio, Pronta Entrega e Frete (João Pessoa - PB)
- **Pré-encomenda DESATIVADA (`sob_encomenda: false`):**
  - Configurar **`Sob encomenda: Não`** e **`dias_preparo_envio: 2`** dias úteis (`Eu preciso de 2 dias para postar o pedido` — padrão Shopee para envio rápido).
  - **Proibido** marcar 3 dias ou mais em `Sob encomenda: Sim`, e proibido escrever *"produzido sob demanda"* na descrição ou vídeo.
- **Peso e dimensões da embalagem:** Informar o peso real da peça + caixa em kg (ex: `0.10` a `0.25 kg`) e dimensões reais compactas em cm para não inflar o cálculo do **Shopee Xpress CPF**.

---

## 5. Variações, Precificação e Âncora Promocional
- **Variações reais obrigatórias:** Sempre que o item tiver opção de cor ou tamanho, cadastrar variação oficial na aba *Informações de vendas* (ex.: `Preto Fosco`, `Branco`, `Dourado Silk`, `Vermelho`, `Cinza`) com estoque ativo (`>= 5` por variação) e foto vinculada quando disponível. **Proibido** escrever *"consulte cores no chat"*.
- **Precificação & Desconto Ativo:**
  - Calcular custos e preço mínimo em `calc_preco.py` preservando margem líquida saudável (`>= 35%`, meta competitiva alinhada à concorrência).
  - Manter **sempre ativa** campanha de **Desconto (25% a 30% OFF)** na *Central de Marketing > Desconto* com duração de **30 a 90 dias** (nunca campanhas de 1 hora), garantindo o selo vermelho `% OFF` na vitrine sem elevar artificialmente o preço cheio de itens já publicados (*evitando alerta Valor Errado*).

---

## 6. Template Padrão de Descrição (Impacto 3D JP)
1. **Gancho inicial (1–2 linhas):** benefício visual/uso prático do produto + compatibilidade (ex.: controle PS5 DualSense, mesa/setup gamer, decoração, fidget articulado).
2. **Destaques (`•` bullets):** altura/dimensões reais em cm, acabamento em Bambu Lab A1, envio rápido em até 2 dias úteis de João Pessoa - PB.
3. **Especificações técnicas:** Dimensões (cm), Peso aproximado (g), Material (`Polímero PLA biodegradável`), Conteúdo da embalagem (`1x` ou `Kit com X unidades`).
4. **Aviso transparente obrigatório:**
   - Produzido por impressão 3D (podem ocorrer sutis linhas características de camada).
   - **Não acompanha** controle, celular, planta, vela, cabos ou acessórios ilustrativos das fotos (quando aplicável).
   - Cuidados PLA: não expor diretamente ao sol forte ou calor acima de `55 °C`.
