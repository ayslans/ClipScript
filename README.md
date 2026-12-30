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
| **Link de um vídeo de exemplo** | Um vídeo novo sobre o mesmo tema: a IA escreve um roteiro original, a sua voz clonada faz a narração e cenas reais acompanham a fala. |
| **Roteiros da semana** | Sete vídeos com cenas reais, narrados com a sua voz e com o texto exato de um arquivo da sua pasta do Google Drive, salvos na mesma pasta. |

Em todos os casos, a palavra falada fica em destaque na legenda. A voz é tratada para soar menos abafada e com volume constante.

Nos vídeos narrados, a IA escolhe um termo de busca para cada trecho da fala. O [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) 1.3.14, um projeto aberto sob licença MIT, monta as cenas em 1080x1920, na ordem da fala. O ClipScript busca cada cena no [Pixabay](https://pixabay.com) e, quando ele não tem uma que sirva, no [Coverr](https://coverr.co). O MoneyPrinterTurbo roda em um contêiner próprio, chamado aqui de motor. A legenda é desenhada pelo ClipScript, com o texto do roteiro.

As cenas reais já estão no código, com testes automáticos. Falta a prova com um vídeo completo e cenas dos dois bancos.

A transcrição e a clonagem da voz são feitas na sua máquina. O texto transcrito é enviado à API da OpenAI e, em entradas de vídeo, também algumas imagens do resultado. O Pixabay e o Coverr recebem só os termos de busca.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

### Tecnologias

* [![Python][Python]][Python-url]
* [![LangGraph][LangGraph]][LangGraph-url]
* [![OpenAI][OpenAI]][OpenAI-url]
* [![FFmpeg][FFmpeg]][FFmpeg-url]
* [![Docker][Docker]][Docker-url]
* [![GSAP][GSAP]][GSAP-url]

Também usa [faster-whisper](https://github.com/SYSTRAN/faster-whisper) na transcrição, [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) na voz, [yt-dlp](https://github.com/yt-dlp/yt-dlp) nos links, [FastAPI](https://fastapi.tiangolo.com/) na API, [Next.js](https://nextjs.org/) e [Three.js](https://threejs.org/) na página, [Pillow](https://python-pillow.org/) no desenho dos quadros e das legendas, [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) nas cenas reais e [HyperFrames](https://www.npmjs.com/package/hyperframes) nas composições sobre vídeo.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Como começar

### Pré-requisitos

* [Docker](https://docs.docker.com/get-started/get-docker/) no Linux ou na WSL. A imagem ocupa cerca de 5 GB e já inclui Python, Node.js, FFmpeg, Chromium e as fontes.
* Uma chave da [API da OpenAI](https://platform.openai.com/api-keys). Cada vídeo gerado consome créditos.
* Para os vídeos narrados, uma chave da [API do Pixabay](https://pixabay.com/api/docs/) e uma da [API do Coverr](https://coverr.co/developers).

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

Os arquivos `.env`, `.env.jwt` e `.env.motor` e as pastas `jobs/` e `voices/` estão no `.gitignore`. Nunca publique as suas chaves.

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
5. Crie as suas chaves na [API do Pixabay](https://pixabay.com/api/docs/) e na [API do Coverr](https://coverr.co/developers). O comando pede as duas, grava no `.env` e gera a `MOTOR_KEY`, que protege a conversa entre a API e o motor. Os arquivos ficam fora do Git:
   ```sh
   read -rsp "Chave do Pixabay: " P; echo; read -rsp "Chave do Coverr: " C; echo
   printf "\nPIXABAY_API_KEY=%s\nCOVERR_API_KEY=%s\n" "$P" "$C" >> backend/.env; unset P C
   printf "MOTOR_KEY=%s\n" "$(openssl rand -hex 32)" > backend/.env.motor
   ```
   Sem `backend/.env.motor`, o Docker Compose não sobe nenhum serviço.
6. Suba a API, a página e o motor. Os contêineres só iniciam depois dos passos 3, 4 e 5. Na primeira vez, a imagem do motor é baixada do GitHub Container Registry:
   ```sh
   docker compose up -d --build
   ```
7. Abra http://localhost:3000. Escolha os [roteiros da semana](#vídeos-da-semana) ou cole o link de um vídeo público do YouTube, Instagram ou TikTok, de até 10 minutos.

A página acompanha cada etapa e, no fim, mostra o vídeo e o roteiro. Do exemplo só é aproveitado o tema: nenhuma imagem ou som dele entra no resultado. Use links de acordo com os termos de cada plataforma.

A página e a API ficam acessíveis apenas no seu computador. O motor não publica porta: só a API fala com ele. A página abre sem login: não publique as portas na internet. Para usar o Swagger, entre em http://localhost:8000/login; o acesso dura uma hora. Para enviar o token como Bearer nas chamadas, clique em "Authorize" e informe o mesmo usuário e senha.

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

A voz fala exatamente o texto mostrado na página, sem os rótulos, links, emojis e trechos entre colchetes. Cada roteiro pode ter até 300 palavras. Um número que a voz possa ler errado, como "24/7" ou "R$ 2 milhões", precisa ser escrito por extenso.

Ao gerar uma nova semana, os vídeos `SEMANANEW` anteriores saem da pasta e continuam na página. Se a pasta estiver indisponível, o vídeo fica guardado e é salvo depois, sem nova geração.

Cada semana deve usar cerca de 100 buscas. É uma estimativa, ainda sem medição. O Pixabay aceita 100 por minuto, e o plano gratuito do Coverr, 50 por hora. Se um trecho ficar sem cena nos dois, o vídeo usa outra cena do assunto mais próximo.

No plano gratuito, o Coverr exige o texto "Videos by Coverr (coverr.co)" na descrição de cada publicação com cenas dele. A página do vídeo avisa quando ele é necessário. O Pixabay não exige crédito.

### Pela linha de comando

Informe a pasta em que está a gravação e o nome do arquivo:

```sh
docker run --rm --shm-size=1g --env-file backend/.env \
  -v clipscript-models:/models \
  -v "$PWD/backend/jobs:/app/jobs" \
  -v /caminho/da/pasta:/in:ro \
  clipscript /in/voz.mp3
```

Para narrar com a sua voz a partir de um link, use o contêiner da API, com os serviços ligados. O motor só existe na rede do Docker Compose:

```sh
docker compose exec api /opt/venv/bin/python -m app.cli --narrar "https://..."
```

Esse comando não passa pela fila da página. Use-o quando não houver vídeo em criação.

Nos dois casos, o vídeo fica em `backend/jobs/<id>/output/output_final.mp4`. A primeira execução demora mais, porque baixa os modelos.

| Variável do `.env` | Padrão | Função |
|---|---|---|
| `OPENAI_API_KEY` | obrigatória | Chave da API da OpenAI |
| `LLM_MODEL` | `gpt-6.1-terra` | Modelo que planeja as cenas |
| `PIXABAY_API_KEY` | esta ou a do Coverr nos vídeos narrados | Chave da API do Pixabay, primeira fonte das cenas |
| `COVERR_API_KEY` | esta ou a do Pixabay nos vídeos narrados | Chave da API do Coverr, usada quando o Pixabay não tem a cena ou está sem chave |
| `HF_TOKEN` | opcional | Token do Hugging Face, só para criar o perfil de voz |
| `WHISPER_MODEL` | `medium` | Modelo de transcrição; `small` é mais rápido e menos preciso. No Docker Compose, é sempre `small` |

| Variável do `.env.motor` | Padrão | Função |
|---|---|---|
| `MOTOR_KEY` | obrigatória nos vídeos narrados | Chave interna entre a API e o motor, com 32 caracteres ou mais |

Cada frase da narração é conferida e refeita se pular ou repetir trechos. Clone apenas a sua própria voz: o perfil fica em `backend/voices/`, fora do Git.

Para ajustar o resultado:

* **Vídeos a partir de áudio e legenda dos vídeos narrados:** cores, tamanhos e posições em [`scene_renderer.py`](backend/app/agent/tools/scene_renderer.py).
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
- [x] Cenas reais nos vídeos narrados, no código
- [ ] Prova das cenas reais com um vídeo completo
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
* [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo), motor que monta as cenas, sob licença MIT
* [Pixabay](https://pixabay.com) e [Coverr](https://coverr.co), origem dos vídeos usados nas cenas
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
