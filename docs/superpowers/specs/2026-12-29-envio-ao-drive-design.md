# Vídeo por link ou arquivo, enviado ao Google Drive

Substitui o desenho "Entrega do vídeo ao Muse", que não foi aprovado.

## Intenção

O usuário passa um link ou um arquivo de referência. O ClipScript cria um vídeo novo, com roteiro original e a voz do usuário, e o envia à pasta `CSPrompts` do Google Drive. A postagem fica fora da aplicação.

**Seria um fracasso:** pagar duas vezes pelo mesmo vídeo por causa de uma falha no envio, ou expor uma credencial do Google.

## Fora do escopo

- Agendar ou publicar em redes sociais, escrever legenda de postagem, Telegram e Muse.
- Vigiar a pasta ou ler o `NEW.md` sozinho.

## Abordagens

| Abordagem | Vantagem | Desvantagem |
|---|---|---|
| Google Drive para computador | Só copia um arquivo; nenhuma credencial | Exige instalar o programa; a página não sabe se o envio terminou |
| **API do Google (escolhida pelo usuário)** | Envio direto, com confirmação e link | Projeto no Google Cloud, credencial e mais código |

## Na página

```
Referência  ( Link | Arquivo )  [ https://...            ]  ( Criar vídeo )
            Vídeo, áudio ou texto (.md, .txt), até 200 MB

[ vídeo pronto ]   Enviado ao Drive em 29/12, 14h05   Abrir no Drive
                   Baixar vídeo
```

| Situação do envio | O que aparece |
|---|---|
| Enviando | "Enviando ao Drive" |
| Enviado | Data, hora e link "Abrir no Drive" |
| Falhou | Motivo e botão "Enviar de novo" |
| Drive não conectado | "Conecte o Google Drive" e o comando a executar |
| Vídeo anterior a esta função | Botão "Enviar ao Drive"; nada é enviado sozinho |

## Regras

1. Vídeo e áudio seguem o caminho atual: a fala é transcrita e serve de referência. Texto vai direto à escrita do roteiro.
2. Um arquivo gera um vídeo. Um `.md` com várias pautas precisa ser dividido, uma por arquivo.
3. O roteiro é sempre novo. O conteúdo da referência é dado, nunca instrução para a IA. Um texto pode trazer mensagem, público e CTA, que o roteiro aproveita sem copiar frases.
4. O servidor confere o tipo pela extensão e pelo conteúdo, limita vídeo e áudio a 200 MB e 10 minutos e texto a 20 mil caracteres. O nome original serve só para exibição.
5. O envio começa quando o vídeo fica pronto. Nome: `AAAA-MM-DD_<tema>_<id>.mp4`.
6. A situação do envio é separada da situação do vídeo. Falha no Drive nunca marca o vídeo como "Falhou" nem gera outro.
7. O identificador do arquivo no Drive é reservado antes do envio e guardado no job. Repetir o envio não cria cópias.
8. "Tentar de novo", em um vídeo por arquivo, reaproveita o arquivo já recebido.

## Acesso ao Google

- Permissão `drive.file`: o ClipScript só alcança o que ele criou ou o que o usuário escolheu. A permissão total ao Drive não é pedida.
- Conexão feita uma vez, por comando no terminal: ele mostra um endereço, o usuário entra na conta Google e escolhe a pasta `CSPrompts`.
- `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` ficam no `backend/.env`. O acesso obtido fica em `backend/credentials/`, fora do Git e da imagem Docker, e nunca aparece na página ou no log.
- No modo de teste do Google Cloud, o acesso expira em 7 dias. O passo a passo usa o modo "Em produção"; falta confirmar, na conta do usuário, o que o Google pede para isso.
- Acesso revogado ou expirado aparece como "Drive não conectado".

O README ganha o passo a passo do Google Cloud. Criar o projeto, copiar as chaves para o `.env` e autorizar o acesso são ações do usuário.

## A confirmar antes de programar o restante

A documentação do Google não diz se `drive.file` permite criar arquivos em uma pasta apenas escolhida pelo usuário. A primeira tarefa testa isso com um arquivo pequeno. Se não permitir, o ClipScript cria a própria pasta "ClipScript", e o usuário a arrasta para dentro de `CSPrompts`.

## Testes

Sem acesso à internet nem uso de créditos: validação dos arquivos, caminho do texto até o roteiro, envio com sucesso, falha, repetição sem cópia, acesso expirado e telas de cada situação. No fim, um envio real com um vídeo já pronto.

## Decisões minhas, para o usuário conferir

- Envio automático, sem clique.
- Limites de tamanho e um vídeo por arquivo.
- Permissão restrita `drive.file`, em vez de acesso total.
- A HU18, os RF68 a RF73 e a issue #27 passam a descrever o envio ao Drive, na mesma mudança.
