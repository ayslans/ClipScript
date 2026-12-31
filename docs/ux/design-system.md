# Design system

**Artefato:** [ClipScript no Claude Artifacts](https://claude.ai/artifact/8mjYzyt2P3wCi8CJHdpMrF), privado do dono.

Os valores vêm do código do ClipScript, e cada um cita o arquivo de origem a partir da raiz do repositório. O visual da página e o visual dos vídeos gerados são separados. Falhas encontradas estão em [Pendências](#pendências).

## Princípios

São uma leitura do código, sem registro formal da equipe (hipótese a validar).

- **Uma ação principal por vez.** A página abre com um campo e um botão (`frontend/src/app/page.tsx`).
- **A voz é a identidade.** A partitura da voz ocupa o alto da página (`frontend/src/components/voice-score.tsx`).
- **Andamento sempre visível.** Cada etapa tem uma frase simples (`frontend/src/components/job-detail.tsx`).
- **Custo dito na hora da ação.** O texto de ajuda e a nova tentativa citam os créditos da OpenAI.
- **Cor nunca sozinha.** Cada situação tem cor, ícone e palavra (`frontend/src/components/job-list.tsx`).

## Cores

### Tokens da página

Origem: `frontend/src/app/globals.css`. Há só o tema claro.

| Token | Valor | Uso | Contraste principal |
|---|---|---|---|
| `--background` | `#dce6f5` | Fundo da página | Base dos cálculos |
| `--foreground` | `#16213e` | Texto principal; fundo do player | 12,63:1 sobre `--background` |
| `--card` | `#f7faff` | Painel, item selecionado e campo do link | 1,20:1 sobre `--background`, só superfície |
| `--card-foreground` | `#16213e` | Texto sobre `--card`; sem uso direto | 15,19:1 sobre `--card` |
| `--popover` | `#f7faff` | Sem uso nas telas | Mesmo valor de `--card` |
| `--popover-foreground` | `#16213e` | Sem uso nas telas | 15,19:1 sobre `--popover` |
| `--primary` | `#b01e52` | Botão principal, selo Criando, barra de etapas | 6,66:1 com `--primary-foreground` |
| `--primary-foreground` | `#ffffff` | Texto sobre `--primary` | 6,66:1 |
| `--secondary` | `#c5d4ec` | Selo Na fila | 10,60:1 com `--secondary-foreground` |
| `--secondary-foreground` | `#16213e` | Texto sobre `--secondary` | 10,60:1 |
| `--muted` | `#cddaef` | Fundo dos botões discretos com o cursor em cima; sem uso nas telas | 11,26:1 com `--foreground` |
| `--muted-foreground` | `#44547a` | Texto de apoio, datas e texto de exemplo do campo | 5,97:1 sobre `--background` |
| `--accent` | `#fbe3b0` | Fundo dos avisos | 12,65:1 com `--foreground` |
| `--accent-foreground` | `#16213e` | Texto sobre `--accent`; sem uso direto | 12,65:1 |
| `--success` | `#17694f` | Selo Pronto | 6,62:1 com branco |
| `--destructive` | `#a3191f` | Erros, selo Falhou, borda do campo inválido | 6,14:1 sobre `--background` |
| `--border` | `#b3c4e2` | Borda padrão, decorativa | 1,40:1 sobre `--background` |
| `--input` | `#7d90b8` | Borda do campo | 3,06:1 sobre `--card` |
| `--ring` | `#2f4b9a` | Foco do teclado | 6,43:1 sobre `--background` |

### Contrastes calculados

Método: razão de contraste da WCAG 2.x, com a opacidade já composta sobre o fundo. Critérios: 1.4.3 (texto comum, 4,5:1; texto grande, 3:1) e 1.4.11 (controles e gráficos, 3:1).

| Par | Onde aparece | Razão | Critério | Resultado |
|---|---|---|---|---|
| `--foreground` em `--background` | Título e lista | 12,63:1 | 1.4.3 | Passa |
| `--foreground` em `--card` | Painel e campo | 15,19:1 | 1.4.3 | Passa |
| `--foreground` em `--accent` | Avisos | 12,65:1 | 1.4.3 | Passa |
| `--foreground` em `--card` a 50% | Item da lista com o cursor em cima | 13,87:1 | 1.4.3 | Passa |
| `--muted-foreground` em `--background` | Ajuda, datas, legenda da partitura | 5,97:1 | 1.4.3 | Passa |
| `--muted-foreground` em `--card` | Texto de exemplo do campo, painel | 7,18:1 | 1.4.3 | Passa |
| `--muted-foreground` em `--card` a 50% | Data com o cursor em cima | 6,56:1 | 1.4.3 | Passa |
| `--destructive` em `--background` | Erro do formulário | 6,14:1 | 1.4.3 | Passa |
| `--destructive` em `--card` | Erro ao tentar de novo | 7,39:1 | 1.4.3 | Passa |
| Branco em `--primary` | Botão principal, selo Criando | 6,66:1 | 1.4.3 | Passa |
| Branco em `--primary` a 80%, sobre `--background` | Criar vídeo com o cursor em cima | 5,02:1 | 1.4.3 | Passa |
| Branco em `--primary` a 80%, sobre `--card` | Tentar de novo e Baixar vídeo com o cursor em cima | 4,74:1 | 1.4.3 | Passa |
| `--secondary-foreground` em `--secondary` | Selo Na fila | 10,60:1 | 1.4.3 | Passa |
| Branco em `--success` | Selo Pronto | 6,62:1 | 1.4.3 | Passa |
| Branco em `--destructive` | Selo Falhou | 7,73:1 | 1.4.3 | Passa |
| `--destructive` em `--destructive` a 20%, sobre `--background` | Botão `destructive` com o cursor em cima; sem uso nas telas | 4,36:1 | 1.4.3 | Não atinge |
| `--ring` em `--background` | Foco do item da lista; borda do campo e do botão em foco | 6,43:1 | 1.4.11 | Passa |
| `--ring` em `--card` | Foco no painel, borda | 7,74:1 | 1.4.11 | Passa |
| `--ring` a 50% em `--background` | Anel do campo e do botão Criar vídeo | 2,27:1 | 1.4.11 | Não atinge sozinho |
| `--ring` a 50% em `--card` | Anel dos botões do painel e contorno do link Exemplo | 2,41:1 | 1.4.11 | Não atinge sozinho |
| `--input` em `--card` | Borda do campo, lado de dentro | 3,06:1 | 1.4.11 | Passa |
| `--input` em `--background` | Borda do campo, lado de fora | 2,55:1 | 1.4.11 | Não atinge; o lado de dentro atende |
| `--destructive` em `--card` | Borda do campo inválido, lado de dentro | 7,39:1 | 1.4.11 | Passa |
| `--card` em `--background` | Item selecionado | 1,20:1 | 1.4.11 | Não atinge |
| `--accent` em `--background` | Limite do aviso | 1,00:1 | Sem exigência; o texto informa | Informativo |

### Cores da partitura da voz

Origem: `frontend/src/components/voice-score.tsx`. São constantes do gráfico, fora de `globals.css`. A luz da cena e a mistura com o fundo alteram a cor vista na tela.

| Constante | Valor | Uso | Contraste com `--background` |
|---|---|---|---|
| `LOW` | `#2f4b9a` | Nota mais grave; mesmo valor de `--ring` | 6,43:1 |
| `MID` | `#c2255c` | Nota média; difere de `--primary` | 4,49:1 |
| `HIGH` | `#f2a900` | Nota mais aguda | 1,60:1 |
| `UNPITCHED` | `#9fb0cc` | Palavra sem nota definida | 1,75:1 |
| `PAGE` | `#dce6f5` | Mistura nas palavras mais fracas; mesmo valor de `--background` | 1,00:1 |
| Linhas da pauta | `#8ea3cc` | Cinco linhas atrás das barras | 2,02:1 |

O gráfico fica oculto para leitores de tela. A legenda abaixo dele informa o número de palavras e a nota central.

## Tipografia

Família única: Bricolage Grotesque, carregada em `frontend/src/app/layout.tsx` com o subconjunto `latin` e ligada a `--font-sans` em `frontend/src/app/globals.css`. Os tamanhos são os padrões do Tailwind CSS 4.3.3, versão fixada em `frontend/package.json`.

| Papel | Tamanho / altura da linha | Peso | Origem |
|---|---|---|---|
| Título da página, a partir de 640 px | 3,75rem / 1,05 | 700 | `frontend/src/app/page.tsx` |
| Título da página, abaixo de 640 px | 2,25rem / 1,05 | 700 | `frontend/src/app/page.tsx` |
| Nome do produto | 1,125rem / 1,75rem | 700 | `frontend/src/app/page.tsx` |
| Situação do vídeo | 1,5rem / 2rem | 600 | `frontend/src/components/job-detail.tsx` |
| Seus vídeos e Roteiro | 1,25rem / 1,75rem | 600 | `frontend/src/components/job-list.tsx`, `frontend/src/components/job-detail.tsx` |
| Roteiro pronto | 1,125rem / 1,625 | 400 | `frontend/src/components/job-detail.tsx` |
| Rótulo do campo e botão Criar vídeo | 1rem / 1,5rem | 500 | `frontend/src/components/new-video-form.tsx` |
| Link do item da lista | 1rem / 1,5rem | 500 | `frontend/src/components/job-list.tsx` |
| Texto corrido | 1rem / 1,5rem | 400 | `frontend/src/components/job-detail.tsx` |
| Ajuda, datas, avisos e legenda | 0,875rem / 1,25rem | 400 | `frontend/src/components/new-video-form.tsx`, `frontend/src/components/job-list.tsx`, `frontend/src/components/voice-score.tsx` |
| Botões do painel e mensagens de erro | 0,875rem / 1,25rem | 500 | `frontend/src/components/ui/button.tsx`, `frontend/src/components/new-video-form.tsx` |
| Selo | 0,75rem / 1rem | 500 | `frontend/src/components/ui/badge.tsx` |
| Comando no aviso, em fonte monoespaçada do sistema | 0,875rem / 1,25rem | 600 | `frontend/src/components/new-video-form.tsx` |

O título tem espaçamento de -0,025em entre letras e até 18 caracteres por linha (`frontend/src/app/page.tsx`). O texto corrido do painel usa `max-w-prose`.

## Espaçamento e raios

### Espaçamento

Não há tokens próprios. O código usa a escala padrão do Tailwind CSS, de 0,25rem por passo.

| Medida | Valor | Origem |
|---|---|---|
| Largura máxima do conteúdo | 72rem | `frontend/src/app/page.tsx` |
| Largura máxima do formulário | 48rem | `frontend/src/app/page.tsx` |
| Margem lateral | 1,25rem; 2rem a partir de 640 px | `frontend/src/app/page.tsx` |
| Entre formulário e vídeos | 3,5rem | `frontend/src/app/page.tsx` |
| Entre lista e painel | 2,5rem | `frontend/src/components/studio.tsx` |
| Colunas a partir de 1024 px | Lista de até 22rem e painel no restante | `frontend/src/components/studio.tsx` |
| Respiro do painel | 1,25rem; 2rem a partir de 640 px | `frontend/src/components/job-detail.tsx` |
| Colunas do vídeo pronto, a partir de 768 px | Player de até 18rem e roteiro no restante | `frontend/src/components/job-detail.tsx` |
| Respiro do aviso | 0,75rem por 1rem | `frontend/src/components/job-list.tsx` |
| Altura da partitura | 13rem; 18rem a partir de 640 px | `frontend/src/components/voice-score.tsx` |

### Raios

Origem: `frontend/src/app/globals.css`. A base é `--radius`, de 0,75rem.

| Token | Cálculo | Valor | Uso |
|---|---|---|---|
| `--radius-sm` | base x 0,6 | 0,45rem | Sem uso nas telas |
| `--radius-md` | base x 0,8 | 0,6rem | Item da lista e avisos |
| `--radius-lg` | base | 0,75rem | Botões, campo e player |
| `--radius-xl` | base x 1,4 | 1,05rem | Painel do vídeo |
| `--radius-2xl` | base x 1,8 | 1,35rem | Sem uso nas telas |
| `--radius-3xl` | base x 2,2 | 1,65rem | Sem uso nas telas |
| `--radius-4xl` | base x 2,6 | 1,95rem | Selos |

A página não usa sombras nem degradês.

## Ícones

Biblioteca Phosphor, pelo pacote `@phosphor-icons/react` (`frontend/package.json`). Todos acompanham texto e ficam ocultos para leitores de tela.

| Ícone | Peso | Tamanho | Uso | Origem |
|---|---|---|---|---|
| `FilmSlateIcon` | `fill` | 20 px | Criar vídeo | `frontend/src/components/new-video-form.tsx` |
| `SpinnerGapIcon` | padrão | 20 px | Envio em andamento | `frontend/src/components/new-video-form.tsx` |
| `ArrowClockwiseIcon` | `bold` | 16 px | Tentar de novo | `frontend/src/components/job-detail.tsx` |
| `DownloadSimpleIcon` | `bold` | 16 px | Baixar vídeo | `frontend/src/components/job-detail.tsx` |
| `ClockIcon` | `bold` | 12 px | Na fila | `frontend/src/components/job-list.tsx` |
| `WaveformIcon` | `bold` | 12 px | Criando | `frontend/src/components/job-list.tsx` |
| `CheckCircleIcon` | `bold` | 12 px | Pronto | `frontend/src/components/job-list.tsx` |
| `WarningCircleIcon` | `bold` | 12 px | Falhou | `frontend/src/components/job-list.tsx` |

O repositório não tem logotipo. O produto aparece como o nome ClipScript em texto.

## Componentes

### Componentes de base

| Nome | Arquivo | Variações | Estados |
|---|---|---|---|
| Button | `frontend/src/components/ui/button.tsx` | `default`, `outline`, `secondary`, `ghost`, `destructive`, `link`; tamanhos `default` (32 px), `xs` (24 px), `sm` (28 px), `lg` (36 px) e quatro só com ícone (24 a 36 px) | Normal, cursor em cima, foco, pressionado (desce 1 px), desativado (50% de opacidade), inválido |
| Badge | `frontend/src/components/ui/badge.tsx` | `default`, `secondary`, `destructive`, `outline`, `ghost`, `link`; altura de 20 px | Normal, cursor em cima quando é link, foco, inválido |
| Input | `frontend/src/components/ui/input.tsx` | Uma; altura de 32 px | Normal, foco, inválido, desativado |
| Label | `frontend/src/components/ui/label.tsx` | Uma | Normal, desativado junto com o campo |

As telas usam só a variação `default` de Button e Badge. Badge recebe a cor da situação por classe. As alturas nas telas são maiores: 48 px no formulário, 44 px nas ações do painel e 24 px nos selos.

### Componentes de tela

| Nome | Arquivo | Conteúdo | Estados |
|---|---|---|---|
| VoiceScore | `frontend/src/components/voice-score.tsx` | Partitura da voz em 3D e legenda em texto | Com partitura, sem partitura; sem WebGL, resta a legenda |
| WeekScripts | `frontend/src/components/week-scripts.tsx` | Roteiros da semana, com caixa de seleção, texto, contador, botão e ajuda | Normal, escolha completa, roteiro com pendência, enviando, arquivo ou pasta indisponível |
| NewVideoForm | `frontend/src/components/new-video-form.tsx` | Rótulo, campo, botão, ajuda e aviso de voz ausente | Normal, enviando, erro, voz ausente (botão desativado) |
| Studio | `frontend/src/components/studio.tsx` | Lista e painel; mostra o vídeo escolhido ou o primeiro da lista | Com seleção, sem vídeos |
| JobList | `frontend/src/components/job-list.tsx` | Título, aviso de conexão e itens com link, data e selo | Vazia, com itens, sem conexão; item normal, com o cursor em cima, em foco e selecionado |
| JobDetail | `frontend/src/components/job-detail.tsx` | Link do exemplo e conteúdo conforme a situação | Na fila, criando, falhou, pronto |
| FolderStatus | `frontend/src/components/folder-status.tsx` | Nome e data do vídeo salvo na pasta | Salvo; falha, com o botão Salvar na pasta; ausente fora dos vídeos da semana |
| Providers | `frontend/src/components/providers.tsx` | Consulta de dados, sem elemento visual | Não se aplica |

O aviso em `--accent` se repete em `frontend/src/components/job-list.tsx`, `frontend/src/components/new-video-form.tsx` e `frontend/src/components/week-scripts.tsx`, sem componente próprio.

## Padrões de tela

| Situação | O que a tela mostra | Origem |
|---|---|---|
| Vazio, lista | "Nenhum vídeo ainda. Cole um link acima para criar o primeiro." | `frontend/src/components/job-list.tsx` |
| Vazio, partitura | "A partitura da sua voz aparece aqui quando o perfil estiver pronto." | `frontend/src/components/voice-score.tsx` |
| Carregando, envio | Indicador giratório e botão desativado; o texto Criar vídeo permanece | `frontend/src/components/new-video-form.tsx` |
| Carregando, vídeo na fila | "Na fila, aguardando o vídeo anterior" | `frontend/src/components/job-detail.tsx` |
| Carregando, vídeo em criação | Nome da etapa, barra e "Etapa N de 8" | `frontend/src/components/job-detail.tsx` |
| Carregando, lista e painel | Nenhuma indicação; ver Pendências | `frontend/src/components/job-list.tsx`, `frontend/src/components/job-detail.tsx` |
| Erro, link inválido | "Use um link do YouTube, Instagram ou TikTok, começando com https://" | `frontend/src/lib/api.ts` |
| Erro, sem servidor na lista | "Sem conexão com o servidor. Tentando de novo..." | `frontend/src/components/job-list.tsx` |
| Erro, sem servidor no envio | "Sem conexão com o servidor. Tente de novo em instantes." | `frontend/src/lib/api.ts` |
| Erro, vídeo | "O vídeo não foi criado", motivo, Tentar de novo, custo e roteiro já escrito, se houver | `frontend/src/components/job-detail.tsx` |
| Preparo, voz ausente | Aviso com o comando para criar o perfil | `frontend/src/components/new-video-form.tsx` |
| Sucesso | Selo Pronto, player 9:16, roteiro e Baixar vídeo | `frontend/src/components/job-detail.tsx` |

A lista é consultada a cada 2 s quando há vídeo ativo ou falha de conexão, e a cada 15 s nos demais casos (`frontend/src/hooks/queries.ts`).

## Acessibilidade

### O que o código já faz

- Idioma `pt-BR` declarado (`frontend/src/app/layout.tsx`).
- Rótulo ligado ao campo, ajuda ligada por `aria-describedby`, erro marcado por `aria-invalid` e lido em voz alta (`frontend/src/components/new-video-form.tsx`).
- Etapa atual em região `aria-live` e barra com nome acessível (`frontend/src/components/job-detail.tsx`).
- Falha de conexão anunciada com `role="alert"` e item selecionado com `aria-current` (`frontend/src/components/job-list.tsx`).
- Indicador giratório e partitura respeitam a preferência por menos movimento (`frontend/src/components/new-video-form.tsx`, `frontend/src/components/voice-score.tsx`).
- Situação informada por ícone, palavra e cor (`frontend/src/components/job-list.tsx`).

### Alvos de toque

Referências: 24 px (WCAG 2.2, critério 2.5.8, nível AA) e 44 px (critério 2.5.5, nível AAA).

| Alvo | Altura | Origem | Resultado |
|---|---|---|---|
| Campo do link e Criar vídeo | 48 px | `frontend/src/components/new-video-form.tsx` | Atende aos dois |
| Tentar de novo e Baixar vídeo | 44 px | `frontend/src/components/job-detail.tsx` | Atende aos dois |
| Item da lista | Cerca de 72 px, estimada pelas classes | `frontend/src/components/job-list.tsx` | Atende aos dois |
| Link Exemplo | 20 px, pela altura da linha | `frontend/src/components/job-detail.tsx` | Abaixo de 24 px; ver Pendências |

### Regras para telas novas

- Mantenha 4,5:1 em textos e 3:1 em bordas de controle, ícones e foco.
- Use `--ring` sólido no foco, como no item da lista.
- Mantenha 44 px ou mais nas ações.
- Dê a cada situação ícone e palavra.

## Voz e texto da interface

- Português do Brasil, frases curtas e tratamento por "você" e "sua".
- Botões começam pelo verbo: "Criar vídeo", "Tentar de novo", "Baixar vídeo".
- Etapas descrevem a ação em linguagem simples: "Ouvindo o exemplo", "Escrevendo o roteiro", "Narrando com a sua voz".
- Erros dizem o que houve ou como corrigir.
- O custo aparece junto da ação: "Cada vídeo usa créditos da sua conta da OpenAI."
- Maiúscula só no início da frase e em nomes próprios.

Exemplos em `frontend/src/components/job-detail.tsx` e `frontend/src/components/new-video-form.tsx`.

## Visual dos vídeos gerados

Há três fontes, conforme a entrada. Nenhuma usa os tokens da página.

### Entrada de áudio

Origem: `backend/app/agent/tools/scene_renderer.py`. O desenho é feito em Python, com valores fixos no código.

| Elemento | Valor |
|---|---|
| Quadro | 1080 x 1920 px, 30 quadros por segundo |
| Fundo | `#0F172A`, com manchas `#0C3F5C` e `#1E3A8A` desfocadas e em movimento lento |
| Texto | `#F8FAFC`, Inter Bold |
| Destaque | `#38BDF8`, no ícone e na palavra falada |
| Título | 104 px, reduzido até caber em duas linhas de 908 px |
| Legenda | 92 px, até quatro palavras por grupo, até duas linhas, base em 1420 px |
| Ícone | Font Awesome 4.7, 300 px, vocabulário de 20 nomes |
| Movimento da cena | Entrada de 0,4 s com suavização; saída de 0,3 s |

### Vídeos narrados: link e roteiros da semana

As cenas são desenhos SVG animados por código, no estilo da Vórtex AI. Origem: `backend/app/agent/drawings/`.

| Elemento | Valor |
|---|---|
| Quadro | 1080 x 1920 px, 30 quadros por segundo |
| Cenas | 12 desenhos, de 2,5 a 6 s, com título em duas linhas no alto; o último é sempre o convite |
| Cores | Roxo `#7C5CFF`, laranja `#FF6C37`, azul `#2F6BFF`, contorno `#14123A`, destaque `#FFD23F` |
| Trocas de cena | Deslize, círculo e mergulho, em rodízio |
| Legenda | `Inter` 900, até quatro palavras por grupo, contorno escuro e palavra falada sobre faixa laranja |

### Entrada de vídeo gravado

Origem: `backend/config/DESIGN.md`. O texto vai inteiro para a IA, que cria os gráficos. São orientações, e o resultado pode variar.

| Elemento | Valor |
|---|---|
| Quadro | Tamanho do vídeo de entrada |
| Placa atrás de todo texto | `#0F172A` com 85% de opacidade |
| Texto | `#F8FAFC`, Inter |
| Destaque | `#38BDF8` |
| Tamanhos em 1080 px de largura | Título 104 px, legenda 92 px em negrito, apoio 48 px |
| Margens mínimas do texto | 8% nas laterais, 12% no topo, 20% na base |
| Posição da legenda | Base da placa a 26% da altura, a partir da borda inferior |
| Movimento | Entradas e saídas entre 0,2 s e 0,5 s |

### Contrastes nos vídeos

| Par | Razão | Critério 1.4.3, texto grande (3:1) |
|---|---|---|
| Texto em `#0F172A` | 17,06:1 | Passa |
| Destaque em `#0F172A` | 8,33:1 | Passa |
| Texto em `#1E3A8A`, a mancha mais clara para o texto | 9,90:1 | Passa |
| Destaque em `#1E3A8A` | 4,84:1 | Passa |
| Texto na placa a 85% sobre branco, pior caso | 10,90:1 | Passa |
| Destaque na placa a 85% sobre branco, pior caso | 5,33:1 | Passa |

## Pendências

Nada foi alterado no código. As sugestões são hipóteses a validar com a equipe.

### Acessibilidade e estados

1. **Carregamento sem indicação.** Antes da primeira resposta, `frontend/src/components/job-list.tsx` mostra só o título, e `frontend/src/components/job-detail.tsx` não mostra nada. Se a consulta do painel falhar antes do primeiro dado, ele também fica ausente. Sugestão: texto curto de carregamento e aviso de erro no painel.
2. **Partitura com mensagem ambígua.** `frontend/src/components/voice-score.tsx` exibe "quando o perfil estiver pronto" também durante o carregamento e na falha de conexão. Sugestão: separar os três casos.
3. **"Etapa 0 de 8".** Quando o vídeo está em criação e a etapa ainda é nula ou desconhecida, `frontend/src/components/job-detail.tsx` calcula zero. O servidor grava essa condição por um instante em `backend/app/services/job_queue.py`. Sugestão: mostrar só "Começando" nesse caso.
4. **Foco oculto no campo inválido.** Em `frontend/src/components/ui/input.tsx`, os estilos de campo inválido vêm depois dos de foco no CSS gerado e definem a mesma borda e o mesmo anel. O campo inválido fica igual com ou sem foco, e resta o cursor de texto. O mesmo vale para `frontend/src/components/ui/button.tsx`. Sugestão: manter um sinal de foco próprio.
5. **Anel de foco a 50%.** Tem 2,27:1 sobre `--background` e 2,41:1 sobre `--card`. No campo e nos botões, a borda sólida em `--ring` compensa. No link Exemplo, o contorno usa só a cor a 50%, definida em `frontend/src/app/globals.css`. Sugestão: usar `--ring` sólido em todos.
6. **Item selecionado pouco visível.** O fundo `--card` tem 1,20:1 sobre `--background` em `frontend/src/components/job-list.tsx`. Leitores de tela recebem `aria-current`, mas falta outro sinal visual. Sugestão: borda, marca ou peso de texto.
7. **Borda do campo.** Passa por pouco do lado de dentro (3,06:1) e fica em 2,55:1 do lado de fora. Sugestão: escurecer `--input` em `frontend/src/app/globals.css`.
8. **Alvo de toque do link Exemplo.** Tem 20 px de altura em `frontend/src/components/job-detail.tsx`. Pode se enquadrar na exceção de espaçamento do critério 2.5.8, o que pede medição na tela. Os tamanhos `xs` e `sm` de `frontend/src/components/ui/button.tsx`, de 24 e 28 px, ficam abaixo de 44 px e não são usados nas telas.
9. **Avisos sem anúncio.** O erro de nova tentativa e as mudanças para Pronto ou Falhou não têm região `aria-live` própria em `frontend/src/components/job-detail.tsx`. Sugestão: anunciar essas mudanças.
10. **Botão `destructive` com o cursor em cima.** O texto fica em 4,36:1 sobre `--background` em `frontend/src/components/ui/button.tsx`. A variação ainda não é usada nas telas.

### Consistência

11. **Cores fixas na partitura.** `frontend/src/components/voice-score.tsx` repete `--ring` e `--background` como constantes e usa `MID` `#c2255c`, próximo de `--primary` `#b01e52`, mas diferente. Falta confirmar se a diferença é intencional. Sugestão: criar tokens próprios.
12. **Texto branco sem token.** Os selos Pronto e Falhou usam `text-white` em `frontend/src/components/job-list.tsx`. Não há token de texto para `--success` nem para `--destructive`.
13. **Biblioteca de ícones divergente.** `frontend/components.json` declara `lucide`, e o código usa Phosphor. Componentes novos gerados pelo shadcn podem trazer a biblioteca errada.
14. **Aviso repetido.** As mesmas classes estão em `frontend/src/components/job-list.tsx` e `frontend/src/components/new-video-form.tsx`. Sugestão: um componente único, se surgir um terceiro uso.
15. **Visual dos vídeos em dois lugares.** Cores e tamanhos se repetem em `backend/app/agent/tools/scene_renderer.py` e `backend/config/DESIGN.md`. Uma mudança pede ajuste nos dois.
16. **Logotipo ausente.** O repositório não tem marca gráfica nem ícone de aba.

### Referências antigas em textos do código

17. `frontend/src/components/job-detail.tsx` cita `automator-agent/agent_graph.py`. O arquivo atual é `backend/app/agent/graph.py`.
18. `frontend/src/lib/api.ts` cita `automator-agent/scripts/download_tools.py`. O arquivo atual é `backend/app/agent/tools/download.py`.
19. `backend/config/DESIGN.md` cita `scripts/python_render_tools.py`. O arquivo atual é `backend/app/agent/tools/scene_renderer.py`. Esse texto também vai para a IA.
