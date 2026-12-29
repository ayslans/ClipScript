# DESIGN.md

Guia visual inicial e neutro. Ajuste à sua marca: este texto vai inteiro para o LLM.
Vale para entradas com vídeo. O visual das entradas só de áudio fica em `scripts/python_render_tools.py`.

## Formato
- Use a largura e a altura do vídeo de entrada.

## Vídeo original
- O vídeo ocupa o quadro inteiro e permanece visível. Os gráficos ficam por cima.
- Não cubra o rosto de quem fala nem use fundo opaco de tela cheia.
- Coloque todo texto sobre uma placa com a cor de fundo da paleta e 85% de opacidade.

## Safe zones
- Mantenha todo texto a pelo menos 8% das laterais, 12% do topo e 20% da base.
- Legendas sempre na parte de baixo: centralizadas, com a base da placa a 26% da altura do quadro, contada a partir da borda inferior. Mantenha essa posição em todos os grupos, com uma ou duas linhas.

## Tipografia
- Família: Inter, com fallback sans-serif.
- Em 1080 px de largura: título 104 px, legenda 92 px em negrito, texto de apoio 48 px. Escale na mesma proporção.
- No máximo duas linhas por legenda.

## Paleta
- Fundo das placas: #0F172A
- Texto: #F8FAFC
- Destaque: #38BDF8
- Contraste mínimo entre texto e fundo: 4.5:1.

## Movimento
- Entradas e saídas entre 0,2 s e 0,5 s, com suavização.
- Destaque cada palavra da legenda no instante em que é falada.
