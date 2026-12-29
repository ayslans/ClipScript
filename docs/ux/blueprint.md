# Blueprint do serviço

Duas jornadas do **Criador de conteúdo**: do link do exemplo ao vídeo baixado pela página (HU03 a HU10 e HU21), nas seções 1 a 3, e dos roteiros da semana aos sete vídeos na pasta do Google Drive (HU18, HU19 e HU21), na seção 4. A etapa 1 é a preparação da voz (HU02), feita uma vez pelo **Operador da instalação**. As duas funções podem ser da mesma pessoa (hipótese a validar).

A jornada parte do ClipScript já instalado e configurado (HU01). As cenas reais (HU21) estão implementadas no código, ainda sem prova com um vídeo completo. Os textos entre aspas são os da interface. Os códigos seguem o [levantamento de requisitos](levantamento-de-requisitos.md).

## 1. Da voz ao roteiro narrado

| Camada | 1. Preparar a voz (HU02) | 2. Ver a partitura da voz (HU03) | 3. Informar o link (HU04) | 4. Aguardar na fila (HU04, HU06) | 5. Acompanhar a leitura do exemplo (HU06) | 6. Acompanhar o roteiro e a narração (HU05, HU06) |
|---|---|---|---|---|---|---|
| **Ações do usuário** | O Operador da instalação grava de 10 a 15 segundos de fala e executa `--criar-voz`. | O Criador de conteúdo abre a página e observa a sua voz em notas. | Cola o link de um vídeo público e aciona "Criar vídeo". | Espera a sua vez. Pode enviar outro link. | Acompanha as etapas ou fecha a página. | Continua acompanhando ou volta mais tarde. |
| *Linha de interação* | *···* | *···* | *···* | *···* | *···* | *···* |
| **Pontos de contato** | Terminal, README e gravação de voz. | Topo da página, em `localhost:3000`. | Campo "Link do vídeo de exemplo" e botão "Criar vídeo". | Lista "Seus vídeos" e painel do vídeo selecionado. | Painel do vídeo, com título da etapa e barra de progresso. | O mesmo painel do vídeo. |
| *Linha de visibilidade* | *···* | *···* | *···* | *···* | *···* | *···* |
| **Ações visíveis (frontstage)** | O terminal confirma com "Voz criada em", o total de palavras e a nota mediana. Fora de 10 a 15 segundos, informa a duração e pede outro trecho. | As barras sobem na ordem da fala, com a legenda "A sua voz em notas". Sem perfil, surge "Falta o perfil da sua voz" e o botão fica inativo. | A ajuda informa plataformas, limite de 10 minutos e uso de créditos. Link inválido mostra "Use um link do YouTube, Instagram ou TikTok, começando com https://". | O vídeo entra na lista, já selecionado, com o selo "Na fila". O painel mostra "Na fila, aguardando o vídeo anterior". | O selo muda para "Criando". O painel mostra, em sequência, "Baixando o áudio do exemplo", "Conferindo o arquivo", "Limpando o áudio" e "Ouvindo o exemplo". | O painel mostra "Escrevendo o roteiro" e "Narrando com a sua voz", com "Etapa 5 de 8" e "Etapa 6 de 8". |
| *Linha de interação interna* | *···* | *···* | *···* | *···* | *···* | *···* |
| **Ações internas (backstage)** | Confere a duração, limpa o áudio, transcreve a fala e grava timbre e partitura. | A API confere se o perfil existe e devolve as notas da partitura. | A API valida o link, o perfil de voz, a chave da OpenAI e as chaves do motor de vídeo. Um link já em andamento devolve o mesmo vídeo. | A fila registra o pedido e processa um vídeo por vez. | Baixa só o áudio, confere duração e tamanho, limpa o som e transcreve a fala. | A IA escreve um roteiro original sobre o tema. Cada frase é narrada, conferida e refeita até 5 vezes. O tom é comparado ao da voz. |
| **Processos de apoio** | Docker, Hugging Face (termos e `HF_TOKEN`), Pocket TTS, Whisper e FFmpeg. | Arquivos do perfil de voz no computador e Three.js. | Página Next.js, que repassa o pedido à API, e arquivos `.env` e `.env.motor`. | Arquivo `job.json` de cada vídeo. | YouTube, Instagram ou TikTok, yt-dlp, FFmpeg e Whisper. | API da OpenAI, Pocket TTS e Whisper. |

## 2. Da montagem ao vídeo baixado

| Camada | 7. Acompanhar a montagem (HU06, HU21) | 8. Consultar a lista (HU07) | 9. Tentar de novo, em caso de falha (HU08) | 10. Assistir e ler o roteiro (HU09) | 11. Baixar o vídeo (HU10) |
|---|---|---|---|---|---|
| **Ações do usuário** | Aguarda as duas últimas etapas. | Volta à página, confere a situação e seleciona um vídeo. | Lê o motivo e aciona "Tentar de novo". | Reproduz o vídeo e lê o roteiro. | Aciona "Baixar vídeo" e guarda o arquivo. |
| *Linha de interação* | *···* | *···* | *···* | *···* | *···* |
| **Pontos de contato** | Painel do vídeo. | Lista "Seus vídeos". | Painel do vídeo com falha. | Reprodutor de vídeo e texto do roteiro. | Botão "Baixar vídeo" e navegador. |
| *Linha de visibilidade* | *···* | *···* | *···* | *···* | *···* |
| **Ações visíveis (frontstage)** | O painel mostra "Escolhendo as cenas" e "Buscando e montando as cenas", até "Etapa 8 de 8". | Cada item mostra link, data e selo: "Na fila", "Criando", "Pronto" ou "Falhou". Lista vazia mostra "Nenhum vídeo ainda". | O painel mostra "O vídeo não foi criado", o motivo e, se houver, o "Roteiro já escrito". Avisa que tentar de novo usa créditos da OpenAI. | O selo muda para "Pronto". O painel mostra o vídeo vertical e o "Roteiro". | O navegador recebe o arquivo `clipscript-<código>.mp4`. |
| *Linha de interação interna* | *···* | *···* | *···* | *···* | *···* |
| **Ações internas (backstage)** | A IA escolhe um termo de busca por trecho da fala. A voz é tratada, sem reverb e em volume constante. O motor busca e monta as cenas. O ClipScript confere o vídeo e desenha a legenda com o texto do roteiro. | A API lê os vídeos registrados, do mais recente ao mais antigo. A página repete a consulta a cada 2 segundos com vídeo ativo e a cada 15 sem. | A fila cria outro vídeo com o mesmo link e começa do início. O item com falha continua na lista. | A API entrega o vídeo concluído e o texto do roteiro. | A API envia o mesmo MP4 como anexo. |
| **Processos de apoio** | API da OpenAI, motor de vídeo (MoneyPrinterTurbo), Pixabay, Coverr, Pillow e FFmpeg. | Arquivos `job.json` e seleção guardada no navegador. | Fila de vídeos e registro do servidor, com o detalhe dos erros internos. | Pasta de resultados no computador. | Pasta de resultados e pasta de downloads do navegador. |

A etapa 9 só ocorre em caso de falha. Sem falha, a jornada segue da etapa 8 para a 10.

## 3. Fluxo com decisões, falhas e retornos

```mermaid
flowchart LR
    inicio(["Criador de conteúdo abre a página"])
    conexao{"Há conexão com o servidor?"}
    semConexao["Aviso: 'Sem conexão com o servidor. Tentando de novo...'"]
    temVoz{"Perfil de voz pronto?"}
    semVoz["Aviso: 'Falta o perfil da sua voz'"]
    criaVoz["Operador da instalação executa '--criar-voz' (HU02)"]
    partitura["Vê a partitura da voz (HU03)"]
    cola["Cola o link e aciona 'Criar vídeo' (HU04)"]
    linkValido{"Link aceito?"}
    linkRecusado["Lê o motivo abaixo do campo e corrige o link"]
    envio{"Servidor aceitou o pedido?"}
    pedidoRecusado["Lê o aviso: sem conexão, sem voz ou sem alguma das chaves"]
    acompanha["Acompanha a fila e as etapas (HU05, HU06, HU07)"]
    conexaoAndamento{"Conexão mantida?"}
    avisoAndamento["Aviso de conexão; a página consulta de novo a cada 2 segundos"]
    resultado{"Vídeo criado?"}
    falha["Lê 'O vídeo não foi criado' e o motivo"]
    repetir{"Tentar de novo com o mesmo link?"}
    tenta["Aciona 'Tentar de novo' (HU08)"]
    assiste["Assiste ao vídeo e lê o roteiro (HU09)"]
    baixa["Aciona 'Baixar vídeo' (HU10)"]
    fim(["Vídeo salvo no computador"])

    inicio --> conexao
    conexao -->|"não"| semConexao
    semConexao -->|"nova consulta automática"| conexao
    conexao -->|"sim"| temVoz
    temVoz -->|"não"| semVoz
    semVoz --> criaVoz
    criaVoz -->|"reabre a página"| inicio
    temVoz -->|"sim"| partitura
    partitura --> cola
    cola --> linkValido
    linkValido -->|"não"| linkRecusado
    linkRecusado --> cola
    linkValido -->|"sim"| envio
    envio -->|"não"| pedidoRecusado
    pedidoRecusado -->|"resolve e envia de novo"| cola
    envio -->|"sim"| acompanha
    acompanha --> conexaoAndamento
    conexaoAndamento -->|"não"| avisoAndamento
    avisoAndamento --> conexaoAndamento
    conexaoAndamento -->|"sim, ao terminar"| resultado
    resultado -->|"não"| falha
    falha --> repetir
    repetir -->|"sim"| tenta
    tenta -->|"novo vídeo, do início"| envio
    repetir -->|"não, usa outro link"| cola
    resultado -->|"sim"| assiste
    assiste --> baixa
    baixa --> fim
```

### Motivos de falha durante a criação

| Momento | Motivo exibido no painel | Como seguir |
|---|---|---|
| Leitura do exemplo | "Não foi possível baixar o vídeo. Confira o link e se o vídeo é público; a plataforma também pode ter recusado o acesso." | Conferir o link ou usar outro. |
| Leitura do exemplo | "O vídeo de exemplo passa de 10 minutos.", "Transmissões ao vivo não são aceitas." ou "O arquivo do vídeo de exemplo é grande demais." | Usar outro link. |
| Roteiro | "Nenhuma fala reconhecida no exemplo." | Usar um exemplo com fala. |
| Narração | "A narração falhou após 5 tentativas nesta frase", seguida da frase, ou aviso de que o tom se afastou da voz | Tentar de novo, com outro roteiro. |
| Início ou cenas | "O motor de vídeo não respondeu. Confira se o contêiner "motor" está ligado." | Pedir ao Operador da instalação que confira o motor e tentar de novo. |
| Cenas | "Nenhuma cena foi encontrada no Pixabay nem no Coverr. Confira PIXABAY_API_KEY e COVERR_API_KEY ou tente de novo em uma hora." ou "Não foi possível baixar as cenas. Tente de novo mais tarde." | Conferir as chaves, a internet e o limite de buscas das duas contas. |
| Cenas | "O motor de vídeo não recebeu a narração. Confira a MOTOR_KEY." | Pedir ao Operador da instalação que confira a chave. |
| Cenas | "O motor de vídeo foi reiniciado durante a montagem.", "O motor de vídeo passou de 1 hora.", "O motor de vídeo não conseguiu montar as cenas." ou "O vídeo saiu incompleto.", seguidos de "Tente de novo." | Tentar de novo. |
| Qualquer etapa | "O servidor foi interrompido. Tente de novo." | Tentar de novo com o servidor ativo. Os vídeos que estavam na fila continuam sozinhos. |
| Qualquer etapa | "Erro interno. O detalhe está no log do servidor." | Pedir ao Operador da instalação que consulte o registro. |

## 4. Dos roteiros da semana aos vídeos na pasta

| Camada | 1. Preparar o arquivo (HU19) | 2. Escolher sete roteiros (HU19) | 3. Gerar os vídeos (HU19) | 4. Acompanhar a semana (HU06, HU19, HU21) | 5. Usar os vídeos na pasta (HU18) |
|---|---|---|---|---|---|
| **Ações do usuário** | Escreve os roteiros da semana em `SEMANANEWROTEIROCOMPLETO.md` e salva na pasta. | Lê os textos e marca sete, na ordem desejada. | Aciona "Gerar 7 vídeos". | Acompanha ou fecha a página. Se um falhar, aciona "Tentar de novo". | Abre a pasta e publica os vídeos. |
| *Linha de interação* | *···* | *···* | *···* | *···* | *···* |
| **Pontos de contato** | Pasta do Google Drive no Windows. | Seção "Roteiros da semana". | Botão "Gerar 7 vídeos" e texto de ajuda. | Lista "Seus vídeos" e painel do vídeo. | Painel do vídeo e pasta do Google Drive. |
| *Linha de visibilidade* | *···* | *···* | *···* | *···* | *···* |
| **Ações visíveis (frontstage)** | A página mostra os roteiros. Sem o arquivo, orienta a colocá-lo na pasta. | Cada roteiro traz título, "Ler o texto" e, quando marcado, o número do vídeo. O contador mostra "7 de 7 escolhidos". Um roteiro com pendência fica inativo e mostra o motivo. | A ajuda informa que os vídeos da pasta serão substituídos e que as cenas usam créditos. | Os sete vídeos entram na lista. O painel mostra "Narrando com a sua voz", "Escolhendo as cenas" e "Buscando e montando as cenas". | O painel mostra "Salvo na pasta como SEMANANEW0.mp4", com a data. Com a pasta indisponível, mostra o motivo e "Salvar na pasta". |
| *Linha de interação interna* | *···* | *···* | *···* | *···* | *···* |
| **Ações internas (backstage)** | A API lê o arquivo a cada consulta, sem guardar cópia. | Separa os roteiros, retira rótulos e links e escreve os números por extenso. | Confere se o arquivo não mudou, remove da pasta os vídeos anteriores e cria sete pedidos. | Narra o texto sem reescrever, um vídeo por vez. O motor monta as cenas na ordem da fala, e o ClipScript põe a legenda. Depois de um reinício, a fila continua. | Copia cada vídeo pronto. Se a cópia falhar, repete depois do próximo vídeo ou ao reiniciar. |
| **Processos de apoio** | Google Drive para computador e serviço da WSL que monta a pasta. | Leitor de roteiros da API. | Fila de vídeos e arquivos `job.json`. | Pocket TTS, Whisper, API da OpenAI, motor de vídeo, Pixabay, Coverr, Pillow e FFmpeg. | Pasta montada na WSL e sincronização do Google Drive. |
