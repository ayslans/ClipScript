# Cenas em vídeo real, com o MoneyPrinterTurbo como motor

> **Mudança posterior, prevalece sobre o texto abaixo:** o Pexels saiu. O ClipScript busca cada cena no Pixabay e, na falta, no Coverr, corta em 1080x1920 e entrega ao motor, que só monta. O motor aceita uma única fonte por vídeo e só usa vídeos verticais do Pixabay, por isso a busca saiu dele.

> **Substituído em 2026-12-30** por [vídeos animados por código](2026-12-30-esteira-de-videos-animados-design.md). O motor e os bancos de cenas saíram do projeto.

## Intenção

O usuário cria vídeos a partir de roteiros prontos. Hoje a tela é um fundo fixo com ícone e título, e a voz sai com reverb alto e volume baixo. Os vídeos passam a ter cenas reais, no estilo do MoneyPrinterTurbo (o "motor"), com a voz do usuário limpa e em volume adequado.

**Seria um fracasso:** a voz ou a legenda dizer algo diferente do roteiro, as cenas não terem relação com a fala, ou a máquina travar por falta de memória.

## Abordagens

| Abordagem | Vantagem | Desvantagem |
|---|---|---|
| **Motor em contêiner próprio (escolhida pelo usuário)** | Aproveita quase tudo, sem alterar o código dele; atualizar é trocar a versão | Mais um contêiner em uma WSL de 5 GB |
| Copiar as partes úteis para o ClipScript | Mais leve | Aproveita pouco; a manutenção passa a ser nossa |
| Usar o motor como aplicação principal | Todos os recursos à vista | Refaz a escolha semanal, a pasta do Drive e o login |

## O que o usuário vê

Nada muda no uso: escolhe os sete roteiros, clica em gerar e recebe `SEMANANEW0.mp4` a `SEMANANEW6.mp4` na pasta. Muda o vídeo:

```
┌──────────────┐
│              │
│  vídeo real  │  uma cena nova a cada 5 s, no máximo,
│  em tela     │  na ordem em que os assuntos são falados
│  cheia       │
│              │
│   legenda    │  a frase do roteiro, embaixo
│              │
└──────────────┘
```

O ícone e o título animados saem. A página mostra a etapa "Buscando e montando as cenas".

## Fluxo

1. O ClipScript narra o roteiro e confere a fala, como hoje.
2. A OpenAI escolhe os termos de busca em inglês, um por trecho de até 5 s, na ordem da fala.
3. O ClipScript envia ao motor o roteiro, os termos e a identificação do vídeo.
4. O motor pede a voz ao ClipScript, que entrega a narração já pronta. Assim ele não espera a geração da voz, que passaria do limite de 2 minutos dele.
5. O motor busca as cenas no Pexels, põe a legenda e monta o vídeo.
6. O ClipScript baixa o resultado, mistura a música própria, se houver, e salva na pasta. Depois apaga a cópia do motor.

## Regras

**Vídeo**
1. Vale para todo vídeo narrado com a voz do usuário: os da semana e os criados por link. Os outros modos da linha de comando ficam como estão.
2. Vertical, 1080x1920. A legenda usa o texto do roteiro, não o que foi reconhecido no áudio.
3. As músicas que acompanham o motor não são usadas: vêm do YouTube e podem ter restrição de direitos autorais.
4. Se o motor ou o Pexels falhar, o vídeo falha com o motivo na página, e "Tentar de novo" continua disponível. Não há troca silenciosa pelo visual antigo.

**Voz**

5. Sem reverb. Tratamento da amostra 4, escolhida pelo usuário: corte abaixo de 80 Hz, -2 dB em 300 Hz, +2 dB em 4 kHz, compressão leve (2,5:1) e volume em -16 LUFS.
6. Vale também para o vídeo original com gráficos, que hoje recebe o mesmo reverb.

**Segurança e custo**

7. O motor usa a imagem oficial `ghcr.io/harry0703/moneyprinterturbo:1.3.14`, com a versão fixa. O código dele não entra neste repositório.
8. O motor não abre porta no computador. Só a API do ClipScript fala com ele, com uma chave interna nos dois sentidos.
9. O motor não recebe a chave da OpenAI. Recebe só a do Pexels, criada pelo usuário e guardada em `backend/.env.motor`, fora do Git.
10. O Pexels recebe apenas os termos de busca, nunca o roteiro nem a voz.
11. Um vídeo por vez.

## Fora do escopo

Página do motor, outras vozes, outros bancos de vídeo, geração de cenas por IA paga, publicação em redes sociais e escolha manual de cenas.

## Riscos a medir antes do restante

- **Memória:** narração e motor somados podem passar dos 5 GB da WSL. A primeira tarefa sobe o motor e mede o pico com uma narração já pronta, sem gastar créditos. Se não couber, a API libera os modelos de voz antes da montagem.
- **Legenda:** o motor reconhece a fala com o Whisper `small` e a corrige pelo roteiro. A mesma tarefa confere o texto e os acentos. Se houver erro, a legenda passa a ser desenhada pelo ClipScript, que já tem o tempo de cada palavra.
- **Cenas:** termos abstratos trazem imagens genéricas. O resultado é avaliado pelo usuário no primeiro vídeo real.

## Decisões do construtor

- Os termos de busca são escolhidos no ClipScript, e não no motor, para a chave da OpenAI ficar em um só lugar.
- A voz é entregue pelo formato que o motor já aceita para serviços próprios, sem alterar o código dele.
- O desenho antigo das cenas permanece apenas para o áudio sem voz clonada, na linha de comando.
