# Vídeos automáticos, salvos na pasta do Google Drive

Substitui os desenhos "Entrega do vídeo ao Muse" e "Envio pela API do Google".

## Intenção

A cada hora, o ClipScript lê o `NEW.md` da pasta `CSPrompts`, cria um vídeo original da próxima pauta, com a voz do usuário, e o salva na mesma pasta. O Google Drive para computador leva o arquivo à nuvem. O usuário também pode passar um link ou um arquivo pela página.

**Seria um fracasso:** gastar créditos repetindo pautas, ou dar um vídeo como salvo quando ele não chegou à pasta.

## Fora do escopo

- API do Google, Telegram, Muse, agendamento ou publicação em redes sociais.
- Assistir ao vídeo do Instagram citado na pauta: o Instagram recusou a leitura no teste (HTTP 429). O texto da pauta é a referência.

## Abordagens

| Abordagem | Vantagem | Desvantagem |
|---|---|---|
| API do Google | Confirma o envio à nuvem | Projeto no Google Cloud, credencial e mais código |
| **Pasta do Google Drive para computador (escolhida pelo usuário)** | Só copia um arquivo; nenhuma credencial | Depende do programa aberto no Windows; a página confirma a cópia na pasta, não a chegada à nuvem |

## Regras

**Ciclo**
1. Um vídeo por hora, da próxima pauta do `NEW.md` ainda não usada (escolha do usuário). Sem pauta nova, nada é criado.
2. Pauta é cada bloco iniciado por `1)`, `2)`... O link identifica a pauta; sem link, vale o texto. Trocar curtidas ou datas não a torna nova.
3. O intervalo conta a partir do último vídeo automático e resiste a reinícios. Reiniciar nunca antecipa um vídeo.
4. Cada pauta tem uma tentativa automática. Se falhar, "Tentar de novo" fica com o usuário.
5. Vídeos pedidos pela página não esperam o ciclo.

**Pasta**
6. O vídeo pronto é copiado como `AAAA-MM-DD_<tema>_<id>.mp4`. Repetir a cópia substitui o arquivo, sem duplicar.
7. Pasta indisponível não muda a situação do vídeo: ele segue "Pronto", e a cópia é tentada de novo a cada minuto, sem custo.
8. Vídeos anteriores a esta função ganham o botão "Salvar na pasta"; nada é salvo sozinho.

**Referência por arquivo**
9. Vídeo e áudio são transcritos; texto (`.md`, `.txt`) vai direto ao roteiro. Um arquivo gera um vídeo.
10. Limites: 200 MB e 10 minutos, ou 20 mil caracteres. O servidor confere extensão e conteúdo.
11. A referência é dado, nunca instrução para a IA. O roteiro é sempre novo.

**Docker e acesso**
12. Dois contêineres: `web` (página) e `api` (API e geração dos vídeos). A API e a fila seguem no mesmo processo, pois só um vídeo cabe na memória por vez.
13. Eles voltam sozinhos quando a WSL inicia. A tarefa do Windows que já liga a WSL no login atende a isso.
14. Swagger e API exigem JWT. O usuário entra em `http://localhost:8000/login`; a página assina os próprios pedidos por dentro, sem tela de login.

## Riscos aceitos

- O computador precisa estar ligado, com o usuário conectado ao Windows e o Google Drive aberto.
- Quem edita o `NEW.md` decide o que será gerado com a voz e os créditos do usuário. A pasta aceitava edição por qualquer pessoa com o link: restringir esse acesso é condição para ligar o ciclo.

## Decisões minhas, para o usuário conferir

- O JWT protege também a API, não só a tela do Swagger.
- A página em `localhost:3000` segue sem login, acessível só neste computador.
- A HU18 passa a tratar da pasta; surgem HU19 (arquivo), HU20 (ciclo) e HU21 (acesso protegido).
