# Requisitos funcionais

**Implementado:** confirmado no código. RF78 a RF83 foram provados com três vídeos completos de teste, menos a falha na montagem (RF81), coberta só por testes automáticos. **Previsto:** item em aberto de "Próximos passos" no README do repositório. **Sugestão:** proposta desta documentação, sem decisão tomada.

| Código | Requisito funcional | Histórias | Situação |
|---|---|---|---|
| RF01 | O sistema deve permitir que o Operador da instalação defina a chave da OpenAI, o token de voz, os modelos, a chave opcional do Coverr e a produção automática em um arquivo `.env`. | HU01 | Implementado |
| RF02 | O sistema deve permitir que o Operador da instalação inicie a página e a API com um só comando. | HU01 | Implementado |
| RF03 | O sistema deve aceitar acesso à página e à API só no próprio computador. | HU01 | Implementado |
| RF04 | O sistema deve recusar a geração e informar o motivo quando a chave da OpenAI não estiver definida. | HU01, HU04, HU11, HU12, HU13, HU21 | Implementado |
| RF05 | O sistema deve informar, em linguagem simples, quando a OpenAI recusar a chave ou faltarem créditos (hipótese a validar). | HU01, HU08 | Sugestão |
| RF06 | O sistema deve guardar os modelos baixados para as próximas execuções. | HU01 | Implementado |
| RF07 | O sistema deve permitir que o Operador da instalação crie o perfil de voz com uma gravação de 10 a 15 segundos. | HU02 | Implementado |
| RF08 | O sistema deve recusar gravação fora de 10 a 15 segundos e informar a duração medida. | HU02 | Implementado |
| RF09 | O sistema deve informar como liberar a clonagem quando os termos ou o token do Hugging Face faltarem. | HU02 | Implementado |
| RF10 | O sistema deve guardar o perfil de voz só no computador do usuário, fora do Git. | HU02 | Implementado |
| RF11 | O sistema deve informar quando o arquivo de entrada não existir. | HU02, HU11, HU12, HU13 | Implementado |
| RF12 | O sistema deve informar, em linguagem simples, quando a gravação não tiver fala reconhecida (hipótese a validar). | HU02, HU11, HU12 | Sugestão |
| RF13 | O sistema deve exibir a partitura da voz, com uma barra por palavra. | HU03 | Implementado |
| RF14 | O sistema deve descrever a partitura em texto, com o total de palavras e a nota central. | HU03 | Implementado |
| RF15 | O sistema deve informar na página que falta o perfil de voz. | HU03, HU04 | Implementado |
| RF16 | O sistema deve permitir que o Criador de conteúdo peça um vídeo a partir de um link. | HU04 | Implementado |
| RF17 | O sistema deve aceitar só links `https` do YouTube, Instagram e TikTok. | HU04, HU13 | Implementado |
| RF18 | O sistema deve recusar exemplo inacessível, ao vivo, com mais de 10 minutos ou com arquivo acima de 200 MB, e informar o motivo. | HU04, HU13 | Implementado |
| RF19 | O sistema deve devolver o vídeo existente quando o mesmo link já estiver na fila ou em criação. | HU04, HU08 | Implementado |
| RF20 | O sistema deve informar que a geração usa créditos da OpenAI antes de cada pedido na página. | HU04, HU08 | Implementado |
| RF21 | O sistema deve escrever um roteiro original em português sobre o tema do exemplo. | HU05, HU13 | Implementado |
| RF22 | O sistema deve narrar o roteiro com a voz clonada do perfil. | HU05, HU13 | Implementado |
| RF23 | O sistema deve conferir cada frase narrada, refazer as que falharem e informar quando não obtiver uma narração fiel. | HU05, HU13 | Implementado |
| RF24 | O sistema deve informar quando não reconhecer fala no exemplo. | HU05, HU13 | Implementado |
| RF25 | O sistema deve montar, a partir de um áudio, um vídeo vertical de 1080x1920 com fundo em movimento, ícones, títulos e legendas com a palavra falada em destaque. | HU11 | Implementado |
| RF26 | O sistema deve tratar a voz do vídeo para que ela soe menos abafada. | HU05, HU11, HU12, HU13 | Implementado |
| RF27 | O sistema deve evitar palavra isolada na segunda linha da legenda. | HU05, HU11 | Previsto |
| RF28 | O sistema deve limitar o tamanho dos títulos. | HU11 | Previsto |
| RF29 | O sistema deve garantir uma duração mínima para a última cena. | HU11 | Previsto |
| RF30 | O sistema deve criar um vídeo por vez e informar quando um pedido aguarda na fila. | HU06 | Implementado |
| RF31 | O sistema deve mostrar a etapa atual, com nome em linguagem simples e barra de progresso. | HU06 | Implementado |
| RF32 | O sistema deve atualizar o andamento e a lista sem recarregar a página. | HU06, HU07 | Implementado |
| RF33 | O sistema deve continuar a geração com a página fechada. | HU06 | Implementado |
| RF34 | O sistema deve listar os vídeos do mais recente para o mais antigo, com link, data e situação. | HU07 | Implementado |
| RF35 | O sistema deve orientar o primeiro passo quando a lista estiver vazia. | HU07 | Implementado |
| RF36 | O sistema deve avisar quando a página perder a conexão com o servidor e retomar a consulta sozinho. | HU06, HU07 | Implementado |
| RF37 | O sistema deve permitir que o Criador de conteúdo selecione um vídeo da lista e deve lembrar a escolha. | HU07 | Implementado |
| RF38 | O sistema deve mostrar o motivo da falha quando ela puder ser resolvida pelo usuário, e um aviso geral nos demais casos. | HU08 | Implementado |
| RF39 | O sistema deve permitir que o Criador de conteúdo peça de novo o vídeo que falhou, a partir do mesmo link. | HU08 | Implementado |
| RF40 | O sistema deve mostrar o roteiro já escrito em um vídeo que falhou. | HU08 | Implementado |
| RF41 | O sistema deve marcar como "Falhou" o vídeo que estava em criação no reinício do servidor. | HU08 | Implementado |
| RF42 | O sistema deve permitir que o Criador de conteúdo assista ao vídeo pronto na página. | HU09 | Implementado |
| RF43 | O sistema deve mostrar o roteiro ao lado ou abaixo do vídeo pronto. | HU09 | Implementado |
| RF44 | O sistema deve informar na página quando o arquivo do vídeo pronto não estiver disponível (hipótese a validar). | HU09, HU10 | Sugestão |
| RF45 | O sistema deve permitir que o Criador de conteúdo baixe o vídeo pronto em MP4. | HU10 | Implementado |
| RF46 | O sistema deve permitir que o Operador da instalação gere um vídeo a partir de um arquivo de áudio. | HU11 | Implementado |
| RF47 | O sistema deve encurtar as pausas longas da gravação de áudio. | HU11 | Implementado |
| RF48 | O sistema deve informar quando o arquivo de entrada não tiver áudio. | HU11, HU12, HU13 | Implementado |
| RF49 | O sistema deve mostrar no terminal cada etapa iniciada e o local do vídeo pronto. | HU11, HU12, HU13 | Implementado |
| RF50 | O sistema deve permitir que o Operador da instalação adicione legendas e gráficos a um vídeo gravado. | HU12 | Implementado |
| RF51 | O sistema deve revisar os gráficos sobre o vídeo, corrigi-los em até 3 tentativas e informar quando atingir o limite. | HU12 | Implementado |
| RF52 | O sistema deve manter as dimensões, a orientação e a fala do vídeo gravado. | HU12 | Implementado |
| RF53 | O sistema deve permitir que o Operador da instalação narre um exemplo a partir de link ou arquivo, pela linha de comando. | HU13 | Implementado |
| RF54 | O sistema deve recusar a narração pela linha de comando sem perfil de voz e informar como criá-lo. | HU13 | Implementado |
| RF55 | O sistema deve permitir que o Operador da instalação ajuste cores, tamanhos e posições dos vídeos feitos a partir de áudio e da legenda dos vídeos narrados. | HU14 | Implementado |
| RF56 | O sistema deve seguir o guia visual `DESIGN.md` ao criar gráficos sobre vídeo. | HU14 | Implementado |
| RF57 | O sistema deve permitir que o Operador da instalação ajuste o tratamento da voz. | HU14 | Implementado |
| RF58 | O sistema deve incluir a trilha de fundo quando o arquivo existir, com volume menor durante a fala. | HU14 | Implementado |
| RF59 | O sistema deve informar a falta do guia visual antes de começar a transcrição (hipótese a validar). | HU14 | Sugestão |
| RF60 | O sistema deve mostrar o roteiro ao Criador de conteúdo antes da narração (hipótese a validar). | HU15 | Sugestão |
| RF61 | O sistema deve permitir que o Criador de conteúdo edite o roteiro e deve recusar texto vazio (hipótese a validar). | HU15 | Sugestão |
| RF62 | O sistema deve narrar só o roteiro aprovado e permitir que o Criador de conteúdo cancele o pedido (hipótese a validar). | HU15 | Sugestão |
| RF63 | O sistema deve permitir que o Criador de conteúdo exclua um vídeo da lista, com confirmação (hipótese a validar). | HU16 | Sugestão |
| RF64 | O sistema deve informar quando a exclusão falhar e manter o vídeo na lista (hipótese a validar). | HU16 | Sugestão |
| RF65 | O sistema deve permitir que o Criador de conteúdo crie o perfil de voz pela página (hipótese a validar). | HU17 | Sugestão |
| RF66 | O sistema deve validar a gravação enviada pela página e informar como corrigi-la (hipótese a validar). | HU17 | Sugestão |
| RF67 | O sistema deve pedir a confirmação de que a voz é da própria pessoa antes de criar o perfil pela página (hipótese a validar). | HU17 | Sugestão |
| RF68 | O sistema deve permitir que o Operador da instalação defina a pasta do Google Drive usada para ler os roteiros e salvar os vídeos. | HU18 | Implementado |
| RF69 | O sistema deve salvar os vídeos da semana como `SEMANANEW0.mp4` a `SEMANANEW6.mp4` e mover os anteriores para a pasta `SEMANA-ANTERIOR`. | HU18 | Implementado |
| RF70 | O sistema deve mostrar quando e com que nome o vídeo foi salvo na pasta. | HU18 | Implementado |
| RF71 | O sistema deve informar quando a pasta estiver indisponível e permitir salvar depois, sem gerar outro vídeo. | HU18 | Implementado |
| RF72 | O sistema deve separar e mostrar os roteiros do arquivo semanal, com o texto preparado para a fala. | HU19 | Implementado |
| RF73 | O sistema deve permitir que o Criador de conteúdo escolha sete roteiros e gere os vídeos com um clique. | HU19 | Implementado |
| RF74 | O sistema deve indicar o roteiro que não pode ser narrado e o motivo. | HU19 | Implementado |
| RF75 | O sistema deve permitir refazer só o vídeo que falhou, com o mesmo texto e o mesmo número. | HU19 | Implementado |
| RF76 | O sistema deve retomar a fila depois de reiniciar o servidor. | HU19 | Implementado |
| RF77 | O sistema deve exigir login com JWT no Swagger e na API. | HU20 | Implementado |
| RF78 | O sistema deve montar os vídeos narrados em 1080x1920, com cenas animadas por código na ordem da fala. | HU05, HU13, HU21 | Implementado |
| RF79 | O sistema deve mostrar nos vídeos narrados a legenda com o texto do roteiro e a palavra falada em destaque. | HU05, HU13, HU21 | Implementado |
| RF80 | O sistema deve entregar a voz sem reverb e em volume constante. | HU05, HU11, HU12, HU13, HU21 | Implementado |
| RF81 | O sistema deve informar o motivo da falha na montagem das cenas e permitir nova tentativa. | HU08, HU13, HU21 | Implementado |
| RF82 | O sistema deve escolher, para cada trecho da fala, um desenho da coleção, a cor, as pessoas e os textos curtos, sem repetir o desenho em seguida. | HU21 | Implementado |
| RF83 | O sistema deve mostrar o crédito a publicar quando o vídeo tiver música do Coverr. | HU23 | Implementado |
| RF84 | O sistema deve criar sozinho os vídeos da semana quando o arquivo chegar à pasta, se a produção automática estiver ligada. | HU22 | Implementado |
| RF85 | O sistema deve criar no máximo uma leva automática por semana e nunca repetir o mesmo conteúdo. | HU22 | Implementado |
| RF86 | O sistema deve refazer sozinho, uma vez, o vídeo da semana que falhar. | HU19, HU22 | Implementado |
| RF87 | O sistema deve transformar em fala o Desenvolvimento escrito como orientação de produção, sem mudar o Gancho nem o CTA. | HU19, HU22 | Implementado |
| RF88 | O sistema deve avisar quando a IA escreveu parte da fala, para conferência antes da publicação. | HU19, HU22 | Implementado |
| RF89 | O sistema deve dar a cada frase da narração uma emoção, sem tremor na voz. | HU23 | Implementado |
| RF90 | O sistema deve incluir efeitos sonoros no tempo dos movimentos e uma música com o clima do tema, abaixo da voz. | HU23 | Implementado |
| RF91 | O sistema deve entregar o vídeo sem música e avisar quando o Coverr não responder. | HU23 | Implementado |
| RF92 | O sistema deve repetir só a etapa interrompida quando a conexão com a OpenAI cair e, se ela não voltar, informar o motivo. | HU08, HU22 | Implementado |
