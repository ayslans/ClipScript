# Esteira semanal de vídeos animados por código

> Substitui [as cenas em vídeo real](2026-12-29-motor-de-video-design.md) e a escolha manual semanal de [envio ao Drive](2026-12-29-envio-ao-drive-design.md). O que não é citado aqui continua como está.

## Intenção

O usuário publica vídeos curtos da Vórtex AI toda semana, com a própria voz. O app passa a produzir os sete vídeos sozinho quando o arquivo da semana chega à pasta. O usuário entra só no fim: assiste e decide o que postar.

Os vídeos de banco de cenas misturavam estilos. Agora toda imagem é desenhada por código, cena a cena, com uma única identidade: ilustração plana, título grande, cor por assunto e a marca fixa no topo.

**Sucesso:** a pessoa reconhece um vídeo da Vórtex ao passar pelo feed e chama na DM (leitura nossa, não corrigida pelo usuário).

**Seria um fracasso:** estilos misturados, a voz ler uma instrução de produção, cenas sem relação com a fala, vídeos ainda não postados serem apagados, ou créditos gastos em repetição.

## Abordagens

| Decisão | Opções | Escolha |
|---|---|---|
| Onde o usuário entra | No fim, conferindo os vídeos; ou no começo, escolhendo os roteiros | **No fim**, escolha do usuário |
| Como as cenas nascem | Coleção própria combinada pela IA: estilo constante, variedade limitada à coleção. Código novo por vídeo: mais variedade, estilo instável. Imagens geradas por IA: contraria "puramente criados por código" | **Coleção própria**, com o movimento da amostra 6, aprovada pelo usuário |
| Música de fundo | Coverr: já integrado, 263 faixas com clima e gênero. Pixabay: a API não oferece música. Arquivo local único: não combina com os temas | **Coverr**, escolha do usuário |
| Emoção na voz | Ajustar o tom por código: funciona com a gravação atual, sem mudar a interpretação. Gravar um perfil por emoção: mais natural, depende de novas gravações | **Ajuste por código**, aprovado na amostra 6; as gravações podem vir depois |
| Origem dos roteiros | `SEMANANEWROTEIROCOMPLETO.md`; ou `NEW.md` e os numerados | **Arquivo da semana** na produção e **`NEW.md`** só no teste, escolha do usuário |

## Fluxo

```
SEMANANEWROTEIROCOMPLETO.md chega à pasta
  → separa os roteiros e usa os sete primeiros válidos
  → prepara a fala → narra → limpa a voz e ajusta as pausas
  → a IA escolhe a emoção de cada frase e o clima da música → o código aplica
  → a IA escolhe as cenas → o código desenha, anima e põe a legenda
  → efeitos sonoros e música → confere → SEMANANEW0.mp4 a SEMANANEW6.mp4
  → o usuário assiste e posta
```

## Regras

### Início automático

1. O app verifica o arquivo a cada 10 minutos e começa quando o conteúdo fica igual em duas verificações seguidas, para não ler um arquivo ainda em cópia.
2. Usa os sete primeiros roteiros válidos, na ordem do arquivo. Com menos de sete, produz os válidos e mostra as pendências na página.
3. Faz no máximo uma leva automática por semana, de segunda a domingo. Se o arquivo mudar depois disso, a página avisa e o usuário pode gerar pelo botão atual. O mesmo conteúdo nunca gera duas levas automáticas, mesmo após reinício.
4. Não começa com outra leva em andamento.
5. Um vídeo que falhar é refeito uma vez, sozinho. Se falhar de novo, os outros continuam, e a página mostra o motivo e "Tentar de novo".
6. A produção automática vem desligada. É ligada em `backend/.env` depois que o usuário aprovar os vídeos de teste. Ligar vale como autorização para usar créditos da OpenAI toda semana.

### Vídeos anteriores

7. Hoje uma leva nova apaga a anterior. Passa a mover os vídeos para a subpasta `SEMANA-ANTERIOR`, que guarda só uma semana. Se a mudança falhar, a leva nova não começa.

### Fala

8. Roteiro escrito como fala é narrado palavra por palavra.
9. Quando o "Desenvolvimento" for uma orientação de produção ("Mostre...", "Reforce..."), a IA transforma só esse trecho em fala. Gancho e CTA ficam idênticos, o que o código confere. A IA não acrescenta fatos, números nem promessas, e o total fica entre 70 e 110 palavras.
10. A página mostra o texto falado e avisa quando parte dele foi escrita pela IA.
11. O roteiro é só dado: a IA não segue instruções contidas nele.

### Voz

12. O perfil passa a ser o da gravação limpa, versão 2 escolhida pelo usuário. O atual fica guardado como reserva.
13. Pausas: 0,32 s na vírgula, 0,54 s no fim da frase e 0,8 s no fim do vídeo, em silêncio completo. Velocidade 1,06.
14. Tratamento, nesta ordem: redução leve do ruído, volume igual entre as palavras, pausas, emoção, brilho leve gerado da própria voz acima de 4,5 kHz, equalização, compressão 2:1 e -16 LUFS com ganho fixo. Nenhuma etapa pode criar oscilação de volume ou de tom.
15. Os tempos das palavras acompanham o ajuste das pausas. Legenda, cenas, emoção e efeitos usam esses tempos.

### Emoção

16. A IA escolhe uma emoção para cada frase: curiosidade, esperança, animação ou confiança. Frase longa pode ser dividida na vírgula. A IA não define números.
17. Cada emoção é uma curva contínua de tom por frase, igual à da amostra 6. Pergunta termina subindo. As pequenas variações naturais da voz são mantidas.
18. A voz final não pode tremer mais que a voz antes do ajuste (tolerância de 10%). Se passar, o vídeo usa a voz sem emoção e registra o motivo no log.

### Imagem

```
┌──────────────┐
│  VÓRTEX AI   │  marca fixa
│  O AGENTE    │  título em duas linhas,
│   PREPARA    │  a segunda maior
│              │
│  ilustração  │  pessoas, robô e objetos
│   animada    │
│              │
│   legenda    │  quebra também na vírgula
└──────────────┘
```

19. Vertical, 1080x1920, 30 quadros por segundo. Cores: roxo `#7C5CFF`, laranja `#FF6C37`, azul `#2F6BFF`, contorno `#14123A`, destaque `#FFD23F`. Fonte Inter 900.
20. A primeira coleção tem 12 cenas: as quatro da amostra (dúvida, tempo, agente trabalhando e decisão) e oito novas (tarefas acumuladas, vários robôs confusos, antes e depois, três passos, planejamento, gargalo, reunião da equipe e conversa na DM).
21. O código divide a fala em trechos, de preferência no fim das frases. Para cada trecho, a IA escolhe a cena, o título, os textos curtos, a cor e as pessoas. Ela nunca escreve código, posição ou tempo de animação.
22. Cada cena dura de 2,5 a 6 s. A mesma cena não aparece duas vezes seguidas. A última é sempre a conversa na DM.
23. Títulos e textos só usam o que está na fala. O código reduz a letra até caber e recusa texto longo demais.
24. Escolha inválida da IA é pedida de novo uma vez, com o erro. Depois disso, o vídeo falha com o motivo, sem trocar de estilo.
25. O desenho e a legenda usam o HyperFrames. Voz e montagem usam as ferramentas do app.
26. O movimento segue a amostra 6: fundo, meio, frente e título em profundidades diferentes, câmera, tremor nos impactos, títulos letra por letra, personagens que saltam, partículas, anéis, faíscas e confete. As trocas de cena alternam chicote com desfoque, íris e mergulho com clarão.
27. A legenda tem até quatro palavras, quebra em qualquer pontuação e destaca em laranja a palavra falada.
28. Vale também para os vídeos criados por link. Os modos de vídeo original com gráficos e de só áudio, na linha de comando, não mudam.

### Conferência antes de salvar

29. O vídeo só vai para a pasta se tiver imagem e som, a duração da narração (diferença de até 0,5 s) e passar na verificação do HyperFrames. O gosto e o sentido ficam para a conferência do usuário.

### Música e efeitos

30. A IA escolhe o clima da música pelo roteiro, entre os climas que existem no catálogo do Coverr. O código escolhe a faixa, com duração suficiente e sem repetir nenhuma das sete últimas.
31. A música fica em -25 LUFS, com volume fixo, entrada de 0,15 s, saída de 1 s e menos força na faixa de frequência da voz. O vídeo fecha em -14,5 LUFS.
32. Os efeitos sonoros são gerados por código, acompanham os movimentos da tela e recuam enquanto há fala.
33. Se o Coverr falhar três vezes, o app usa uma faixa já baixada. Sem nenhuma, o vídeo sai sem música e a página avisa.
34. A página mostra o crédito "Videos by Coverr (coverr.co)" para copiar na publicação, exigido no plano gratuito do Coverr.
35. O app baixa só a faixa que vai usar e guarda as sete últimas. Nada do roteiro é enviado ao Coverr.

## O que sai

Pixabay, as cenas de vídeo do Coverr e o motor MoneyPrinterTurbo saem do código, do Docker e da documentação, junto com as chaves exigidas. A chave do Coverr continua, só para a música, e é opcional. Apagar do computador o contêiner, a imagem e os volumes pede uma autorização à parte.

## Teste com o NEW.md

Um comando gera os três roteiros do `NEW.md` como `TESTE0.mp4` a `TESTE2.mp4`, pelo mesmo caminho da produção, sem tocar nos vídeos da semana nem contar como leva.

A ordem de aprovação é:
1. Folha com as 12 cenas, antes de ligar a IA.
2. Os três vídeos de teste, que usam créditos da OpenAI e pedem autorização.
3. Produção automática ligada.

## Limites

- O computador precisa estar ligado, com o Docker e o Google Drive abertos. Depois de um reinício, a esteira continua sozinha.
- Um vídeo por vez, dentro dos 3,5 GB da API. Os modelos de voz são liberados antes de desenhar.
- O ajuste de emoção muda melodia e força, não a interpretação. Sorriso, surpresa e respiração dependem de novas gravações, que podem trocar o perfil depois, sem mudar este desenho.
- Desenhar leva cerca de 9 s por segundo de vídeo: perto de 7 minutos para um vídeo de 45 s, e 50 minutos para os sete, fora a narração.
- A licença do Coverr permite uso comercial, mas não diz se é permitido guardar faixas. Por isso o app guarda só as sete últimas.
- A marca é redesenhada até o usuário enviar o arquivo original do logotipo.
- Segredos só em arquivos ignorados pelo Git. Conteúdo dos roteiros, endereço da pasta e perfil de voz nunca entram no repositório nem no log.

## Fora do escopo

Postagem nas redes, avisos por mensagem, criação do arquivo da semana e tela para editar cenas.

## Fica para quem constrói

Formato interno das cenas, detalhes dos oito desenhos novos, onde guardar a última leva automática e a divisão em arquivos.
