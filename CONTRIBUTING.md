# Como contribuir com o ClipScript

Boas-vindas! O ClipScript transforma links, áudios e vídeos falados em português em vídeos prontos para publicar, com narração, legendas e gráficos. Ele atende dois perfis: o Criador de conteúdo, que pede vídeos pela página, e o Operador da instalação, que configura o ambiente e usa a linha de comando.

Toda ajuda é bem-vinda, do relato de um problema a uma funcionalidade nova.

## Conheça o projeto

- [README](README.md): o que o produto faz, pré-requisitos, instalação e uso.
- [Documentação de UX](docs/ux/README.md): perfis, histórias de usuário, requisitos e design system.
- [Guia técnico](CLAUDE.md): arquitetura, fluxo de dados, estilo de código e segurança.

Para preparar o ambiente, siga [Como começar](README.md#como-começar), no README. Os testes não exigem chave da OpenAI. A geração de um vídeo exige e consome créditos da sua conta.

## Aceite o acordo de contribuição

Antes da integração do seu primeiro pull request (PR), aceite um dos acordos:

- [ICLA](ICLA.md): para quem contribui em nome próprio.
- [CCLA](CCLA.md): para quem contribui em nome de uma empresa ou outra pessoa jurídica. Se a contribuição faz parte do seu emprego, o empregador aprova o ICLA ou aceita o CCLA.

O aceite é um comentário no próprio PR, com a frase indicada na seção "Como aceitar" de cada acordo. Ele é feito uma vez por versão do acordo e conferido por quem mantém o projeto.

Em resumo, você concede ao titular do projeto uma licença exclusiva sobre a contribuição e recebe de volta uma licença para continuar a usá-la. O titular se compromete a manter o projeto sob licença livre e aberta. Este resumo só apoia a leitura: vale o texto completo do acordo.

## Converse antes de mudanças maiores

- **Até 3 linhas**, como um erro de digitação: envie o PR direto.
- **Acima disso:** abra uma [issue](https://github.com/ayslans/ClipScript/issues) primeiro, para combinar a solução antes de escrevê-la.

## Tipos de contribuição

- **Código:** correções e melhorias. Bons pontos de partida são os itens em aberto de [Próximos passos](README.md#próximos-passos), como evitar palavras isoladas na segunda linha da legenda (RF27).
- **Documentação:** instruções de instalação, criação do perfil de voz, uso da linha de comando e documentos de UX.
- **Sugestão:** [abra uma issue de melhoria](https://github.com/ayslans/ClipScript/issues/new?labels=enhancement) e diga qual perfil ela atende. Exemplo: revisar o roteiro antes da narração (HU15).
- **Relato de problema:** [abra uma issue de problema](https://github.com/ayslans/ClipScript/issues/new?labels=bug) com a entrada usada (link, áudio ou vídeo), a etapa em que parou, a mensagem exibida, o sistema operacional e os passos para repetir.

Issues e PRs são públicos. Não inclua chaves, o arquivo `.env`, gravações ou perfis de voz, e revise os trechos de log antes de colar.

## Como a mudança se liga à documentação de UX

- Cite no PR a [história de usuário](docs/ux/historias-de-usuario.md) (HU) e o [requisito funcional](docs/ux/requisitos-funcionais.md) (RF) atendidos. Exemplo: "Atende HU05 e RF27".
- Mudou ou criou um comportamento? Atualize, no mesmo PR, a história, os [critérios de aceitação](docs/ux/classificacao-de-funcionalidades.md), o RF e a versão em [docs/ux/README.md](docs/ux/README.md).
- Tela nova ou alterada segue o [design system](docs/ux/design-system.md).

## Uso de IA

O uso de IA é aceito. Declare no PR a ferramenta e em que ela ajudou. Quem assina o PR revisa, testa e responde por todo o conteúdo.

## Passo a passo

1. Faça um fork do [repositório](https://github.com/ayslans/ClipScript) e clone a sua cópia:
   ```sh
   git clone https://github.com/<seu-usuario>/ClipScript.git
   cd ClipScript
   ```
2. Crie uma branch a partir da `main`:
   ```sh
   git checkout -b minha-melhoria
   ```
3. Faça a mudança conforme o [guia técnico](CLAUDE.md). Comportamento novo ou corrigido vem com teste.
4. Rode as checagens da parte alterada.

   Backend, com Docker e, para o Ruff, [uv](https://docs.astral.sh/uv/):
   ```sh
   docker build -t clipscript backend
   docker run --rm --entrypoint bash clipscript -c \
     '/opt/venv/bin/pip install -q --target /tmp/pt pytest && PYTHONPATH=/tmp/pt /opt/venv/bin/python -m pytest -q -p no:cacheprovider tests'
   uvx ruff check .
   ```
   O Ruff já aponta avisos no código atual. A sua mudança não deve acrescentar outros.

   Frontend, com Node.js 24:
   ```sh
   cd frontend
   npm ci
   npm test
   npm run lint
   npm run build
   ```
5. Faça commits pequenos, cada um com um só propósito, e envie a branch:
   ```sh
   git add <arquivos-alterados>
   git commit -m 'Descreve a melhoria'
   git push origin minha-melhoria
   ```
6. Abra o PR para a `main`, com o que mudou, a HU e o RF atendidos, os testes feitos e o uso de IA, se houver. No primeiro PR, comente o aceite do acordo.

## Conduta e ajuda

Ao participar, você concorda com o [Código de Conduta](CODE_OF_CONDUCT.md), que também indica o canal privado para relatos.

Para dúvidas, abra uma [issue](https://github.com/ayslans/ClipScript/issues) ou fale com [@ayslans](https://github.com/ayslans) no GitHub.
