# Sete vídeos por semana, na pasta do Google Drive

Substitui os desenhos anteriores: entrega ao Muse, envio pela API do Google e ciclo de uma hora com o `NEW.md`.

## Intenção

Toda semana, o usuário coloca o `SEMANANEWROTEIROCOMPLETO.md` na pasta `CSPrompts`. A página mostra os roteiros separados, ele escolhe sete e clica em gerar. O ClipScript narra cada texto com a voz do usuário e salva `SEMANANEW0.mp4` a `SEMANANEW6.mp4` na mesma pasta. O Google Drive para computador leva os arquivos à nuvem.

**Seria um fracasso:** a voz falar algo diferente do que a página mostrou, ou a pasta misturar vídeos de semanas diferentes.

## Fora do escopo

- Geração automática por horário, leitura do `NEW.md`, API do Google, Telegram, Muse e publicação em redes sociais.
- Envio de arquivo pela página: a pasta cumpre esse papel. O vídeo a partir de link continua como está, só na página.

## Abordagens

| Abordagem | Vantagem | Desvantagem |
|---|---|---|
| Reescrever cada roteiro com a IA | Aceita anotações soltas | O texto final muda, e o usuário só o vê depois |
| **Narrar o texto como está (escolhida pelo usuário)** | O que a página mostra é o que a voz fala; menos créditos | O arquivo precisa trazer a fala pronta |

## Regras

**Roteiros**
1. Cada roteiro começa em uma linha `1) Título`, `2) Título`..., como no `NEW.md`. O arquivo real ainda não existe; o formato será conferido com ele antes de programar.
2. A página mostra o texto exato que será falado, já sem links, métricas, emojis, rótulos (Gancho, Desenvolvimento, CTA) e indicações entre colchetes, com números por extenso.
3. Roteiro sem fala, com mais de 300 palavras ou com número que não se sabe ler aparece com o motivo e não pode ser escolhido.
4. A página percebe sozinha quando o arquivo muda. Se ele mudar entre a escolha e o clique, nada é gerado, e a página avisa.

**Geração**
5. Exatamente sete escolhas; se houver menos de sete roteiros válidos, todos eles. A ordem da escolha define o número, de 0 a 6, e aparece na página.
6. Os vídeos são criados um por vez. Outra geração só começa quando a anterior terminar.
7. Um vídeo que falha não impede os demais. "Tentar de novo" refaz só ele, com o mesmo texto e número.
8. Ao reiniciar o computador, os que estavam na fila continuam; o que estava em criação fica como "Falhou".

**Pasta**
9. Ao clicar em gerar, os `SEMANANEW0.mp4` a `SEMANANEW6.mp4` da semana anterior saem da pasta. Assim, uma falha nunca deixa um vídeo antigo no lugar do novo. Eles continuam na página, com "Baixar vídeo".
10. Pasta indisponível não muda a situação do vídeo: ele segue "Pronto", com o botão "Salvar na pasta". A cópia também é tentada quando o próximo vídeo termina e quando o servidor inicia.
11. Só a geração mais recente grava na pasta.

**Docker e acesso**
12. Dois contêineres: `web` (página) e `api` (API e geração dos vídeos, no mesmo processo, pois só um vídeo cabe na memória por vez). Voltam sozinhos quando a WSL inicia; a tarefa do Windows que já liga a WSL no login atende a isso.
13. Swagger e API exigem JWT. O usuário entra em `http://localhost:8000/login`; a página assina os próprios pedidos por dentro.

## Riscos aceitos

- O computador precisa ficar ligado durante a geração, com o Google Drive aberto.
- Quem edita o arquivo na pasta altera o que a voz do usuário pode falar. A conferência na página reduz o risco; restringir a edição da pasta o elimina.

## Decisões minhas, para o usuário conferir

- Remover os vídeos anteriores da pasta no clique, e não um a um.
- A ordem da escolha define o número do arquivo.
- O envio de arquivo pela página sai do plano.
- O JWT protege também a API; a página segue sem login, acessível só neste computador.
