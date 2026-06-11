# YouTube Downloader Smart (Full-Stack)

Bem-vindo ao projeto do YouTube Downloader! Este utilitário foi inicialmente construído como um script de desktop (CustomTkinter) e está em processo de migração para uma arquitetura **Full-Stack moderna**, adequada para níveis Júnior/Pleno no mercado de desenvolvimento de software.

## 🚀 O que estamos construindo?

Este projeto separa a lógica de extração (Python) da interface com o usuário (Web), utilizando frameworks modernos e boas práticas de engenharia de software, garantindo um código escalável, testável e impressionante para qualquer currículo.

O processo de desenvolvimento está dividido em 3 grandes etapas:

### Etapa 1: Backend em Python (FastAPI)
Transformar a lógica pesada em uma **API RESTful** que roda em um servidor.
- **Tecnologia**: `FastAPI` (com `uvicorn` e `yt-dlp`).
- **O que será feito**: 
  - Extrair a classe inteligente de download (`YouTubeDownloader`) do antigo script desktop.
  - Criar rotas `/analyze` e `/download` que recebem as requisições da Web e devolvem as informações em formato JSON.
  - Criar comunicação em tempo real (como SSE - Server-Sent Events ou WebSockets) para transmitir a barra de progresso do terminal direto para a página Web.

### Etapa 2: Frontend Web (React + Vite)
Criar uma interface super rápida e reativa usando o framework front-end mais popular do mercado.
- **Tecnologia**: `React` gerado via `Vite` (com CSS Puro/Vanilla para garantir máxima customização).
- **O que será feito**:
  - Replicar o design elegante em "Modo Escuro" com cantos arredondados que existia na versão Desktop.
  - Fazer os componentes de Input, Dropdown e Botões se comunicarem com a API FastAPI no Backend via `fetch()`.
  - Exibir a barra de progresso na tela em tempo real, mantendo a responsividade do navegador.

### Etapa 3: Testes Automatizados (Quality Assurance)
Garantir que a lógica principal não quebre com atualizações futuras, implementando o padrão de testes automatizados exigidos nas empresas de tecnologia.
- **Tecnologia**: `Pytest`.
- **O que será feito**:
  - Configurar uma suíte de testes.
  - Escrever funções de teste para garantir que funções críticas (como formatar tempo, limpar nomes de arquivos ou simular respostas de API) funcionem perfeitamente.

---

## 🛠️ Como rodar o projeto localmente (Em breve)

*(As instruções de inicialização do Backend e do Frontend serão adicionadas aqui assim que as respectivas etapas estiverem concluídas).*

## 👨‍💻 Autor
Criado por **Lucas Kikkawa**, versão 1.5.

> **Nota:** Este projeto foi refatorado e guiado com a assistência da inteligência artificial **Gemini 3.1 Pro (Low)**.
