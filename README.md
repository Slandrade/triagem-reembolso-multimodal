# Assistente Multimodal de Triagem de Reembolso de Despesas Corporativas

Protótipo de aplicação interativa multimodal desenvolvido como **Trabalho Orientado** da disciplina *Desenvolvimento de Aplicações Interativas com LLMs Multimodais* (Pós-Graduação em IA Generativa e Aplicações com LLMs — PUC Minas).

**Autor:** Silas Leandro de Andrade Souza (Matrícula: 1681159)  
**Repositório GitHub:** https://github.com/Slandrade/triagem-reembolso-multimodal  
**Relatório técnico final (PDF):** [relatorio/relatorio_final.pdf](relatorio/relatorio_final.pdf)

---

## O que o sistema faz

Recebe **imagens ou PDFs de comprovantes** e **perguntas em texto ou áudio**, realiza:
1. **Triagem estruturada de comprovantes (Aba 1):** extrai emitente, data (`DD/MM/AAAA`), valor total, categoria e itens via LLM multimodal validado com **Pydantic** (`src/esquemas.py`), aplica as regras de negócio da Política Corporativa de Reembolso (`src/validacao.py` — campos obrigatórios, prazo de 30 dias, bloqueio de data futura, bebidas alcoólicas, divergência de soma e tetos por categoria) e decide entre **Aprovação automática** ou **Revisão humana**.
2. **Assistente multimodal com RAG, Memória e Voz (Aba 2):** responde dúvidas sobre a Política Corporativa de Reembolso (`dados/politicas/*.pdf`) usando **busca híbrida (BM25 + semântica com RRF)** sobre texto, tabelas Markdown e figuras descritas pelo modelo de visão, exibindo **citações `[1], [2]`**, **figuras recuperadas** (fluxograma visual), **transcrição de áudio** (Whisper), **síntese de voz opcional** (`edge-tts`), **memória em `resumo`** (`max_turnos=2`) e **painel de consumo** (tokens, latência, TTFT e custo em US$).

---

## Estrutura do repositório

```text
triagem-reembolso-multimodal/
├── app/
│   └── app.py                          # Interface Gradio (2 abas; só orquestra src/)
├── src/
│   ├── config.py                       # Provedores, modelos, preços e leitura segura do .env
│   ├── cliente.py                      # Chamadas com retentativa, fallback, cache e log de uso
│   ├── esquemas.py                     # Modelos Pydantic (NotaFiscal, ItemDespesa, AvaliacaoResposta)
│   ├── validacao.py                    # Regras de negócio da política + inferir_categoria()
│   ├── triagem.py                      # Orquestração de negócio (extração e chat RAG multimodal)
│   ├── contexto.py                     # Memória conversacional (nenhuma, completa, janela, resumo)
│   ├── ingestao.py / embeddings.py / indice.py / rag.py / avaliacao_rag.py
│   ├── midia.py / documentos.py / audio.py / prompts.py / uso.py
├── prompts/
│   ├── extracao_v1.md                  # Prompt v1 (zero-shot)
│   ├── extracao_v2_fewshot.md          # Prompt v2 (few-shot + reforço de data e itens)
│   ├── rag_resposta_v1.md              # Prompt RAG com citações e defesa contra prompt injection
│   ├── descrever_figura.md / resumo_conversa.md / juiz_rag.md / traduzir_consulta.md
├── dados/
│   ├── politicas/                      # PDFs sintéticos da política (tabelas + fluxograma) e perguntas.json
│   └── exemplos/                       # 10 cupons sintéticos de teste + referência few-shot (sem dados pessoais)
├── avaliacao/
│   ├── gerar_dados_sinteticos.py       # Gera PDFs, fluxograma, perguntas e 10 cupons sintéticos
│   ├── casos_extracao.json             # Gabarito dos 10 casos de extração e triagem
│   ├── avaliar_extracao.py             # Compara v1 (zero-shot) vs v2 (few-shot) nos 10 casos
│   ├── avaliar_rag.py                  # Mede acerto@1/3/5 e MRR (chunk 800 vs 300) + modelo juiz
│   └── estimar_custos.py               # Calcula custos reais (logs/uso.csv) e projeção mensal
├── relatorio/
│   ├── gerar_relatorio.py              # Compila o relatório técnico em PDF com diagramas e prints
│   ├── prints/                         # Diagramas, gráficos e prints das telas
│   └── relatorio_final.pdf             # Relatório técnico completo (7 páginas)
├── REGISTRO_IA.md                      # Registro transparente e crítico do uso de IA
├── Dockerfile                          # Execução opcional em contêiner
├── requirements.txt                    # Dependências com versões mínimas
└── .env.example                        # Variáveis de ambiente esperadas (sem chaves)
```

---

## Como instalar e rodar do zero

### 1. Clonar e preparar o ambiente virtual (Python 3.10+)

```bash
git clone https://github.com/Slandrade/triagem-reembolso-multimodal.git
cd triagem-reembolso-multimodal
python -m venv .venv
```

Ative o ambiente:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **Linux/macOS:** `source .venv/bin/activate`

Instale as dependências:
```bash
pip install -r requirements.txt
```

### 2. Configurar as chaves de API

Copie `.env.example` para `.env` e preencha `GROQ_API_KEY` e/ou `GEMINI_API_KEY`:
- **Windows (PowerShell):** `Copy-Item .env.example .env`
- **Linux/macOS:** `cp .env.example .env`
*(Nunca versione o arquivo `.env` no Git — ele está listado no `.gitignore`.)*

### 3. Rodar a aplicação interativa

```bash
python app/app.py
```
Acesse no navegador: `http://127.0.0.1:7860`

### 4. Rodar com Docker (opcional)

```bash
docker build -t triagem-reembolso .
docker run --rm -p 7860:7860 --env-file .env triagem-reembolso
```

---

## Como reproduzir as avaliações

```bash
# 1. Regenerar PDFs sintéticos da política e 10 cupons de teste (opcional, já versionados)
python avaliacao/gerar_dados_sinteticos.py

# 2. Avaliar extração estruturada: prompt v1 (zero-shot) vs v2 (few-shot) nos 10 casos
python avaliacao/avaliar_extracao.py

# 3. Avaliar RAG multimodal nas 12 perguntas (chunk 800 vs 300; lexica vs semantica vs hibrida)
python avaliacao/avaliar_rag.py --juiz 0

# 4. Gerar estimativa de custo mensal a partir de logs/uso.csv
python avaliacao/estimar_custos.py

# 5. Recompilar o relatório técnico em PDF (inclui automaticamente prints em relatorio/prints/)
python relatorio/gerar_relatorio.py
```

---

## Principais resultados medidos

- **Extração estruturada (10 casos sintéticos · Groq `qwen/qwen3.8-27b`):**
  - **v1 (zero-shot + `inferir_categoria`):** `100%` emitente, `100%` data, `100%` valor total, `100%` categoria, `90%` decisão de triagem · `1.564` tokens entrada · `US$ 0,00152/chamada`.
  - **v2 (few-shot):** `100%` emitente, `90%` data, `100%` valor total · `3.139` tokens entrada · `US$ 0,00243–0,00282/chamada` (~2× mais tokens e maior latência no plano gratuito).
- **RAG multimodal (12 perguntas sobre a política · `chunk=800`, `sobreposição=150`):**
  - Busca híbrida (RRF): **`acerto@3 = 1,00`**, **`acerto@5 = 1,00`**, **`MRR = 0,82`** (100% em perguntas literais e de tabela; 100% no top-3 em figuras e paráfrases; resposta exata `"Não encontrei essa informação nos documentos."` para pergunta fora do acervo).
- **Custo estimado em produção (50 colaboradores · 22 dias úteis):**
  - 300 extrações/mês + 4.400 consultas RAG/mês = **US$ 5,25/mês** com busca híbrida pura e `v1` (**US$ 4,57/mês** pela média geral de consultas RAG em `avaliacao/resultados_custos.json`, ou **US$ 4,84/mês** com `v2`).

---

## Arquitetura e prints da aplicação

As capturas reais da interface em execução (`app/app.py`) e os diagramas estão em `relatorio/prints/` e incorporados ao [relatorio_final.pdf](relatorio/relatorio_final.pdf):

### Arquitetura do sistema
![Arquitetura do sistema](relatorio/prints/arquitetura.png)

### 1. Tratamento de erro na interface (envio sem arquivo)
![Tratamento de erro na interface](relatorio/prints/tela_1_erro_sem_arquivo.png)

### 2. Caso real — Aprovação automática (`caso_01_alimentacao_ok.png`)
![Caso real aprovado automaticamente](relatorio/prints/tela_2_aprovacao_automatica.png)

### 3. Caso encaminhado para Revisão humana (`caso_07_data_futura.png`)
![Caso encaminhado para revisão humana](relatorio/prints/tela_3_revisao_humana.png)

### 4. Assistente multimodal com RAG, citações, consumo e fluxograma recuperado
![Assistente multimodal com RAG e figuras](relatorio/prints/tela_4_chat_rag_figuras.png)

---

## Créditos e referências

- Estrutura base de módulos (`src/cliente.py`, `src/config.py`, `src/contexto.py`, `src/ingestao.py`, `src/indice.py`, `src/rag.py`, `src/uso.py`) adaptada do repositório didático `projeto-multimodal` da disciplina de LLMs Multimodais (PUC Minas, Prof. Maurício Rodrigues da Silva).
- Todos os documentos, cupons e políticas em `dados/` são **100% sintéticos**, sem dados pessoais ou sigilosos.
