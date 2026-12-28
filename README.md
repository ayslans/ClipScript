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

O ClipScript recebe um áudio ou um vídeo falado em português, transcreve a fala e entrega um MP4 pronto para publicar. Ele funciona de duas formas:

| Entrada | Resultado |
|---|---|
| **Áudio** | Vídeo vertical 1080x1920 com fundo em movimento, ícones, títulos e legendas. A IA escolhe os títulos e os ícones; o Python desenha cada quadro. |
| **Vídeo** | O vídeo original na tela inteira, com legendas e gráficos por cima. A IA escreve a composição em HTML, CSS e GSAP, que é validada antes do render. |

Nos dois casos, a palavra falada fica em destaque na legenda e a voz recebe um reverb leve.

A transcrição é feita na sua máquina. O texto transcrito é enviado à API da OpenAI e, em entradas de vídeo, também algumas imagens do resultado.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

### Tecnologias

* [![Python][Python]][Python-url]
* [![LangGraph][LangGraph]][LangGraph-url]
* [![OpenAI][OpenAI]][OpenAI-url]
* [![FFmpeg][FFmpeg]][FFmpeg-url]
* [![Docker][Docker]][Docker-url]
* [![GSAP][GSAP]][GSAP-url]

Também usa [faster-whisper](https://github.com/SYSTRAN/faster-whisper) na transcrição, [Pillow](https://python-pillow.org/) no desenho dos quadros e [HyperFrames](https://www.npmjs.com/package/hyperframes) nas composições sobre vídeo.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Como começar

### Pré-requisitos

* [Docker](https://docs.docker.com/get-started/get-docker/) no Linux ou na WSL. A imagem ocupa cerca de 3 GB e já inclui Python, Node.js, FFmpeg, Chromium e as fontes.
* Uma chave da [API da OpenAI](https://platform.openai.com/api-keys). Cada vídeo gerado consome créditos.

### Instalação

1. Clone o repositório:
   ```sh
   git clone https://github.com/ayslans/ClipScript.git
   cd ClipScript
   ```
2. Crie o arquivo de configuração e preencha `OPENAI_API_KEY`:
   ```sh
   cp automator-agent/.env.example automator-agent/.env
   ```
3. Construa a imagem e crie a pasta de resultados:
   ```sh
   docker build -t clipscript automator-agent
   mkdir -p automator-agent/jobs
   ```

O `.env` e a pasta `jobs/` estão no `.gitignore`. Nunca publique a sua chave.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Uso

Informe a pasta em que está a gravação e o nome do arquivo:

```sh
docker run --rm --shm-size=1g --env-file automator-agent/.env \
  -v clipscript-models:/models \
  -v "$PWD/automator-agent/jobs:/app/jobs" \
  -v /caminho/da/pasta:/in:ro \
  clipscript /in/voz.mp3
```

O vídeo fica em `automator-agent/jobs/<id>/output/output_final.mp4`. A primeira execução demora mais, porque baixa o modelo de transcrição.

| Variável do `.env` | Padrão | Função |
|---|---|---|
| `OPENAI_API_KEY` | obrigatória | Chave da API da OpenAI |
| `LLM_MODEL` | `gpt-6.1-terra` | Modelo que planeja as cenas |
| `WHISPER_MODEL` | `medium` | Modelo de transcrição; `small` é mais rápido e menos preciso |

Para ajustar o resultado:

* **Vídeos a partir de áudio:** cores, tamanhos e posições em [`python_render_tools.py`](automator-agent/scripts/python_render_tools.py).
* **Gráficos sobre vídeo:** guia visual em [`DESIGN.md`](automator-agent/config/DESIGN.md).
* **Reverb da voz:** `REVERB_GAIN` em [`ffmpeg_tools.py`](automator-agent/scripts/ffmpeg_tools.py).

Depois de alterar um desses arquivos, construa a imagem de novo.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Próximos passos

- [x] Vídeo a partir de áudio, desenhado em Python
- [x] Reverb na voz
- [ ] Evitar palavras isoladas na segunda linha da legenda
- [ ] Limitar o tamanho dos títulos e a duração mínima da última cena
- [ ] Teste automático do fluxo completo

Veja as [issues abertas](https://github.com/ayslans/ClipScript/issues) para acompanhar sugestões e problemas conhecidos.

<p align="right">(<a href="#readme-top">voltar ao topo</a>)</p>

## Como contribuir

Sugestões são bem-vindas. Abra uma issue ou envie um pull request:

1. Faça um fork do projeto
2. Crie um branch (`git checkout -b minha-melhoria`)
3. Rode os testes:
   ```sh
   docker build -t clipscript automator-agent
   docker run --rm -v "$PWD/automator-agent/tests:/app/tests:ro" --entrypoint bash clipscript -c \
     '/opt/venv/bin/pip install -q --target /tmp/pt pytest && PYTHONPATH=/tmp/pt /opt/venv/bin/python -m pytest -q -p no:cacheprovider tests'
   ```
4. Faça o commit (`git commit -m 'Descreve a melhoria'`)
5. Envie o branch (`git push origin minha-melhoria`) e abra o pull request

As regras de arquitetura e estilo estão no [`CLAUDE.md`](CLAUDE.md).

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
