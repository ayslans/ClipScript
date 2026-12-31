# Documentação de UX: ClipScript
**Versão:** 1.5.0 · **Data:** 2026-12-31
**Design system:** [artefato no Claude](https://claude.ai/artifact/8mjYzyt2P3wCi8CJHdpMrF), privado do dono; o conteúdo completo está em [design-system.md](design-system.md)

| Documento | Conteúdo |
|---|---|
| [Levantamento de requisitos](levantamento-de-requisitos.md) | Problema, visão, perfis, modelo conceitual e funcionalidades |
| [Protopersonas](protopersonas.md) | Uma por perfil, com o questionário completo |
| [Histórias de usuário](historias-de-usuario.md) | HU01 a HU23, por funcionalidade |
| [Classificação de funcionalidades](classificacao-de-funcionalidades.md) | Critérios de aceitação de cada história, com a sua classe |
| [Requisitos funcionais](requisitos-funcionais.md) | RF01 a RF91, com histórias e situação |
| [Blueprint](blueprint.md) | Jornadas da semana e do link, em cinco camadas |
| [Design system](design-system.md) | Cores, tipografia, componentes, padrões de tela e pendências |
| [Como contribuir](../../CONTRIBUTING.md) | Passo a passo, testes e ligação com a documentação de UX |
| [Código de Conduta](../../CODE_OF_CONDUCT.md) | Padrões de convivência e canal privado para relatos |
| [ICLA](../../ICLA.md) e [CCLA](../../CCLA.md) | Acordos de contribuição para pessoas físicas e jurídicas |

## Perguntas em aberto

### Produto e perfis
1. Os dois perfis, Criador de conteúdo e Operador da instalação, representam o público desejado?
2. Quem instala o ClipScript e cria a voz para um Criador de conteúdo que não usa o terminal?
3. A página deve abrir também no celular? Hoje o acesso é só no próprio computador.
4. A estimativa de custo por vídeo e a verificação do ambiente, desejos da segunda protopersona, devem virar histórias?
5. As sugestões HU15, HU16 e HU17 entram no produto? Em que ordem?

### Critérios em discussão
6. HU01: a página deve usar também o modelo de transcrição definido no `.env`?
7. HU02: o sistema deve pedir confirmação antes de substituir um perfil de voz existente?
8. HU02: o terminal deve pedir a confirmação de que a voz é da própria pessoa?
9. HU04: a página deve aceitar também áudio ou vídeo gravado?
10. HU08: a nova tentativa deve reaproveitar o roteiro já escrito?
11. HU15: a revisão do roteiro deve ser exigida em todos os vídeos?
12. HU15: a fila deve ser liberada para outros vídeos enquanto um roteiro aguarda revisão?
13. HU16: a exclusão deve apagar também os arquivos do vídeo no computador?
14. HU16: deve ser possível excluir um vídeo na fila ou em criação?
15. HU17: deve ser possível gravar a voz direto no navegador?
16. HU17: deve ser possível substituir pela página um perfil de voz existente?

### Contribuição
17. Os textos do ICLA e do CCLA são modelos adaptados. Quem fará a revisão jurídica antes do primeiro aceite?

## Histórico

| Versão | Data | Mudança |
|---|---|---|
| 1.5.0 | 2026-12-31 | Entra RF92 (repetição da etapa quando a conexão com a OpenAI cai), em HU08 e HU22 |
| 1.4.1 | 2026-12-30 | A HU21 e a HU23 passam a constar como provadas com três vídeos completos de teste |
| 1.4.0 | 2026-12-30 | A HU21 passa de cenas reais a cenas animadas por código. Entram HU22 (produção automática) e HU23 (narração com emoção, efeitos e música), com RF84 a RF91. RF01, RF04, RF69, RF72, RF78, RF81, RF82 e RF83 foram ajustados |
| 1.3.0 | 2026-12-29 | As cenas passam a vir do Pixabay e, na falta, do Coverr, no lugar do Pexels. Entram RF82 e RF83; RF01 e HU21 foram ajustados |
| 1.2.0 | 2026-12-29 | Entra a HU21 (cenas reais nos vídeos narrados), com RF78 a RF81, implementada no código e ainda sem prova com um vídeo completo e o Pexels. O tratamento da voz substitui o reverb em RF26 e RF57. RF01, RF04, RF25, RF28, RF29 e RF55 foram ajustados ao novo visual |
| 1.1.0 | 2026-12-29 | HU18 passa a ser a gravação dos vídeos na pasta do Google Drive; entram HU19 (vídeos da semana) e HU20 (API com login), com RF68 a RF77 redefinidos |
| 1.0.0 | 2026-12-29 | Primeira versão do pacote de UX, com CONTRIBUTING, Código de Conduta, ICLA e CCLA na raiz |
