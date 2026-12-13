# Registro de Uso de Inteligência Artificial (IA)

## 1. Gemini — Sugestões de código para `main.py` e `desktop.py` e ajuste de `id_pagamento` em `erp.py`
- **Ferramenta:** Gemini
- **Pergunta feita:** Pedi sugestões de código para `main.py` e `modules/desktop.py` dentro do fluxo do robô e para ajustar `id_pagamento` em `modules/erp.py`.
- **O que foi aproveitado:** Utilizei sugestões de código para `main.py` e `modules/desktop.py` e o ajuste de `id_pagamento` em `modules/erp.py`, revisando os trechos no contexto do projeto e testando com `pytest`.

## 2. Gemini — Diagnóstico de `ModuleNotFoundError` no `pytest` e orientação para atualizar `tests/test_faturas.py`
- **Ferramenta:** Gemini
- **Pergunta feita:** Mostrei o erro de coleta do `pytest` (`No module named 'modules'`, `'config'` e `'config.logger'`) e perguntei como resolver a coleta e o que ajustar em `tests/test_faturas.py` em relação às funções atuais de `modules/faturas.py`.
- **O que foi aproveitado:** Usei `python -m pytest` (e a configuração de `sys.path` via `conftest.py`) para resolver o caminho da pasta `robo`, seguindo as instruções do Gemini sobre como alinhar `tests/test_faturas.py` para cobrir `_somente_digitos`, `_formatar_documento`, `_mascarar_email`, `_parse_valor_monetario` e `_normalizar_data`.

## 3. Gemini — Instruções para cotação paralela, mascaramento e formatação em `modules/faturas.py`
- **Ferramenta:** Gemini
- **Pergunta feita:** Pedi instruções de como estruturar e corrigir `modules/faturas.py` para consulta paralela de cotações, isolamento de falhas de cotação em pendências, mascaramento de e-mail em logs e formatação monetária no Excel.
- **O que foi aproveitado:** Segui as instruções e exemplos do Gemini para implementar `_buscar_cotacoes_paralelas` e `_obter_cotacoes` (com `asyncio.gather` e `run_in_executor`), `_mascarar_email`, envio de falhas de câmbio para `pendencias` (`FALHA_COTACAO:<MOEDA>`) e `number_format = "#,##0.00"` em `_escrever_planilha_relatorio`. As regras de negócio do domínio (extração de campos, pendências de arquivo/fornecedor/campo ausente, anomalias e consolidação por fornecedor) foram revisadas e validadas com `python -m pytest` e `python main.py faturas`.

## 4. Claude — Passo a passo do projeto, regras de uso de IA e avaliação de 0 a 10
- **Ferramenta:** Claude
- **Pergunta feita:** Utilizei o Claude para entender o melhor passo a passo do projeto e o que poderia ou não fazer com a IA, e, de acordo com os resultados, perguntava uma nota de 0 a 10 para saber se estava indo no caminho certo ou não.
- **O que foi aproveitado:** Aproveitei a organização do passo a passo, a clareza sobre o que era permitido ou proibido nas regras de uso de IA e as avaliações de 0 a 10 sobre os resultados para ajustar o rumo do trabalho.

## 5. Claude — Revisão crítica do registro de uso de IA e explicação do projeto
- **Ferramenta:** Claude
- **Pergunta feita:** Pedi revisão da qualidade e da precisão do texto de `USO_DE_IA.md` frente às regras do enunciado e orientação para explicar o código e os arquivos.
- **O que foi aproveitado:** Aproveitei o diagnóstico das omissões (ausência do Claude, sumiço de usos anteriores do Gemini, falta do campo de pergunta feita, imprecisão na autoria da estrutura assíncrona) e adotei o formato detalhado por uso com ferramenta, pergunta feita, o que foi aproveitado e arquivos/funções envolvidos.