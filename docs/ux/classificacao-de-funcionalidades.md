# Classificação de funcionalidades

**Essencial:** sem isto, o perfil não alcança o objetivo da história.  
**Não essencial:** melhora a experiência; a história se completa sem isto.  
**Em discussão:** depende de decisão do dono do produto, repetida em "Perguntas em aberto" no README.

A marca "ainda não atendido" indica o requisito Previsto ou Sugestão que cobre o critério. Critérios em discussão também não existem no produto e só recebem requisito depois da decisão.

## 1. Funcionalidade: Preparação do ambiente e da voz

### HU01: Instalar e configurar o ClipScript
- O operador deve conseguir definir a chave da OpenAI em um arquivo `.env`, criado a partir do modelo do repositório. **[Essencial]**
- O operador deve conseguir definir a chave opcional do Coverr e ligar a produção automática em `backend/.env`. **[Não essencial]**
- O sistema deve abrir a página em http://localhost:3000 depois de um só comando do Docker Compose. **[Essencial]**
- O sistema deve aceitar acesso à página só no próprio computador, sem login. **[Essencial]**
- O sistema deve informar no terminal quando a chave da OpenAI não estiver definida, sem iniciar a geração. **[Essencial]**
- O sistema deve informar, em linguagem simples, quando a OpenAI recusar a chave ou faltarem créditos (ainda não atendido, RF05) (hipótese a validar). **[Essencial]**
- O sistema deve reaproveitar os modelos baixados na primeira execução. **[Não essencial]**
- O operador deve conseguir trocar o modelo de transcrição usado na linha de comando pelo `.env`. **[Não essencial]**
- O sistema deve usar também na página o modelo de transcrição definido no `.env` (hipótese a validar). **[Em discussão]**

### HU02: Criar o perfil de voz
- O sistema deve criar o perfil com uma gravação de 10 a 15 segundos e confirmar no terminal, com o local e o total de palavras. **[Essencial]**
- O sistema deve recusar gravação fora desse intervalo e informar a duração medida. **[Essencial]**
- O sistema deve informar quando o arquivo da gravação não existir. **[Essencial]**
- O sistema deve informar como liberar a clonagem quando faltarem os termos do Pocket TTS ou o `HF_TOKEN`. **[Essencial]**
- O sistema deve informar, em linguagem simples, quando a gravação não tiver fala reconhecida (ainda não atendido, RF12) (hipótese a validar). **[Essencial]**
- O sistema deve guardar o perfil só no computador do usuário, em pasta fora do Git. **[Essencial]**
- O sistema deve pedir confirmação antes de substituir um perfil de voz existente (hipótese a validar). **[Em discussão]**
- O sistema deve pedir no terminal a confirmação de que a voz é da própria pessoa (hipótese a validar). **[Em discussão]**

### HU03: Ver a partitura da voz
- O sistema deve mostrar uma barra por palavra da gravação; quanto mais aguda a nota, mais alta a barra. **[Essencial]**
- O sistema deve descrever a partitura em texto, com o total de palavras e a nota central. **[Essencial]**
- O sistema deve informar, no lugar da partitura, que ela aparece quando o perfil estiver pronto. **[Essencial]**
- O sistema deve manter a descrição em texto quando o navegador não conseguir desenhar as barras. **[Não essencial]**
- O sistema deve mostrar as barras sem animação para quem prefere movimento reduzido. **[Não essencial]**

## 2. Funcionalidade: Criação de vídeo a partir de link

### HU04: Criar um vídeo a partir de um link
- O sistema deve criar o pedido a partir de um link válido, limpar o campo e selecionar o novo vídeo. **[Essencial]**
- O sistema deve recusar, antes do envio, campo vazio ou link que não seja `https` do YouTube, Instagram ou TikTok, e mostrar a orientação junto ao campo. **[Essencial]**
- O sistema deve informar o motivo quando o exemplo não puder ser baixado, for ao vivo, passar de 10 minutos ou tiver arquivo grande demais. **[Essencial]**
- O sistema deve desabilitar o botão "Criar vídeo" e explicar como criar o perfil de voz quando ele faltar. **[Essencial]**
- O sistema deve informar quando a chave da OpenAI não estiver definida no servidor. **[Essencial]**
- O sistema deve avisar, antes do envio, que cada vídeo usa créditos da OpenAI. **[Essencial]**
- O sistema deve selecionar o vídeo existente, sem criar outro, quando o mesmo link já estiver na fila ou em criação. **[Essencial]**
- O sistema deve bloquear um segundo envio enquanto o primeiro é processado. **[Não essencial]**
- O sistema deve aceitar na página também áudio ou vídeo gravado (hipótese a validar). **[Em discussão]**

### HU05: Receber um roteiro original narrado com a própria voz
- O sistema deve entregar um roteiro em português sobre o tema do exemplo, mesmo quando o exemplo estiver em outro idioma. **[Essencial]**
- O sistema deve narrar o roteiro com a voz do perfil criado. **[Essencial]**
- O sistema deve entregar o vídeo sem imagem nem som do exemplo. **[Essencial]**
- O sistema deve mostrar cenas animadas e a legenda com o texto do roteiro, com a palavra falada em destaque. **[Essencial]**
- O sistema deve informar quando não reconhecer fala no exemplo. **[Essencial]**
- O sistema deve indicar a frase que não foi narrada corretamente após 5 tentativas. **[Essencial]**
- O sistema deve informar quando o tom da narração ficar distante da voz gravada. **[Não essencial]**
- O sistema deve evitar palavra isolada na segunda linha da legenda (ainda não atendido, RF27). **[Não essencial]**

## 3. Funcionalidade: Acompanhamento dos vídeos

### HU06: Acompanhar as etapas do vídeo
- O sistema deve mostrar a etapa atual em linguagem simples, como "Escrevendo o roteiro". **[Essencial]**
- O sistema deve atualizar a etapa sem recarregar a página. **[Essencial]**
- O sistema deve informar quando o vídeo aguarda na fila. **[Essencial]**
- O sistema deve continuar a criação com a página fechada e mostrar a etapa atual na volta. **[Essencial]**
- O sistema deve avisar quando a página perder a conexão com o servidor e retomar a consulta sozinho. **[Essencial]**
- O sistema deve mostrar uma barra de progresso com o número da etapa e o total de 8. **[Não essencial]**

### HU07: Consultar a lista de vídeos
- O sistema deve listar os vídeos do mais recente para o mais antigo, com link do exemplo, data e hora. **[Essencial]**
- O sistema deve mostrar a situação de cada vídeo: "Na fila", "Criando", "Pronto" ou "Falhou". **[Essencial]**
- O usuário deve conseguir selecionar um vídeo da lista e ver os seus detalhes. **[Essencial]**
- O sistema deve orientar a colar um link quando ainda não houver vídeos. **[Essencial]**
- O sistema deve avisar quando a página perder a conexão com o servidor e atualizar a lista quando ela voltar. **[Essencial]**
- O sistema deve lembrar o vídeo selecionado ao reabrir a página no mesmo navegador. **[Não essencial]**

### HU08: Tentar de novo um vídeo que falhou
- O sistema deve mostrar "O vídeo não foi criado" e o motivo da falha, ou um aviso de erro interno quando a causa for técnica. **[Essencial]**
- O usuário deve conseguir iniciar outra criação com o mesmo link pelo botão "Tentar de novo". **[Essencial]**
- O sistema deve avisar que tentar de novo escreve outro roteiro e usa créditos da OpenAI. **[Essencial]**
- O sistema deve informar quando a nova tentativa não puder ser iniciada. **[Essencial]**
- O sistema deve marcar como "Falhou" o vídeo que estava em criação no reinício do servidor e orientar a tentar de novo. **[Essencial]**
- O sistema deve informar, em linguagem simples, quando a OpenAI recusar a chave ou faltarem créditos (ainda não atendido, RF05) (hipótese a validar). **[Essencial]**
- O sistema deve esperar e repetir só a etapa interrompida quando a conexão com a OpenAI cair. **[Essencial]**
- O sistema deve mostrar o roteiro já escrito, quando existir. **[Não essencial]**
- O sistema deve reaproveitar o roteiro já escrito na nova tentativa (hipótese a validar). **[Em discussão]**

## 4. Funcionalidade: Resultado do vídeo

### HU09: Assistir ao vídeo e ler o roteiro
- O sistema deve mostrar o vídeo pronto em um player com controles. **[Essencial]**
- O sistema deve mostrar o roteiro completo do vídeo. **[Essencial]**
- O sistema deve mostrar o player só quando o vídeo estiver pronto. **[Essencial]**
- O sistema deve informar na página quando o arquivo do vídeo não estiver disponível (ainda não atendido, RF44) (hipótese a validar). **[Essencial]**
- O usuário deve conseguir abrir o link do exemplo a partir do vídeo selecionado. **[Não essencial]**

### HU10: Baixar o vídeo
- O usuário deve conseguir baixar o vídeo em MP4 pelo botão "Baixar vídeo". **[Essencial]**
- O sistema deve oferecer o botão só quando o vídeo estiver pronto. **[Essencial]**
- O sistema deve informar na página quando o arquivo do vídeo não estiver disponível (ainda não atendido, RF44) (hipótese a validar). **[Essencial]**
- O sistema deve dar a cada arquivo baixado um nome próprio, iniciado por "clipscript". **[Não essencial]**

## 5. Funcionalidade: Geração pela linha de comando

### HU11: Gerar um vídeo a partir de um áudio
- O sistema deve gerar um MP4 vertical de 1080x1920 com a voz gravada, fundo em movimento, ícones, títulos e legendas. **[Essencial]**
- O sistema deve destacar na legenda a palavra falada. **[Essencial]**
- O sistema deve mostrar no terminal cada etapa iniciada e, no fim, o local do vídeo. **[Essencial]**
- O sistema deve informar quando o arquivo não existir, não tiver áudio ou a chave da OpenAI não estiver definida. **[Essencial]**
- O sistema deve informar, em linguagem simples, quando a gravação não tiver fala reconhecida (ainda não atendido, RF12) (hipótese a validar). **[Essencial]**
- O sistema deve encurtar as pausas longas da gravação. **[Não essencial]**
- O sistema deve evitar palavra isolada na segunda linha da legenda (ainda não atendido, RF27). **[Não essencial]**
- O sistema deve limitar o tamanho dos títulos (ainda não atendido, RF28). **[Não essencial]**
- O sistema deve garantir uma duração mínima para a última cena (ainda não atendido, RF29). **[Não essencial]**

### HU12: Adicionar legendas e gráficos a um vídeo gravado
- O sistema deve entregar o vídeo original em tela inteira, com legendas e gráficos por cima. **[Essencial]**
- O sistema deve manter as dimensões, a orientação e a fala da gravação. **[Essencial]**
- O sistema deve revisar a composição, com atenção a textos cortados, contraste e rosto coberto, antes de gerar o vídeo. **[Essencial]**
- O sistema deve informar quando atingir o limite de 3 tentativas sem aprovar a composição. **[Essencial]**
- O sistema deve informar quando o arquivo não existir, não tiver áudio ou a chave da OpenAI não estiver definida. **[Essencial]**
- O sistema deve informar, em linguagem simples, quando a gravação não tiver fala reconhecida (ainda não atendido, RF12) (hipótese a validar). **[Essencial]**
- O sistema deve mostrar no terminal cada etapa iniciada e, no fim, o local do vídeo. **[Essencial]**
- O sistema deve deixar a voz menos abafada e com volume constante, sem reverb. **[Não essencial]**

### HU13: Narrar um exemplo pela linha de comando
- O sistema deve aceitar como exemplo um link ou um arquivo de áudio ou vídeo. **[Essencial]**
- O sistema deve gerar um vídeo com roteiro original, a voz do perfil e cenas animadas. **[Essencial]**
- O sistema deve recusar o pedido sem perfil de voz e informar como criá-lo. **[Essencial]**
- O sistema deve recusar link que não seja `https` do YouTube, Instagram ou TikTok. **[Essencial]**
- O sistema deve informar quando o exemplo não tiver fala ou passar de 10 minutos. **[Essencial]**
- O sistema deve informar quando o arquivo não existir, não tiver áudio ou a chave da OpenAI não estiver definida. **[Essencial]**
- O sistema deve mostrar no terminal cada etapa iniciada e, no fim, o local do vídeo. **[Essencial]**

## 6. Funcionalidade: Ajuste visual dos vídeos

### HU14: Ajustar o visual dos vídeos
- O operador deve conseguir mudar cores, tamanhos e posições dos vídeos feitos a partir de áudio e da legenda dos vídeos narrados. **[Essencial]**
- O operador deve conseguir mudar o guia visual usado nos gráficos sobre vídeo. **[Essencial]**
- O sistema deve aplicar os ajustes aos novos vídeos depois que a imagem for construída de novo. **[Essencial]**
- O operador deve conseguir mudar o tratamento da voz. **[Não essencial]**
- O operador deve conseguir incluir uma trilha de fundo, com volume menor durante a fala. **[Não essencial]**
- O sistema deve informar a falta do guia visual antes de começar a transcrição (ainda não atendido, RF59) (hipótese a validar). **[Não essencial]**

## 7. Funcionalidade: Evolução da página

### HU15: Revisar o roteiro antes da narração
- O sistema deve mostrar o roteiro na página antes de começar a narração (ainda não atendido, RF60) (hipótese a validar). **[Essencial]**
- O usuário deve conseguir editar o texto do roteiro (ainda não atendido, RF61) (hipótese a validar). **[Essencial]**
- O sistema deve recusar um roteiro vazio e informar o motivo (ainda não atendido, RF61) (hipótese a validar). **[Essencial]**
- O sistema deve narrar exatamente o texto aprovado (ainda não atendido, RF62) (hipótese a validar). **[Essencial]**
- O usuário deve conseguir cancelar o pedido durante a revisão (ainda não atendido, RF62) (hipótese a validar). **[Não essencial]**
- O sistema deve exigir a revisão em todos os vídeos (hipótese a validar). **[Em discussão]**
- O sistema deve liberar a fila para outros vídeos enquanto um roteiro aguarda revisão (hipótese a validar). **[Em discussão]**

### HU16: Excluir um vídeo da lista
- O usuário deve conseguir excluir um vídeo com situação "Pronto" ou "Falhou" (ainda não atendido, RF63) (hipótese a validar). **[Essencial]**
- O sistema deve pedir confirmação antes de excluir (ainda não atendido, RF63) (hipótese a validar). **[Essencial]**
- O sistema deve informar quando a exclusão falhar e manter o vídeo na lista (ainda não atendido, RF64) (hipótese a validar). **[Essencial]**
- O sistema deve mostrar a orientação de lista vazia depois da exclusão do último vídeo (ainda não atendido, RF63) (hipótese a validar). **[Não essencial]**
- O sistema deve apagar também os arquivos do vídeo no computador (hipótese a validar). **[Em discussão]**
- O sistema deve permitir a exclusão de vídeo na fila ou em criação (hipótese a validar). **[Em discussão]**

### HU17: Criar o perfil de voz pela página
- O usuário deve conseguir enviar uma gravação de 10 a 15 segundos pela página (ainda não atendido, RF65) (hipótese a validar). **[Essencial]**
- O sistema deve recusar gravação fora desse intervalo e informar a duração medida (ainda não atendido, RF66) (hipótese a validar). **[Essencial]**
- O sistema deve informar como corrigir uma gravação sem fala reconhecida (ainda não atendido, RF66) (hipótese a validar). **[Essencial]**
- O sistema deve pedir a confirmação de que a voz é da própria pessoa (ainda não atendido, RF67) (hipótese a validar). **[Essencial]**
- O sistema deve mostrar a partitura e liberar o botão "Criar vídeo" quando o perfil estiver pronto (ainda não atendido, RF65) (hipótese a validar). **[Essencial]**
- O usuário deve conseguir gravar a voz direto no navegador (hipótese a validar). **[Em discussão]**
- O usuário deve conseguir substituir pela página um perfil de voz existente (hipótese a validar). **[Em discussão]**

## 8. Funcionalidade: Vídeos da semana

### HU18: Salvar os vídeos na pasta do Google Drive
- O operador deve conseguir definir a pasta do Google Drive na instalação. **[Essencial]**
- O sistema deve salvar os vídeos como `SEMANANEW0.mp4` a `SEMANANEW6.mp4`, na ordem da escolha. **[Essencial]**
- O sistema deve retirar da pasta os vídeos da semana anterior ao iniciar uma nova, sem alterar outros arquivos. **[Essencial]**
- O sistema deve manter na página os vídeos das semanas anteriores. **[Não essencial]**
- O sistema deve mostrar em cada vídeo o nome do arquivo e a data em que foi salvo. **[Essencial]**
- O sistema deve informar quando a pasta estiver indisponível, sem marcar o vídeo como falho. **[Essencial]**
- O usuário deve conseguir salvar depois, com o botão "Salvar na pasta", sem gerar outro vídeo. **[Essencial]**

### HU19: Escolher e gerar os vídeos da semana
- O sistema deve separar os roteiros do arquivo `SEMANANEWROTEIROCOMPLETO.md` e mostrar o texto preparado para a fala. **[Essencial]**
- O usuário deve conseguir escolher sete roteiros, ou todos os válidos quando houver menos, e gerar com um clique. **[Essencial]**
- O sistema deve mostrar em cada roteiro escolhido o número do seu vídeo. **[Não essencial]**
- O sistema deve narrar sem reescrever o texto que já for fala. **[Essencial]**
- O sistema deve transformar em fala o Desenvolvimento escrito como orientação e avisar para conferência. **[Essencial]**
- O sistema deve indicar o roteiro que não pode ser narrado e o motivo, como um número a escrever por extenso. **[Essencial]**
- O sistema deve recusar a geração e pedir nova conferência quando o arquivo mudar depois da escolha. **[Essencial]**
- O sistema deve informar, antes do clique, que os vídeos atuais vão para a pasta `SEMANA-ANTERIOR` e que a geração usa créditos. **[Essencial]**
- O sistema deve impedir uma nova semana enquanto a atual estiver em criação. **[Essencial]**
- O usuário deve conseguir refazer só o vídeo que falhou, com o mesmo texto e o mesmo número. **[Essencial]**
- O sistema deve continuar os vídeos que estavam na fila depois de reiniciar o servidor. **[Essencial]**

## 9. Funcionalidade: Acesso à API

### HU20: Acessar a API com segurança
- O operador deve conseguir entrar em http://localhost:8000/login e abrir o Swagger. **[Essencial]**
- O sistema deve recusar todo pedido à API sem um JWT válido. **[Essencial]**
- O operador deve conseguir autorizar as chamadas do Swagger com um token Bearer, pelo botão "Authorize". **[Não essencial]**
- O sistema deve encerrar o acesso depois de uma hora. **[Essencial]**
- O sistema deve impedir o início da API sem segredo, usuário e senha definidos, e informar qual falta. **[Essencial]**
- A página deve continuar funcionando sem pedir login ao Criador de conteúdo. **[Essencial]**

## 10. Funcionalidade: Cenas dos vídeos narrados

### HU21: Ver cenas animadas que acompanham a fala
- O sistema deve dividir a fala em cenas de 2,5 a 6 segundos, na mesma ordem, e escolher um desenho para cada uma. **[Essencial]**
- O sistema não deve repetir o mesmo desenho em duas cenas seguidas. **[Essencial]**
- O sistema deve terminar o vídeo com a cena do convite. **[Essencial]**
- O sistema deve entregar o vídeo em 1080x1920. **[Essencial]**
- O sistema deve mostrar na legenda o texto do roteiro, com a palavra falada em destaque, mesmo quando a fala for reconhecida com outra grafia. **[Essencial]**
- O sistema deve recusar um vídeo incompleto ou com desenho reprovado na verificação, e informar o motivo. **[Essencial]**
- O usuário deve conseguir tentar de novo depois da falha. **[Essencial]**
- O sistema deve informar, na etapa atual, que as cenas estão sendo desenhadas e animadas. **[Não essencial]**

### HU23: Ouvir uma narração com emoção, efeitos e música
- O sistema deve variar o tom e o ritmo conforme a emoção de cada frase, sem tremor. **[Essencial]**
- O sistema deve entregar a voz limpa, em volume constante e com pausas de acordo com a pontuação. **[Essencial]**
- O sistema deve tocar cada efeito no tempo do movimento da tela e abaixá-lo sob a fala. **[Essencial]**
- O sistema deve escolher a música pelo clima do tema, sem repetir as sete últimas quando houver outra opção. **[Não essencial]**
- O sistema deve mostrar o crédito a publicar quando o vídeo tiver música do Coverr. **[Essencial]**
- O sistema deve entregar o vídeo sem música e avisar quando o Coverr não responder. **[Essencial]**
- O sistema não deve enviar nada do roteiro ao Coverr. **[Essencial]**

## 11. Funcionalidade: Produção automática

### HU22: Receber a semana pronta para conferir
- O operador deve conseguir ligar e desligar a produção automática, que começa desligada. **[Essencial]**
- O sistema deve esperar o arquivo parar de mudar antes de começar. **[Essencial]**
- O sistema deve usar os sete primeiros roteiros válidos, na ordem do arquivo. **[Essencial]**
- O sistema deve criar uma leva por semana e nunca repetir o mesmo conteúdo. **[Essencial]**
- O sistema deve refazer uma vez, sozinho, o vídeo que falhar. **[Essencial]**
- O sistema deve avisar na página quando a produção automática estiver ligada ou o arquivo mudar depois dela. **[Não essencial]**
