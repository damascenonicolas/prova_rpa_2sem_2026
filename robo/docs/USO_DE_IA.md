# Registro de Uso de IA

Este documento registra os usos relevantes de assistentes de IA durante o desenvolvimento, a depuração e a revisão do projeto de RPA, mantendo a responsabilidade pela compreensão e pela explicação do código na avaliação.

## 1. Leitura das regras do repositório, enunciado e ordem das etapas
- **Ferramenta:** Claude
- **Pergunta feita:** Como funcionam as regras de uso de IA do repositório, o que pede o enunciado e qual é a ordem das etapas do projeto?
- **O que aproveitei:** Compreendi as restrições de tutoria, a exigência de manter este registro em `docs/USO_DE_IA.md` e a sequência prevista para as etapas.

## 2. Diagnóstico de logs, ID no ERP e estrutura inicial do CLI e do desktop
- **Ferramenta:** Gemini
- **Pergunta feita:** Por que os registros de lote apareciam sem ID no ERP, como ajustar `main.py` (`tudo` e `--limpar-estado`) e como estruturar `modules/desktop.py` com foco, formatação e evidências?
- **O que aproveitei:** Identifiquei o mapeamento de `id_pagamento` na leitura de `lote_resultado.csv` e utilizei sugestões de código para `main.py` e `modules/desktop.py`, revisando os pontos pendentes de formatação, tratamento de janela e execução.

## 3. Estado do Git e preparação do registro de uso de IA
- **Ferramenta:** Gemini
- **Pergunta feita:** Qual o estado atual do repositório no Git e como redigir o registro de uso de IA antes do commit e push?
- **O que aproveitei:** Verifiquei os arquivos modificados e não rastreados no Git e organizei este rascunho para abrir, revisar e salvar no VS Code.