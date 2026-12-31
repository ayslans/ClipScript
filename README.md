<a id="readme-top"></a>

[![Contribuidores][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Estrelas][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![Licença MIT][license-shield]][license-url]

<br />
<div align="center">
  <h3 align="center">ClipScript</h3>

  <p align="center">
    Transforme uma fala gravada em vídeo com legendas sincronizadas e motion graphics.
    <br />
    <a href="CLAUDE.md"><strong>Ver a documentação técnica »</strong></a>
    <br />
    <br />
    <a href="https://github.com/ayslans/ClipScript/issues/new?labels=bug">Relatar um problema</a>
    &middot;
    <a href="https://github.com/ayslans/ClipScript/issues/new?labels=enhancement">Sugerir uma melhoria</a>
  </p>
</div>

<details>
  <summary>Sumário</summary>
  <ol>
    <li>
      <a href="#sobre-o-projeto">Sobre o projeto</a>
      <ul>
        <li><a href="#tecnologias">Tecnologias</a></li>
      </ul>
    </li>
    <li>
      <a href="#como-começar">Como começar</a>
      <ul>
        <li><a href="#pré-requisitos">Pré-requisitos</a></li>
        <li><a href="#instalação">Instalação</a></li>
      </ul>
    </li>
    <li><a href="#uso">Uso</a></li>
    <li><a href="#próximos-passos">Próximos passos</a></li>
    <li><a href="#como-contribuir">Como contribuir</a></li>
    <li><a href="#licença">Licença</a></li>
    <li><a href="#contato">Contato</a></li>
    <li><a href="#agradecimentos">Agradecimentos</a></li>
  </ol>
</details>

## Sobre o projeto

![Três quadros gerados pelo ClipScript, com ícone, título e legenda][product-screenshot]

O ClipScript recebe um áudio ou um vídeo falado em português, transcreve a fala e entrega um MP4 pronto para publicar. Ele funciona de quatro formas:

| Entrada | Resultado |
|---|---|
| **Áudio** | Vídeo vertical 1080x1920 com fundo em movimento, ícones, títulos e legendas. A IA escolhe os títulos e os ícones; o Python desenha cada quadro. |
| **Vídeo** | O vídeo original na tela inteira, com legendas e gráficos por cima. A IA escreve a composição em HTML, CSS e GSAP, que é validada antes do render. |
| **Link de um vídeo de exemplo** | Um vídeo novo sobre o mesmo tema: a IA escreve um roteiro original, a sua voz clonada faz a narração e cenas animadas acompanham a fala. |
| **Roteiros da semana** | Sete vídeos animados, narrados com a sua voz, a partir de um arquivo da sua pasta do Google Drive, salvos na mesma pasta. Podem ser criados sozinhos, toda semana. |

Em todos os casos, a palavra falada fica em destaque na legenda. A voz é tratada para soar menos abafada e com volume constante.

Nos vídeos narrados, cada cena é desenhada e animada por código. A IA escolhe, para cada trecho da fala, um entre 12 desenhos, a cor, as pessoas e os textos curtos. Ela também escolhe a emoção de cada frase e o clima da música. Movimento, legenda, efeitos sonoros e mixagem são feitos pelo ClipScript. A música vem do [Coverr](https://coverr.co).

A transcrição e a clonagem da voz são feitas na sua máquina. O texto transcrito é enviado à API da OpenAI e, em entradas de vídeo, também algumas imagens do resultado. O Coverr só fornece a música: nada do roteiro é enviado a ele.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

### Tecnologias

* [![Python][Python]][Python-url]
* [![LangGraph][LangGraph]][LangGraph-url]
* [![OpenAI][OpenAI]][OpenAI-url]
* [![FFmpeg][FFmpeg]][FFmpeg-url]
* [![Docker][Docker]][Docker-url]
* [![GSAP][GSAP]][GSAP-url]

Também usa [faster-whisper](https://github.com/SYSTRAN/faster-whisper) na transcrição, [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) na voz, [yt-dlp](https://github.com/yt-dlp/yt-dlp) nos links, [FastAPI](https://fastapi.tiangolo.com/) na API, [Next.js](https://nextjs.org/) e [Three.js](https://threejs.org/) na página, [Pillow](https://python-pillow.org/) no desenho dos vídeos a partir de áudio e [HyperFrames](https://www.npmjs.com/package/hyperframes) nas animações.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Como começar

### Pré-requisitos

* [Docker](https://docs.docker.com/get-started/get-docker/) no Linux ou na WSL. A imagem ocupa cerca de 5 GB e já inclui Python, Node.js, FFmpeg, Chromium e as fontes.
* Uma chave da [API da OpenAI](https://platform.openai.com/api-keys). Cada vídeo gerado consome créditos.
* Opcional: uma chave da [API do Coverr](https://coverr.co/developers), para a música dos vídeos narrados.

### Instalação

1. Clone o repositório:
   ```sh
   git clone https://github.com/ayslans/ClipScript.git
   cd ClipScript
   ```
2. Crie o arquivo de configuração e preencha `OPENAI_API_KEY`:
   ```sh
   cp backend/.env.example backend/.env
   ```
3. Construa a imagem e crie a pasta de resultados:
   ```sh
   docker build -t clipscript backend
   mkdir -p backend/jobs backend/voices
   ```

Os arquivos `.env` e `.env.jwt` e as pastas `jobs/` e `voices/` estão no `.gitignore`. Nunca publique as suas chaves.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Uso

### Pela página

1. Aceite os termos do [Pocket TTS](https://huggingface.co/kyutai/pocket-tts), crie um token de leitura no Hugging Face e preencha `HF_TOKEN` no `.env`.
2. Grave de 10 a 15 segundos de fala contínua, em lugar silencioso, e crie o perfil da sua voz. Basta fazer isso uma vez:
   ```sh
   docker run --rm --env-file backend/.env \
     -v clipscript-models:/models \
     -v "$PWD/backend/voices:/app/voices" \
     -v /caminho/da/pasta:/in:ro \
     clipscript --criar-voz /in/voz.mp3
   ```
3. No Windows, com o [Google Drive para computador](https://www.google.com/drive/download/) aberto, monte na WSL a pasta dos roteiros e dos vídeos. O comando instala um serviço que confere a montagem a cada minuto:
   ```sh
   sudo infra/wsl/instalar.sh 'G:\Meu Drive\CSPrompts'
   ```
4. Crie o acesso à API, com uma senha de pelo menos 12 caracteres. O arquivo fica fora do Git:
   ```sh
   read -rsp "Senha: " S; printf "API_JWT_SECRET=%s\nAPI_USER=admin\nAPI_PASSWORD='%s'\n" "$(openssl rand -hex 32)" "$S" > backend/.env.jwt; unset S
   ```
   Evite aspas simples e barra invertida na senha.
5. Para ter música, crie uma chave na [API do Coverr](https://coverr.co/developers) e preencha `COVERR_API_KEY` no `.env`. Sem ela, os vídeos saem sem música.
6. Suba a API e a página. Os contêineres só iniciam depois dos passos 3 e 4:
   ```sh
   docker compose up -d --build
   ```
7. Abra http://localhost:3000. Escolha os [roteiros da semana](#vídeos-da-semana) ou cole o link de um vídeo público do YouTube, Instagram ou TikTok, de até 10 minutos.

A página acompanha cada etapa e, no fim, mostra o vídeo e o roteiro. Do exemplo só é aproveitado o tema: nenhuma imagem ou som dele entra no resultado. Use links de acordo com os termos de cada plataforma.

A página e a API ficam acessíveis apenas no seu computador. A página abre sem login: não publique as portas na internet. Para usar o Swagger, entre em http://localhost:8000/login; o acesso dura uma hora. Para enviar o token como Bearer nas chamadas, clique em "Authorize" e informe o mesmo usuário e senha.

### Vídeos da semana

1. Coloque na pasta do Google Drive o arquivo `SEMANANEWROTEIROCOMPLETO.md`, em UTF-8. Cada roteiro começa com o número, em sequência, e o título. Uma linha `---` encerra o roteiro:
   ```md
   1) Três hábitos para estudar melhor
   Gancho: Você estuda muito e lembra pouco?
   Desenvolvimento: Faça pausas curtas e explique o tema em voz alta.
   CTA: Salve este vídeo para a próxima prova.
   ---
   2) Como organizar a semana
   Comece pela tarefa mais importante.
   ```
2. Na página, leia o texto de cada roteiro e marque sete. A ordem da escolha define o número de cada vídeo.
3. Clique em "Gerar 7 vídeos". Eles são criados um por vez e salvos na pasta como `SEMANANEW0.mp4` a `SEMANANEW6.mp4`.

Texto pronto é falado como está, sem os rótulos, links, emojis e trechos entre colchetes. Se o Desenvolvimento for uma orientação de produção, como "mostre três exemplos", a IA o transforma em fala, sem mudar o Gancho nem o CTA, e a página avisa para você conferir. Cada roteiro pode ter até 300 palavras. Um número que a voz possa ler errado, como "24/7" ou "R$ 2 milhões", precisa ser escrito por extenso. A voz lê bem "DM" e "IA"; evite outras siglas, como "CRM" e "PDF".

Ao gerar uma nova semana, os vídeos anteriores vão para a pasta `SEMANA-ANTERIOR`, que guarda só a última semana. Um vídeo que falha é refeito uma vez, sozinho. Se a pasta estiver indisponível, o vídeo fica guardado e é salvo depois, sem nova geração.

No plano gratuito, o Coverr exige o texto "Videos by Coverr (coverr.co)" na descrição de cada publicação com música dele. A página do vídeo mostra o texto para copiar.

#### Produção automática

Com `PRODUCAO_AUTOMATICA=1` no `.env`, basta deixar o arquivo na pasta: em até 20 minutos, os sete primeiros roteiros válidos entram na fila, na ordem do arquivo. O ClipScript cria uma leva por semana, de segunda a domingo, e nunca repete o mesmo conteúdo. Cada leva usa créditos da OpenAI. O computador, a WSL e o Google Drive precisam estar ligados.

Para testar sem mexer nos vídeos da semana, coloque até três roteiros em um arquivo `NEW.md` na pasta e rode, sem vídeo em criação:

```sh
docker compose exec api /opt/venv/bin/python -m app.cli --teste
```

Os vídeos são salvos como `TESTE0.mp4` a `TESTE2.mp4`.

### Pela linha de comando

Informe a pasta em que está a gravação e o nome do arquivo:

```sh
docker run --rm --shm-size=1g --env-file backend/.env \
  -v clipscript-models:/models \
  -v "$PWD/backend/jobs:/app/jobs" \
  -v /caminho/da/pasta:/in:ro \
  clipscript /in/voz.mp3
```

Para narrar com a sua voz a partir de um link, use o contêiner da API, com os serviços ligados:

```sh
docker compose exec api /opt/venv/bin/python -m app.cli --narrar "https://..."
```

Esse comando não passa pela fila da página. Use-o quando não houver vídeo em criação.

Nos dois casos, o vídeo fica em `backend/jobs/<id>/output/output_final.mp4`. A primeira execução demora mais, porque baixa os modelos.

| Variável do `.env` | Padrão | Função |
|---|---|---|
| `OPENAI_API_KEY` | obrigatória | Chave da API da OpenAI |
| `LLM_MODEL` | `gpt-6.1-terra` | Modelo que planeja as cenas |
| `COVERR_API_KEY` | opcional | Chave da API do Coverr, só para a música |
| `PRODUCAO_AUTOMATICA` | desligada | Com `1`, cria os vídeos quando o arquivo da semana chega à pasta |
| `HF_TOKEN` | opcional | Token do Hugging Face, só para criar o perfil de voz |
| `WHISPER_MODEL` | `medium` | Modelo de transcrição; `small` é mais rápido e menos preciso. No Docker Compose, é sempre `small` |

Se a conexão com a OpenAI cair, o ClipScript espera e repete só a etapa interrompida, por até 12 minutos de espera, sem refazer a narração. Se a OpenAI aceitar os pedidos e não responder, pode levar cerca de uma hora até o vídeo falhar. Reiniciar o computador ou o servidor ainda recomeça o vídeo.

Cada frase da narração é conferida e refeita se pular ou repetir trechos. Clone apenas a sua própria voz: o perfil fica em `backend/voices/`, fora do Git.

Para ajustar o resultado:

* **Vídeos narrados:** desenhos em [`layouts.py`](backend/app/agent/drawings/layouts.py), emoção da voz em [`emotion.py`](backend/app/agent/tools/emotion.py) e som em [`effects.py`](backend/app/agent/tools/effects.py).
* **Vídeos a partir de áudio:** cores, tamanhos e posições em [`scene_renderer.py`](backend/app/agent/tools/scene_renderer.py).
* **Gráficos sobre vídeo:** guia visual em [`DESIGN.md`](backend/config/DESIGN.md).
* **Tratamento da voz:** `VOICE_FILTER` em [`ffmpeg.py`](backend/app/agent/tools/ffmpeg.py).

Depois de alterar um desses arquivos, construa a imagem de novo.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Próximos passos

- [x] Vídeo a partir de áudio, desenhado em Python
- [x] Voz tratada, com volume constante
- [x] Narração com a voz clonada
- [x] Página para criar vídeos a partir de links
- [x] Vídeos da semana salvos na pasta do Google Drive
- [x] API e Swagger com login
- [x] Vídeos narrados com animação por código, emoção na voz, efeitos e música
- [x] Produção automática do arquivo semanal
- [ ] Prova com uma semana inteira
- [ ] Evitar palavras isoladas na segunda linha da legenda
- [ ] Limitar o tamanho dos títulos e a duração mínima da última cena
- [ ] Teste automático do fluxo completo com vídeo de entrada

Veja as [issues abertas](https://github.com/ayslans/ClipScript/issues) para acompanhar sugestões e problemas conhecidos.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Como contribuir

Sugestões, relatos de problema, documentação e código são bem-vindos. O passo a passo, os testes e o acordo de contribuição estão em [`CONTRIBUTING.md`](CONTRIBUTING.md). A participação segue o [Código de Conduta](CODE_OF_CONDUCT.md).

<a href="https://github.com/ayslans/ClipScript/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=ayslans/ClipScript" alt="Pessoas que contribuíram com o projeto" />
</a>

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Licença

Distribuído sob a licença MIT. Veja o arquivo [`LICENSE`](LICENSE).

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Contato

[@ayslans](https://github.com/ayslans) no GitHub

Link do projeto: [https://github.com/ayslans/ClipScript](https://github.com/ayslans/ClipScript)

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Agradecimentos

* [Best-README-Template](https://github.com/othneildrew/Best-README-Template), modelo deste README
* [Pocket TTS](https://huggingface.co/kyutai/pocket-tts), da Kyutai, modelo de voz sob licença CC BY 4.0
* [Coverr](https://coverr.co), origem da música dos vídeos narrados
* [Inter](https://rsms.me/inter/), fonte dos textos
* [Font Awesome](https://fontawesome.com/v4/), ícones

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

[contributors-shield]: https://img.shields.io/github/contributors/ayslans/ClipScript.svg?style=for-the-badge
[contributors-url]: https://github.com/ayslans/ClipScript/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/ayslans/ClipScript.svg?style=for-the-badge
[forks-url]: https://github.com/ayslans/ClipScript/network/members
[stars-shield]: https://img.shields.io/github/stars/ayslans/ClipScript.svg?style=for-the-badge
[stars-url]: https://github.com/ayslans/ClipScript/stargazers
[issues-shield]: https://img.shields.io/github/issues/ayslans/ClipScript.svg?style=for-the-badge
[issues-url]: https://github.com/ayslans/ClipScript/issues
[license-shield]: https://img.shields.io/github/license/ayslans/ClipScript.svg?style=for-the-badge
[license-url]: https://github.com/ayslans/ClipScript/blob/main/LICENSE
[product-screenshot]: docs/images/exemplo.png
[Python]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[Python-url]: https://www.python.org/
[LangGraph]: https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langgraph&logoColor=white
[LangGraph-url]: https://github.com/langchain-ai/langgraph
[OpenAI]: https://img.shields.io/badge/OpenAI-412991?style=for-the-badge
[OpenAI-url]: https://platform.openai.com/
[FFmpeg]: https://img.shields.io/badge/FFmpeg-007808?style=for-the-badge&logo=ffmpeg&logoColor=white
[FFmpeg-url]: https://ffmpeg.org/
[Docker]: https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white
[Docker-url]: https://www.docker.com/
[GSAP]: https://img.shields.io/badge/GSAP-0AE448?style=for-the-badge&logo=gsap&logoColor=black
[GSAP-url]: https://gsap.com/
