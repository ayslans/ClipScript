# Histórias de usuário

Perfis, funcionalidades e títulos seguem o [levantamento de requisitos](levantamento-de-requisitos.md). Os critérios de aceitação estão na [classificação de funcionalidades](classificacao-de-funcionalidades.md) e os códigos RF, nos [requisitos funcionais](requisitos-funcionais.md).

Os benefícios descritos são uma leitura do produto (hipótese a validar). As histórias HU15, HU16 e HU17 são sugestões e ainda não existem no ClipScript (hipótese a validar). A HU21 e a HU23 foram provadas com três vídeos completos de teste.

## 1. Funcionalidade: Preparação do ambiente e da voz

### HU01: Instalar e configurar o ClipScript
**Perfil:** Operador da instalação  
**Requisitos:** RF01, RF02, RF03, RF04, RF05, RF06

Como Operador da instalação, quero instalar o ClipScript e informar as chaves de acesso, para deixar a página e a linha de comando prontas para gerar vídeos.

### HU02: Criar o perfil de voz
**Perfil:** Operador da instalação  
**Requisitos:** RF07, RF08, RF09, RF10, RF11, RF12

Como Operador da instalação, quero criar o perfil de voz com uma gravação curta, para ter os vídeos narrados com essa voz.

### HU03: Ver a partitura da voz
**Perfil:** Criador de conteúdo  
**Requisitos:** RF13, RF14, RF15

Como Criador de conteúdo, quero ver a partitura da minha voz na página, para confirmar que o perfil está pronto e conhecer o tom da minha fala.

## 2. Funcionalidade: Criação de vídeo a partir de link

### HU04: Criar um vídeo a partir de um link
**Perfil:** Criador de conteúdo  
**Requisitos:** RF04, RF15, RF16, RF17, RF18, RF19, RF20

Como Criador de conteúdo, quero colar o link de um vídeo de exemplo, para pedir um vídeo novo sobre o mesmo tema.

### HU05: Receber um roteiro original narrado com a própria voz
**Perfil:** Criador de conteúdo  
**Requisitos:** RF21, RF22, RF23, RF24, RF26, RF27, RF78, RF79, RF80

Como Criador de conteúdo, quero receber um roteiro original narrado com a minha voz, para publicar um conteúdo próprio sobre o tema escolhido.

## 3. Funcionalidade: Acompanhamento dos vídeos

### HU06: Acompanhar as etapas do vídeo
**Perfil:** Criador de conteúdo  
**Requisitos:** RF30, RF31, RF32, RF33, RF36

Como Criador de conteúdo, quero acompanhar as etapas da criação, para saber em que ponto está o meu vídeo.

### HU07: Consultar a lista de vídeos
**Perfil:** Criador de conteúdo  
**Requisitos:** RF32, RF34, RF35, RF36, RF37

Como Criador de conteúdo, quero consultar a lista dos meus vídeos, para encontrar cada um e conhecer a sua situação.

### HU08: Tentar de novo um vídeo que falhou
**Perfil:** Criador de conteúdo  
**Requisitos:** RF05, RF19, RF20, RF38, RF39, RF40, RF41, RF81, RF92

Como Criador de conteúdo, quero entender a falha e tentar de novo, para obter o vídeo sem colar o link outra vez.

## 4. Funcionalidade: Resultado do vídeo

### HU09: Assistir ao vídeo e ler o roteiro
**Perfil:** Criador de conteúdo  
**Requisitos:** RF42, RF43, RF44

Como Criador de conteúdo, quero assistir ao vídeo e ler o roteiro na página, para avaliar o resultado antes de publicar.

### HU10: Baixar o vídeo
**Perfil:** Criador de conteúdo  
**Requisitos:** RF44, RF45

Como Criador de conteúdo, quero baixar o vídeo pronto, para publicá-lo nas minhas redes.

## 5. Funcionalidade: Geração pela linha de comando

### HU11: Gerar um vídeo a partir de um áudio
**Perfil:** Operador da instalação  
**Requisitos:** RF04, RF11, RF12, RF25, RF26, RF27, RF28, RF29, RF46, RF47, RF48, RF49, RF80

Como Operador da instalação, quero gerar um vídeo a partir de uma fala gravada, para transformar o áudio em conteúdo visual sem editar.

### HU12: Adicionar legendas e gráficos a um vídeo gravado
**Perfil:** Operador da instalação  
**Requisitos:** RF04, RF11, RF12, RF26, RF48, RF49, RF50, RF51, RF52, RF80

Como Operador da instalação, quero adicionar legendas e gráficos a uma gravação, para destacar as ideias e manter a imagem original.

### HU13: Narrar um exemplo pela linha de comando
**Perfil:** Operador da instalação  
**Requisitos:** RF04, RF11, RF17, RF18, RF21, RF22, RF23, RF24, RF26, RF48, RF49, RF53, RF54, RF78, RF79, RF80, RF81

Como Operador da instalação, quero narrar um exemplo com a opção `--narrar`, para gerar o vídeo com a voz clonada sem abrir a página.

## 6. Funcionalidade: Ajuste visual dos vídeos

### HU14: Ajustar o visual dos vídeos
**Perfil:** Operador da instalação  
**Requisitos:** RF55, RF56, RF57, RF58, RF59

Como Operador da instalação, quero ajustar cores, textos, gráficos e som, para deixar os vídeos com a identidade desejada.

## 7. Funcionalidade: Evolução da página

### HU15: Revisar o roteiro antes da narração
**Perfil:** Criador de conteúdo  
**Requisitos:** RF60, RF61, RF62

Como Criador de conteúdo, quero revisar o roteiro antes da narração, para ajustar o texto ao meu jeito de falar.

### HU16: Excluir um vídeo da lista
**Perfil:** Criador de conteúdo  
**Requisitos:** RF63, RF64

Como Criador de conteúdo, quero excluir um vídeo da lista, para manter só os vídeos que me interessam.

### HU17: Criar o perfil de voz pela página
**Perfil:** Criador de conteúdo  
**Requisitos:** RF65, RF66, RF67

Como Criador de conteúdo, quero criar o perfil de voz pela página, para começar a usar o ClipScript sem o terminal.

## 8. Funcionalidade: Vídeos da semana

### HU18: Salvar os vídeos na pasta do Google Drive
**Perfil:** Criador de conteúdo  
**Requisitos:** RF68, RF69, RF70, RF71

Como Criador de conteúdo, quero receber os vídeos da semana na minha pasta do Google Drive, para publicá-los sem baixar um por um.

### HU19: Escolher e gerar os vídeos da semana
**Perfil:** Criador de conteúdo  
**Requisitos:** RF72, RF73, RF74, RF75, RF76, RF86, RF87, RF88

Como Criador de conteúdo, quero escolher sete roteiros do meu arquivo e gerar todos com um clique, para preparar a semana de uma só vez.

## 9. Funcionalidade: Acesso à API

### HU20: Acessar a API com segurança
**Perfil:** Operador da instalação  
**Requisitos:** RF77

Como Operador da instalação, quero que a API e o Swagger exijam login, para que só eu possa consultar e gerar vídeos por esse caminho.

## 10. Funcionalidade: Cenas dos vídeos narrados

### HU21: Ver cenas animadas que acompanham a fala
**Perfil:** Criador de conteúdo  
**Requisitos:** RF04, RF78, RF79, RF80, RF81, RF82

Como Criador de conteúdo, quero ver cenas animadas que acompanham a fala, para publicar vídeos com um estilo único que mostrem o assunto de cada trecho.

### HU23: Ouvir uma narração com emoção, efeitos e música
**Perfil:** Criador de conteúdo  
**Requisitos:** RF83, RF89, RF90, RF91

Como Criador de conteúdo, quero que a narração varie de emoção e venha com efeitos e música do clima certo, para manter a atenção de quem assiste.

## 11. Funcionalidade: Produção automática

### HU22: Receber a semana pronta para conferir
**Perfil:** Criador de conteúdo  
**Requisitos:** RF84, RF85, RF86, RF87, RF88, RF92

Como Criador de conteúdo, quero que os sete vídeos sejam criados quando eu colocar o arquivo na pasta, para só conferir o resultado no fim.
