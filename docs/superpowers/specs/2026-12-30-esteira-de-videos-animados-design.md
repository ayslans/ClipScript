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
| Como as cenas nascem | Coleção própria combinada pela IA: estilo constante, variedade limitada à coleção. Código novo por vídeo: mais variedade, estilo instável. Imagens geradas por IA: contraria "puramente criados por código" | **Coleção própria**, usada na amostra aprovada pelo usuário |
| Origem dos roteiros | `SEMANANEWROTEIROCOMPLETO.md`; ou `NEW.md` e os numerados | **Arquivo da semana** na produção e **`NEW.md`** só no teste, escolha do usuário |

## Fluxo

```
SEMANANEWROTEIROCOMPLETO.md chega à pasta
  → separa os roteiros e usa os sete primeiros válidos
  → prepara a fala → narra → ajusta pausas e som
  → a IA escolhe as cenas → o código desenha e anima
  → legenda e música → confere → SEMANANEW0.mp4 a SEMANANEW6.mp4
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
14. Tratamento: corte abaixo de 90 Hz, -4 dB em 280 Hz, +5 dB em 3,2 kHz, +5 dB acima de 7 kHz, redução de sibilância, compressão 2:1 e -16 LUFS.
15. Os tempos das palavras acompanham o ajuste das pausas. Legenda e cenas usam esses tempos.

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

16. Vertical, 1080x1920, 30 quadros por segundo. Cores: roxo `#7C5CFF`, laranja `#FF6C37`, azul `#2F6BFF`, contorno `#14123A`, destaque `#FFD23F`. Fonte Inter 900.
17. A primeira coleção tem 12 cenas: as quatro da amostra (dúvida, tempo, agente trabalhando e decisão) e oito novas (tarefas acumuladas, vários robôs confusos, antes e depois, três passos, planejamento, gargalo, reunião da equipe e conversa na DM).
18. O código divide a fala em trechos, de preferência no fim das frases. Para cada trecho, a IA escolhe a cena, o título, os textos curtos, a cor e as pessoas. Ela nunca escreve código, posição ou tempo de animação.
19. Cada cena dura de 2,5 a 6 s. A mesma cena não aparece duas vezes seguidas. A última é sempre a conversa na DM.
20. Títulos e textos só usam o que está na fala. O código reduz a letra até caber e recusa texto longo demais.
21. Escolha inválida da IA é pedida de novo uma vez, com o erro. Depois disso, o vídeo falha com o motivo, sem trocar de estilo.
22. O desenho usa o HyperFrames, e a legenda, a voz e a montagem usam as ferramentas atuais do app.
23. Vale também para os vídeos criados por link. Os modos de vídeo original com gráficos e de só áudio, na linha de comando, não mudam.

### Conferência antes de salvar

24. O vídeo só vai para a pasta se tiver imagem e som, a duração da narração (diferença de até 0,5 s) e passar na verificação do HyperFrames. O gosto e o sentido ficam para a conferência do usuário.

## O que sai

Pixabay, Coverr e o motor MoneyPrinterTurbo saem do código, do Docker e da documentação, junto com as chaves exigidas e o crédito do Coverr. Apagar do computador o contêiner, a imagem e os volumes pede uma autorização à parte.

## Teste com o NEW.md

Um comando gera os três roteiros do `NEW.md` como `TESTE0.mp4` a `TESTE2.mp4`, pelo mesmo caminho da produção, sem tocar nos vídeos da semana nem contar como leva.

A ordem de aprovação é:
1. Folha com as 12 cenas, antes de ligar a IA.
2. Os três vídeos de teste, que usam créditos da OpenAI e pedem autorização.
3. Produção automática ligada.

## Limites

- O computador precisa estar ligado, com o Docker e o Google Drive abertos. Depois de um reinício, a esteira continua sozinha.
- Um vídeo por vez, dentro dos 3,5 GB da API. Os modelos de voz são liberados antes de desenhar.
- Os ajustes de pausa não mudam a entonação. Uma nova gravação pode trocar o perfil depois, sem mudar este desenho.
- A marca é redesenhada até o usuário enviar o arquivo original do logotipo.
- Segredos só em arquivos ignorados pelo Git. Conteúdo dos roteiros, endereço da pasta e perfil de voz nunca entram no repositório nem no log.

## Fora do escopo

Postagem nas redes, avisos por mensagem, trilha e efeitos novos, criação do arquivo da semana e tela para editar cenas.

## Fica para quem constrói

Formato interno das cenas, detalhes dos oito desenhos novos, onde guardar a última leva automática e a divisão em arquivos.
