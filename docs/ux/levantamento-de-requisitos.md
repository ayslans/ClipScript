# Levantamento de requisitos

Produto: ClipScript. Base: código, `README.md` e `CLAUDE.md` do repositório. O que essas fontes não confirmam leva "(hipótese a validar)".

## 1. Alinhamento inicial do produto

### Qual problema o produto resolve?
Transformar uma fala em vídeo pronto para publicar exige roteiro, narração, legendas e edição. O ClipScript reúne essas etapas em um único processo. O tempo gasto hoje nessas tarefas é a principal dor dos usuários (hipótese a validar).

### De que forma?
O produto funciona de quatro formas:

- **Roteiros da semana:** o usuário escolhe sete roteiros de um arquivo na sua pasta do Google Drive, e a voz clonada narra cada um, com cenas animadas, efeitos e música. Os vídeos voltam para a mesma pasta. Com a produção automática ligada, a semana começa sozinha quando o arquivo chega. Disponível na página.
- **Link de um vídeo de exemplo:** a IA escreve um roteiro original sobre o mesmo tema e a voz clonada do usuário faz a narração. Cenas animadas acompanham a fala. Disponível na página e na linha de comando.
- **Áudio:** a fala gravada vira um vídeo vertical de 1080x1920, com fundo em movimento, ícones, títulos e legendas. Disponível na linha de comando.
- **Vídeo:** a gravação recebe legendas e gráficos sobrepostos. Disponível na linha de comando.

### Quem são os usuários?
Pessoas que publicam vídeos curtos em português e quem instala e mantém o ClipScript no computador. As duas funções podem ser da mesma pessoa. A divisão em dois perfis é uma leitura do código (hipótese a validar).

### Quais objetivos de negócio existem?
O repositório é aberto, sob licença MIT, e não registra metas comerciais. Objetivos propostos (hipótese a validar):

- Reduzir o tempo entre a ideia e o vídeo pronto.
- Manter o custo por vídeo previsível, pois cada geração usa créditos da OpenAI.
- Atrair pessoas que usem e melhorem o projeto.

## 2. Visão do produto

Permitir que qualquer pessoa transforme um tema em vídeo curto com a própria voz, com poucos passos e controle sobre os seus dados.

| Público | Necessidades | Produto | Objetivos de negócio |
|---|---|---|---|
| Criador de conteúdo e Operador da instalação | Produzir vídeos com regularidade, manter a própria voz, conhecer o custo e o andamento (hipótese a validar) | Página local e linha de comando que geram MP4 com narração, legendas e gráficos | Menos tempo por vídeo, custo previsível e adesão ao projeto aberto (hipótese a validar) |

## 3. Perfis de usuário

### Perfil 1: Criador de conteúdo
- **Contexto de atuação:** publica vídeos curtos em português e usa a página local do ClipScript.
- **Objetivos e tarefas:** escolher os roteiros da semana, colar o link de um exemplo, acompanhar as etapas, assistir ao resultado, ler o roteiro e baixar o vídeo.
- **Dores e expectativas:** editar consome tempo; espera um vídeo original, com a sua voz e com o custo informado antes (hipótese a validar).
- **Conhecimento técnico e frequência de uso:** usa redes sociais e aplicações web com facilidade, sem hábito de usar terminal; produz vídeos toda semana (hipótese a validar).

### Perfil 2: Operador da instalação
- **Contexto de atuação:** instala o ClipScript com Docker, no Linux ou na WSL, e guarda as chaves de acesso.
- **Objetivos e tarefas:** configurar o ambiente, criar o perfil de voz, gerar vídeos pela linha de comando e ajustar o visual.
- **Dores e expectativas:** a configuração tem vários passos; espera mensagens claras, dados locais e controle do custo (hipótese a validar).
- **Conhecimento técnico e frequência de uso:** domina terminal, Docker e arquivos de configuração; usa mais na instalação e nos ajustes (hipótese a validar).

## 4. Segmentação dos públicos

| Perfil | Objetivo principal | Necessidades |
|---|---|---|
| Criador de conteúdo | Obter vídeos prontos para publicar a partir dos seus roteiros ou de um link | Poucos passos, andamento visível, motivo claro em caso de falha, custo conhecido |
| Operador da instalação | Manter o ClipScript funcionando e adaptado | Instalação documentada, voz protegida, linha de comando completa, visual ajustável |

## 5. Modelo conceitual

```mermaid
flowchart LR
    criador([Criador de conteúdo])
    operador([Operador da instalação])
    pagina[Página]
    cli[Linha de comando]
    voz[(Perfil de voz)]
    fila[Fila de vídeos]
    processo[Processo de geração]
    ia{{IA da OpenAI}}
    musica{{Coverr}}
    plataformas{{YouTube, Instagram e TikTok}}
    pasta[(Pasta do Google Drive)]
    video[/Vídeo MP4/]
    roteiro[/Roteiro/]

    criador -->|escolhe sete roteiros| pagina
    criador -->|cola o link| pagina
    pasta -->|fornece os roteiros da semana| pagina
    criador -->|acompanha e baixa| pagina
    operador -->|configura e executa| cli
    cli -->|cria| voz
    cli -->|inicia| processo
    pagina -->|envia pedidos| fila
    pagina -->|exibe a partitura| voz
    fila -->|aciona, um por vez| processo
    processo -->|baixa o áudio do exemplo| plataformas
    processo -->|pede roteiro, emoções e cenas| ia
    processo -->|busca a música| musica
    processo -->|narra com| voz
    processo -->|escreve| roteiro
    processo -->|gera| video
    video -->|é copiado, se for da semana| pasta
    pagina -->|mostra| video
    pagina -->|mostra| roteiro
```

## 6. Funcionalidades

| Funcionalidade | Histórias | Perfil |
|---|---|---|
| 1. Preparação do ambiente e da voz | HU01, HU02, HU03 | Operador da instalação (HU01, HU02), Criador de conteúdo (HU03) |
| 2. Criação de vídeo a partir de link | HU04, HU05 | Criador de conteúdo |
| 3. Acompanhamento dos vídeos | HU06, HU07, HU08 | Criador de conteúdo |
| 4. Resultado do vídeo | HU09, HU10 | Criador de conteúdo |
| 5. Geração pela linha de comando | HU11, HU12, HU13 | Operador da instalação |
| 6. Ajuste visual dos vídeos | HU14 | Operador da instalação |
| 7. Evolução da página | HU15, HU16, HU17 | Criador de conteúdo |
| 8. Vídeos da semana | HU18, HU19 | Criador de conteúdo |
| 9. Acesso à API | HU20 | Operador da instalação |
| 10. Cenas dos vídeos narrados | HU21, HU23 | Criador de conteúdo |
| 11. Produção automática | HU22 | Criador de conteúdo |

Títulos das histórias, usados em todos os documentos. A situação resume a história; as lacunas estão, por requisito, em [requisitos funcionais](requisitos-funcionais.md).

| Código | Título | Situação geral |
|---|---|---|
| HU01 | Instalar e configurar o ClipScript | Implementado, com sugestão de aviso sobre chave ou créditos (RF05) |
| HU02 | Criar o perfil de voz | Implementado, com sugestão de aviso sobre gravação sem fala (RF12) |
| HU03 | Ver a partitura da voz | Implementado |
| HU04 | Criar um vídeo a partir de um link | Implementado |
| HU05 | Receber um roteiro original narrado com a própria voz | Implementado, com melhoria de legenda prevista (RF27) |
| HU06 | Acompanhar as etapas do vídeo | Implementado |
| HU07 | Consultar a lista de vídeos | Implementado |
| HU08 | Tentar de novo um vídeo que falhou | Implementado, com sugestão de aviso sobre chave ou créditos (RF05) |
| HU09 | Assistir ao vídeo e ler o roteiro | Implementado, com sugestão de aviso sobre arquivo ausente (RF44) |
| HU10 | Baixar o vídeo | Implementado, com sugestão de aviso sobre arquivo ausente (RF44) |
| HU11 | Gerar um vídeo a partir de um áudio | Implementado, com melhorias de legenda, título e última cena previstas (RF27 a RF29) e sugestão de aviso (RF12) |
| HU12 | Adicionar legendas e gráficos a um vídeo gravado | Implementado, com sugestão de aviso sobre gravação sem fala (RF12) |
| HU13 | Narrar um exemplo pela linha de comando | Implementado |
| HU14 | Ajustar o visual dos vídeos | Implementado, com sugestão de aviso sobre o guia visual (RF59) |
| HU15 | Revisar o roteiro antes da narração | Sugestão (hipótese a validar) |
| HU16 | Excluir um vídeo da lista | Sugestão (hipótese a validar) |
| HU17 | Criar o perfil de voz pela página | Sugestão (hipótese a validar) |
| HU18 | Salvar os vídeos na pasta do Google Drive | Implementado |
| HU19 | Escolher e gerar os vídeos da semana | Implementado |
| HU20 | Acessar a API com segurança | Implementado |
| HU21 | Ver cenas animadas que acompanham a fala | Implementado |
| HU22 | Receber a semana pronta para conferir | Implementado no código, ainda sem prova com uma semana inteira |
| HU23 | Ouvir uma narração com emoção, efeitos e música | Implementado |

## 7. Requisitos não funcionais e restrições

- **Execução local:** a página e a API ficam acessíveis só no próprio computador (`docker-compose.yml`). A página abre sem login; a API e o Swagger exigem JWT (`backend/app/api/auth.py`).
- **Animação por código:** o ClipScript desenha e anima cada cena; a IA só escolhe entre opções prontas (`backend/app/agent/drawings/`).
- **Um vídeo por vez:** os demais pedidos da página aguardam na fila (`backend/app/services/job_queue.py`). A linha de comando não usa a fila.
- **Pasta do Google Drive:** a WSL monta a pasta do Windows, e o Google Drive precisa estar aberto. Só os arquivos `SEMANANEW0.mp4` a `SEMANANEW6.mp4`, também em `SEMANA-ANTERIOR`, e os testes `TESTE0.mp4` a `TESTE2.mp4` são gravados ou removidos nela.
- **Roteiros da semana:** até 300 palavras cada. A IA só escreve fala quando o Desenvolvimento é uma orientação de produção, e a página avisa.
- **Privacidade:** a transcrição e a clonagem ocorrem na máquina do usuário. O texto transcrito vai para a OpenAI e, em entradas de vídeo, também algumas imagens do resultado. O Coverr só fornece a música e não recebe nada do roteiro.
- **Voz:** o perfil é dado biométrico, fica fora do Git e só deve ser criado com o consentimento da própria pessoa.
- **Links:** apenas `https` do YouTube, Instagram e TikTok, vídeos públicos, de até 10 minutos e 200 MB (`backend/app/agent/tools/download.py`).
- **Direitos:** do exemplo só o tema é aproveitado. Imagem e som não entram no resultado.
- **Custo:** cada geração usa créditos da conta da OpenAI do usuário a partir da escrita do roteiro ou das cenas. Nos vídeos da semana, a IA confere a fala e escolhe as emoções, a música e as cenas. Tentar de novo começa outra geração, com novo uso de créditos. No plano gratuito, o Coverr exige crédito na descrição da publicação.
- **Interface:** página responsiva, em português do Brasil, só com tema claro.
- **Transcrição:** a página usa o modelo `small`, fixado em `docker-compose.yml`; a linha de comando usa `medium` ou o valor do `.env`, exceto em `--narrar`, que roda no contêiner da API e usa `small`.
- **Ambiente:** Docker no Linux ou na WSL; a imagem ocupa cerca de 5 GB.
- **Interrupção:** ao reiniciar o servidor, o vídeo em criação passa a "Falhou", e os que estavam na fila continuam.

## 8. Fora do escopo

- Publicação em redes sociais. O ClipScript entrega os vídeos na pasta do Google Drive (HU18).
- Contas de usuário, login na página e uso compartilhado pela internet.
- Edição manual do vídeo na página.
- Vídeos privados, transmissões ao vivo e listas de reprodução.
- Clonagem da voz de outras pessoas.
- Envio de áudio ou vídeo gravado pela página: hoje, só pela linha de comando. A inclusão futura é uma pergunta em aberto.
