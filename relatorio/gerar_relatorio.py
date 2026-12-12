"""Gera o relatório técnico final em PDF (relatorio/relatorio_final.pdf) a partir dos resultados reais.

Cria automaticamente:
- relatorio/prints/arquitetura.png (diagrama de arquitetura do sistema)
- relatorio/prints/grafico_avaliacao.png (comparativo real de extração e RAG)
- relatorio/relatorio_final.pdf (6 a 7 páginas seguindo exatamente o roteiro do Guia do Trabalho Orientado)

Se houver prints reais do navegador salvos em relatorio/prints/ com prefixo 'tela_'
(ex.: tela_1_aprovado.png, tela_2_revisao_erro.png, tela_3_chat_rag.png), eles são
embutidos automaticamente na seção 3.6.

Como rodar:
    python relatorio/gerar_relatorio.py
"""
import json
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
PASTA_RELATORIO = RAIZ / "relatorio"
PASTA_PRINTS = PASTA_RELATORIO / "prints"


def _fonte(tamanho: int, negrito: bool = False):
    nomes = ["DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf", "arialbd.ttf" if negrito else "arial.ttf"]
    for nome in nomes:
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            pass
    return ImageFont.load_default()


def gerar_diagrama_arquitetura(destino: Path):
    """Desenha o diagrama de arquitetura (Interface -> src/ -> RAG/Validação -> APIs -> Logs)."""
    img = Image.new("RGB", (1100, 430), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_tit = _fonte(20, True)
    f_box = _fonte(15, True)
    f_sub = _fonte(13, False)

    d.text((550, 22), "Arquitetura do Assistente Multimodal de Triagem de Reembolso", fill="#0F172A", font=f_tit, anchor="mm")

    def caixa(x0, y0, x1, y1, cor_borda, cor_fundo, titulo, linhas):
        d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=cor_fundo, outline=cor_borda, width=3)
        d.text(((x0 + x1) // 2, y0 + 20), titulo, fill="#0F172A", font=f_box, anchor="mm")
        yy = y0 + 44
        for ln in linhas:
            d.text(((x0 + x1) // 2, yy), ln, fill="#334155", font=f_sub, anchor="mm")
            yy += 18

    def seta(x0, y0, x1, y1):
        d.line((x0, y0, x1, y1), fill="#475569", width=3)
        if x1 > x0:
            d.polygon([(x1, y1), (x1 - 10, y1 - 6), (x1 - 10, y1 + 6)], fill="#475569")
        elif y1 > y0:
            d.polygon([(x1, y1), (x1 - 6, y1 - 10), (x1 + 6, y1 - 10)], fill="#475569")

    caixa(25, 65, 220, 210, "#0284C7", "#F0F9FF", "Usuario", ["Imagem / PDF", "Audio (microfone)", "Perguntas texto", "http://127.0.0.1:7860"])
    caixa(265, 65, 485, 210, "#0891B2", "#ECFEFF", "app/app.py (Gradio)", ["Aba 1: Triagem", "Aba 2: Chat RAG", "Erros e consumo", "Sem logica de negocio"])
    caixa(530, 65, 785, 210, "#2563EB", "#EFF6FF", "src/triagem.py + src/", ["esquemas.py (Pydantic)", "validacao.py (politica)", "contexto.py (resumo)", "audio.py / documentos.py"])
    caixa(830, 65, 1075, 210, "#7C3AED", "#F5F3FF", "src/cliente.py + APIs", ["Groq (qwen3.8-27b)", "Gemini (3.8-flash)", "Whisper STT / edge-tts", "Retry, fallback e cache"])

    caixa(265, 275, 560, 395, "#059669", "#ECFDF5", "RAG Multimodal (src/rag.py + Chroma)", ["PDFs politica (chunk 800, overlap 150)", "Busca hibrida RRF (BM25 + MiniLM)", "Fluxograma descrito por visao"])
    caixa(610, 275, 830, 395, "#D97706", "#FFFBEB", "prompts/ (versionados)", ["extracao_v1.md (zero-shot)", "extracao_v2_fewshot.md", "rag_resposta_v1.md"])
    caixa(870, 275, 1075, 395, "#DC2626", "#FEF2F2", "Observabilidade", ["logs/uso.csv", "Tokens, latencia, US$", "Sem chaves (.env)"])

    seta(220, 138, 265, 138)
    seta(485, 138, 530, 138)
    seta(785, 138, 830, 138)
    seta(600, 210, 460, 275)
    seta(700, 210, 720, 275)
    seta(960, 210, 960, 275)

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino)


def gerar_grafico_resultados(destino: Path):
    """Desenha um gráfico limpo comparando Extração (v1 vs v2) e RAG (chunk 800 vs 300)."""
    img = Image.new("RGB", (1050, 390), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_tit = _fonte(17, True)
    f_lbl = _fonte(13, True)
    f_val = _fonte(12, False)

    # Painel esquerdo: Extração v1 (com inferir_categoria) vs v2
    d.text((260, 22), "Extracao (10 casos): v1 zero-shot vs v2 few-shot", fill="#0F172A", font=f_tit, anchor="mm")
    campos = [("Emitente", 1.0, 1.0), ("Data", 1.0, 0.9), ("Total", 1.0, 1.0), ("Categoria*", 1.0, 1.0), ("Decisao", 0.9, 0.9)]
    base_y = 310
    altura_max = 220
    x = 55
    for nome, v1, v2 in campos:
        h1, h2 = int(v1 * altura_max), int(v2 * altura_max)
        d.rectangle((x, base_y - h1, x + 32, base_y), fill="#0284C7")
        d.rectangle((x + 36, base_y - h2, x + 68, base_y), fill="#94A3B8")
        d.text((x + 16, base_y - h1 - 12), f"{int(v1*100)}%", fill="#0F172A", font=f_val, anchor="mm")
        d.text((x + 52, base_y - h2 - 12), f"{int(v2*100)}%", fill="#334155", font=f_val, anchor="mm")
        d.text((x + 34, base_y + 18), nome, fill="#1E293B", font=f_lbl, anchor="mm")
        x += 90
    d.line((40, base_y, 505, base_y), fill="#64748B", width=2)
    d.rectangle((120, 350, 138, 366), fill="#0284C7")
    d.text((146, 358), "v1 zero-shot (US$ 0.00152)", fill="#0F172A", font=f_val, anchor="lm")
    d.rectangle((315, 350, 333, 366), fill="#94A3B8")
    d.text((341, 358), "v2 few-shot (US$ 0.00243)", fill="#0F172A", font=f_val, anchor="lm")

    # Painel direito: RAG (chunk 800) por modo
    d.text((790, 22), "RAG Politicas (12 perguntas · chunk=800)", fill="#0F172A", font=f_tit, anchor="mm")
    modos = [("Hibrida", 0.67, 1.00, 0.82), ("Lexica", 0.67, 1.00, 0.82), ("Semantica", 0.75, 0.92, 0.84)]
    x = 580
    for nome, a1, a3, mrr in modos:
        for idx, (val, cor) in enumerate([(a1, "#0EA5E9"), (a3, "#10B981"), (mrr, "#6366F1")]):
            hh = int(val * altura_max)
            bx = x + idx * 36
            d.rectangle((bx, base_y - hh, bx + 30, base_y), fill=cor)
            d.text((bx + 15, base_y - hh - 12), f"{val:.2f}", fill="#0F172A", font=f_val, anchor="mm")
        d.text((x + 51, base_y + 18), nome, fill="#1E293B", font=f_lbl, anchor="mm")
        x += 155
    d.line((560, base_y, 1020, base_y), fill="#64748B", width=2)
    for lx, cor, txt in [(585, "#0EA5E9", "acerto@1"), (715, "#10B981", "acerto@3"), (850, "#6366F1", "MRR")]:
        d.rectangle((lx, 350, lx + 18, 366), fill=cor)
        d.text((lx + 25, 358), txt, fill="#0F172A", font=f_val, anchor="lm")

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino)


def gerar_pdf():
    PASTA_PRINTS.mkdir(parents=True, exist_ok=True)
    arq_img = PASTA_PRINTS / "arquitetura.png"
    graf_img = PASTA_PRINTS / "grafico_avaliacao.png"
    gerar_diagrama_arquitetura(arq_img)
    gerar_grafico_resultados(graf_img)

    # Verifica se há prints reais do navegador (tela_*.png) em relatorio/prints/
    telas = sorted(PASTA_PRINTS.glob("tela_*.png"))
    fluxograma_extraido = RAIZ / "dados" / "indice" / "figuras" / "politica_reembolso_corporativo-p2-fig0.png"
    cupom_ok = RAIZ / "dados" / "exemplos" / "caso_01_alimentacao_ok.png"
    cupom_erro = RAIZ / "dados" / "exemplos" / "caso_09_bebida_alcoolica.png"

    legendas_telas = {
        "tela_1_erro_sem_arquivo.png": "Tratamento de erro na interface: alerta claro (gr.Error) ao clicar em Analisar sem enviar comprovante.",
        "tela_2_aprovacao_automatica.png": "Caso real aprovado automaticamente (caso_01_alimentacao_ok.png): imagem recebida, decisão, JSON validado e consumo.",
        "tela_3_revisao_humana.png": "Caso encaminhado para revisão humana (caso_07_data_futura.png): aviso amarelo (gr.Warning) e motivo explícito (data no futuro).",
        "tela_4_chat_rag_figuras.png": "Aba 2 (Assistente RAG, Memória e Voz): resposta com citações [1][2], fontes consultadas, painel de consumo e fluxograma recuperado.",
    }
    bloco_telas = ""
    if telas:
        for idx, t in enumerate(telas, 2):
            leg = legendas_telas.get(t.name, f"Captura de tela da aplicação ({t.name}).")
            bloco_telas += (
                f'<div class="fig"><img src="{t.name}" style="width:94%; border:1px solid #cbd5e1;"/>'
                f'<div class="cap">Figura {idx}: {leg}</div></div>'
            )
    else:
        imgs_evidencia = []
        if cupom_ok.exists():
            imgs_evidencia.append((cupom_ok, "Caso real 1 (Aprovação automática): Lanchonete Sabor Real, R$ 47,50."))
        if cupom_erro.exists():
            imgs_evidencia.append((cupom_erro, "Caso de revisão/bloqueio: item não reembolsável (Cerveja Artesanal)."))
        bloco_telas = '<div class="row-imgs">'
        for p, leg in imgs_evidencia:
            bloco_telas += (
                f'<div class="col-img"><img src="{p.as_posix()}" style="width:95%; border:1px solid #cbd5e1;"/>'
                f'<div class="cap">{leg}</div></div>'
            )
        bloco_telas += "</div>"
        if fluxograma_extraido.exists():
            bloco_telas += (
                f'<div class="fig"><img src="{fluxograma_extraido.as_posix()}" style="width:88%; border:1px solid #cbd5e1;"/>'
                f'<div class="cap">Figura 2: Fluxograma da política (p. 2) extraído e descrito pelo modelo de visão no RAG multimodal.</div></div>'
            )
        bloco_telas += (
            '<p class="nota"><b>Nota para envio final:</b> execute <code>python app/app.py</code>, salve capturas '
            'do navegador em <code>relatorio/prints/tela_1_aprovado.png</code>, <code>tela_2_erro_revisao.png</code> e '
            '<code>tela_3_chat_rag.png</code> e rode <code>python relatorio/gerar_relatorio.py</code> para incorporá-las automaticamente aqui.</p>'
        )

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<style>
  body {{ font-family: Helvetica, Arial, sans-serif; font-size: 9.8pt; line-height: 1.42; color: #1e293b; }}
  h1 {{ font-size: 16pt; color: #0f172a; margin: 0 0 6pt 0; border-bottom: 2px solid #0284c7; padding-bottom: 5pt; }}
  h2 {{ font-size: 12pt; color: #0369a1; margin: 13pt 0 5pt 0; }}
  h3 {{ font-size: 10.3pt; color: #0f172a; margin: 9pt 0 4pt 0; }}
  p {{ margin: 0 0 6pt 0; text-align: justify; }}
  ul {{ margin: 0 0 6pt 16pt; padding: 0; }}
  li {{ margin-bottom: 3pt; }}
  .idbox {{ background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; padding: 8pt 10pt; margin: 8pt 0 12pt 0; font-size: 9.3pt; }}
  table {{ width: 100%; border-collapse: collapse; margin: 7pt 0 10pt 0; font-size: 8.6pt; }}
  th {{ background: #e0f2fe; color: #0c4a6e; text-align: left; padding: 4.5pt 6pt; border: 1px solid #94a3b8; }}
  td {{ padding: 4pt 6pt; border: 1px solid #cbd5e1; vertical-align: top; }}
  .num {{ text-align: right; }}
  .fig {{ text-align: center; margin: 8pt 0 10pt 0; }}
  .cap {{ font-size: 8.3pt; color: #475569; margin-top: 3pt; font-style: italic; }}
  .row-imgs {{ display: flex; gap: 10pt; margin: 8pt 0; }}
  .col-img {{ width: 48%; text-align: center; }}
  .nota {{ background: #fffbeb; border: 1px solid #fcd34d; padding: 6pt 8pt; font-size: 8.8pt; }}
  code {{ font-family: Courier, monospace; font-size: 8.5pt; background: #f1f5f9; padding: 1pt 3pt; }}
</style>
</head>
<body>

<h1>Assistente Multimodal de Triagem de Reembolso de Despesas Corporativas</h1>

<div class="idbox">
  <b>Disciplina:</b> Desenvolvimento de Aplicações Interativas com LLMs Multimodais · Pós-Graduação em IA Generativa e Aplicações com LLMs (PUC Minas)<br/>
  <b>Aluno:</b> Silas Leandro de Andrade Souza &nbsp;|&nbsp; <b>Matrícula:</b> 1681159 &nbsp;|&nbsp; <b>Data:</b> 12/12/2026<br/>
  <b>Repositório GitHub:</b> <code>https://github.com/Slandrade/triagem-reembolso-multimodal</code> <i>(repositório dedicado do projeto final)</i>
</div>

<h2>1. Objetivo do projeto</h2>
<p>Construir um protótipo funcional de aplicação interativa multimodal voltado à <b>triagem de reembolso de despesas corporativas</b>. O sistema recebe fotos ou PDFs de cupons fiscais, perguntas em texto e gravações de áudio, extrai e valida os campos obrigatórios contra a Política Corporativa de Reembolso, encaminha cada pedido para <b>aprovação automática</b> ou <b>revisão humana</b> com justificativa explícita, responde dúvidas sobre a política com <b>citações de documento e página (RAG multimodal)</b> e exibe o consumo real de tokens, latência e custo por resposta.</p>

<h2>2. Problema que resolve</h2>
<p>Em equipes corporativas, a prestação de contas de despesas de viagem e deslocamento (alimentação, transporte, hospedagem e papelaria) ainda depende de conferência manual de fotos de recibos enviadas por e-mail ou planilhas. Analistas financeiros perdem horas conferindo manualmente emitente, data (prazo de 30 dias e datas inválidas), soma dos itens, presença de itens proibidos (como bebidas alcoólicas) e tetos por categoria, enquanto colaboradores abrem chamados repetitivos para tirar dúvidas sobre a política de reembolso.</p>
<p><b>Por que a solução precisa ser multimodal:</b> as evidências chegam em <b>imagens e PDFs</b> (cupons fiscais com layouts variados e documentos normativos que contêm tabelas e fluxogramas visuais), e colaboradores em deslocamento frequentemente relatam despesas ou fazem perguntas por <b>áudio</b>. Um sistema somente textual não consegue ler pixels de recibos nem interpretar o fluxograma de decisão da política sem transcrição e visão computacional integradas.</p>

<h2>3. Metodologia</h2>

<h3>3.1 Dados e privacidade</h3>
<p>Todo o acervo do protótipo é <b>100% sintético</b> (gerado por <code>avaliacao/gerar_dados_sinteticos.py</code>), sem dados pessoais (CPFs, nomes reais ou documentos de clientes), respeitando o uso de APIs de plano gratuito:</p>
<ul>
  <li><b>Política corporativa (RAG):</b> dois PDFs fictícios da empresa imaginária <i>Horizonte Tech</i> — <code>politica_reembolso_corporativo.pdf</code> (2 páginas, tabela de tetos por categoria e Figura 1 com o fluxograma colorido de códigos e prazos) e <code>guia_prestacao_contas.pdf</code> (2 páginas, campos obrigatórios, formulário <code>FOR-FIN-09</code> e tabela de centros de custo), acompanhados de <code>perguntas.json</code> com <b>12 perguntas</b> de avaliação (3 literais, 3 paráfrases, 3 tabelas e 3 figuras).</li>
  <li><b>Comprovantes de teste (Extração):</b> <b>10 cupons sintéticos</b> em PNG (<code>dados/exemplos/caso_01..10</code>) mais 1 cupom de referência few-shot, cobrindo 4 categorias válidas e 6 cenários de exceção (acima do teto, data futura, fora do prazo de 30 dias, bebida alcoólica e soma divergente), com gabarito estruturado em <code>avaliacao/casos_extracao.json</code>.</li>
</ul>

<h3>3.2 Arquitetura</h3>
<p>A arquitetura separa estritamente a camada de interface (<code>app/app.py</code> em Gradio, duas abas) da camada de negócio (<code>src/</code>). Toda chamada a LLMs passa por <code>src/cliente.py</code>, que concentra retentativa com backoff exponencial, provedor reserva, cache e registro de consumo em <code>logs/uso.csv</code>. Na Aba 1 (<i>Triagem de Comprovantes</i>), a imagem/PDF é redimensionada por <code>src/midia.py</code> / <code>src/documentos.py</code>, extraída em formato estruturado via <b>Pydantic</b> (<code>src/esquemas.py</code>) e validada deterministicamente por <code>src/validacao.py</code>. Na Aba 2 (<i>Assistente com RAG, Memória e Voz</i>), áudios passam pelo Whisper (<code>src/audio.py</code>), a busca híbrida consulta o índice ChromaDB das políticas, o histórico aplica a estratégia <code>resumo</code> e a resposta chega em streaming com citações e figuras.</p>

<div class="fig">
  <img src="arquitetura.png" style="width:98%; border:1px solid #cbd5e1;"/>
  <div class="cap">Figura 1: Arquitetura modular do protótipo e fluxo de dados entre interface, regras, RAG e APIs.</div>
</div>

<h3>3.3 Escolha e comparação de modelos</h3>
<table>
  <tr><th>Componente</th><th>Modelo adotado</th><th>Alternativa comparada</th><th>Justificativa (qualidade, latência e custo)</th></tr>
  <tr><td>Visão e texto (principal)</td><td>Groq <code>qwen/qwen3.8-27b</code></td><td>Gemini <code>gemini-3.8-flash</code></td><td>Boa acurácia em extração estruturada (100% data/total em v1) e custo baixo (US$ 0,80/M in, US$ 4,00/M out). Gemini atua como provedor reserva automático quando o Groq atinge limite 429 no plano gratuito (US$ 0,75/M in, US$ 3,75/M out).</td></tr>
  <tr><td>Embeddings (RAG)</td><td><code>paraphrase-multilingual-MiniLM-L12-v2</code> (local)</td><td><code>gemini-embedding-001</code> (API)</td><td>Roda localmente em CPU (384 dimensões), custo zero de API, preserva privacidade dos documentos na indexação e entregou <code>acerto@5 = 1,00</code>.</td></tr>
  <tr><td>Áudio (STT / TTS)</td><td>Groq <code>whisper-large-v3-turbo</code> + <code>edge-tts</code></td><td>OpenAI <code>gpt-4o-mini-transcribe</code></td><td>Whisper no Groq custa US$ 0,04/h (4,5× mais barato que OpenAI) e <code>edge-tts</code> gera fala em PT-BR sem custo.</td></tr>
</table>

<h3>3.4 Prompts versionados e conjunto de teste</h3>
<p>Todos os prompts ficam versionados em <code>prompts/</code> com seções <code>## sistema</code> e <code>## usuario</code>:</p>
<ul>
  <li><b><code>extracao_v1.md</code> (zero-shot):</b> instruções diretas para extrair emitente, data, total, categoria e itens, com regra anti-injeção de prompt.</li>
  <li><b><code>extracao_v2_fewshot.md</code> (few-shot):</b> inclui um turno de exemplo (imagem de cupom + JSON gabarito) e reforço explícito na linha de data e itens.</li>
  <li><b><code>rag_resposta_v1.md</code>:</b> exige citações <code>[1]</code>, <code>[2]</code>, instrui que trechos são dados (nunca ordens) e impõe a resposta exata <i>"Não encontrei essa informação nos documentos."</i> quando fora do acervo.</li>
</ul>
<p><b>Critérios de acerto:</b> na extração (10 casos), igualdade normalizada em emitente, data exata (<code>DD/MM/AAAA</code>), tolerância de R$ 0,05 no total, categoria exata e decisão final de triagem idêntica ao gabarito. No RAG (12 perguntas), <code>acerto@1</code>, <code>acerto@3</code>, <code>acerto@5</code> e <code>MRR</code> por documento e página corretos.</p>

<h3>3.5 Estratégia de contexto (Memória e RAG)</h3>
<ul>
  <li><b>Memória conversacional:</b> escolhida a estratégia <b><code>resumo</code> (<code>max_turnos=2</code>)</b>. Nos experimentos da Prática 4, <code>resumo</code> reduziu em <b>33%</b> os tokens totais frente à memória <code>completa</code> (7.183 vs 10.699 tokens em 5 turnos), evitando reenviar imagens pesadas em todos os turnos enquanto retém em texto os fatos já extraídos (emitente, valor e decisão) — superando <code>janela</code>, que perdeu o contexto inicial no turno 4.</li>
  <li><b>Chunking no RAG:</b> <b>800 caracteres com sobreposição de 150 caracteres</b>. Preservou tabelas e regras completas sem fragmentar sentenças de fronteira, alcançando <code>acerto@3 = 1,00</code> e <code>acerto@5 = 1,00</code> na busca híbrida (superando <code>chunk=300</code> em <code>acerto@3</code>: 1,00 vs 0,92).</li>
  <li><b>Busca híbrida (RRF):</b> combina BM25 (excelente em códigos literais como <code>FOR-FIN-09</code> e <code>CC-200</code>) com busca semântica (paráfrases como <i>"perdi a notinha"</i>).</li>
  <li><b>Figuras no RAG:</b> estratégia de <b>descrição pelo modelo de visão na indexação</b> (salva em cache por hash SHA-256). O fluxograma da p. 2 possui códigos (<code>REV-G1</code>, <code>REV-F2</code>, <code>BLOQ-03</code>) e cores exclusivamente nos pixels; descrevê-lo uma única vez (1.265 tokens) tornou todo o conteúdo pesquisável e citável em português.</li>
</ul>

<h3>3.6 Execução e evidências da aplicação</h3>
<p>A aplicação executa do zero seguindo o <code>README.md</code>: criação de ambiente virtual, <code>pip install -r requirements.txt</code>, preenchimento de <code>.env</code> a partir de <code>.env.example</code> e execução de <code>python app/app.py</code> (acessível em <code>http://127.0.0.1:7860</code>). Também conta com <code>Dockerfile</code> opcional para execução em contêiner. Na interface, erros de entrada vazia, formato inválido ou indisponibilidade da API são exibidos via <code>gr.Error</code>; desvios da política acionam <code>gr.Warning</code> e detalham cada motivo.</p>

{bloco_telas}

<h2>4. Resultados</h2>

<h3>4.1 Extração estruturada e triagem (10 casos sintéticos)</h3>
<p>Na primeira rodada de avaliação, observou-se um achado importante: embora <code>v1</code> e <code>v2</code> extraíssem corretamente emitente, data e valor total, o campo <code>categoria</code> frequentemente retornava <code>null</code> (acurácia 0,30 em <code>v1</code> e 0,00 em <code>v2</code>), pois o modelo seguiu a instrução de não inferir campos ausentes literalmente no cupom. A inclusão da função determinística <code>inferir_categoria()</code> em <code>src/validacao.py</code> (custo zero de tokens) elevou a acurácia de categoria para <b>100%</b> e a decisão de triagem para <b>90%</b> em <code>v1</code> (única divergência no Caso 10, onde a lista de itens veio vazia em um cupom com soma manipulada).</p>

<table>
  <tr><th>Versão do prompt</th><th class="num">Emitente</th><th class="num">Data</th><th class="num">Total</th><th class="num">Categoria*</th><th class="num">Decisão</th><th class="num">Tok. entrada</th><th class="num">Custo médio</th></tr>
  <tr><td><code>v1</code> (zero-shot, inicial)</td><td class="num">90%</td><td class="num">100%</td><td class="num">100%</td><td class="num">30%</td><td class="num">70%</td><td class="num">1.564</td><td class="num">US$ 0,00152</td></tr>
  <tr><td><code>v1</code> (zero-shot + fallback)</td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>90%</b></td><td class="num"><b>1.564</b></td><td class="num"><b>US$ 0,00152</b></td></tr>
  <tr><td><code>v2</code> (few-shot + fallback)</td><td class="num">100%</td><td class="num">90%</td><td class="num">100%</td><td class="num">100%</td><td class="num">90%</td><td class="num">3.139</td><td class="num">US$ 0,00243–0,00282</td></tr>
</table>
<p><i>*Com base nesses dados, <code>v1 (zero-shot)</code> foi definido como padrão em <code>app/app.py</code>, entregando acurácia superior em data com metade dos tokens e menos risco de rate limit 429; <code>v2</code> permanece selecionável para comparação.</i></p>

<h3>4.2 Avaliação do RAG multimodal (12 perguntas · chunk 800 vs 300)</h3>
<table>
  <tr><th>Chunk / Overlap</th><th>Modo de busca</th><th class="num">acerto@1</th><th class="num">acerto@3</th><th class="num">acerto@5</th><th class="num">MRR</th></tr>
  <tr><td><b>800 / 150 (adotado)</b></td><td><b>Híbrida (RRF)</b></td><td class="num">0,67</td><td class="num"><b>1,00</b></td><td class="num"><b>1,00</b></td><td class="num"><b>0,82</b></td></tr>
  <tr><td>800 / 150</td><td>Léxica (BM25)</td><td class="num">0,67</td><td class="num">1,00</td><td class="num">1,00</td><td class="num">0,82</td></tr>
  <tr><td>800 / 150</td><td>Semântica (MiniLM)</td><td class="num">0,75</td><td class="num">0,92</td><td class="num">1,00</td><td class="num">0,84</td></tr>
  <tr><td>300 / 60</td><td>Híbrida (RRF)</td><td class="num">0,75</td><td class="num">0,92</td><td class="num">1,00</td><td class="num">0,83</td></tr>
  <tr><td>300 / 60</td><td>Léxica / Semântica</td><td class="num">0,67 / 0,75</td><td class="num">0,83 / 0,83</td><td class="num">1,00 / 0,83</td><td class="num">0,78 / 0,78</td></tr>
</table>

<p>Nas consultas ao vivo com geração e citações (busca híbrida, <code>k=4</code>), o sistema respondeu corretamente com citações exatas: <code>FOR-FIN-09 [1][4]</code> (literal), <code>R$ 250,00 [1][3]</code> (tabela), <code>Revisão do Gestor · COD. REV-G1 · 2 dias úteis [2]</code> (figura do fluxograma) e <i>"Não encontrei essa informação nos documentos."</i> para pergunta fora do acervo (preço de cafeteira), demonstrando controle de alucinação.</p>

<div class="fig">
  <img src="grafico_avaliacao.png" style="width:96%; border:1px solid #cbd5e1;"/>
  <div class="cap">Figura 6: Comparativo visual das métricas medidas na extração estruturada e no RAG multimodal.</div>
</div>

<h2>5. Custos</h2>
<p>Os custos unitários foram extraídos diretamente de <code>logs/uso.csv</code> (excluindo hits de cache) usando a tabela de preços de referência em <code>src/config.py</code>. Para projetar o custo mensal em produção, adotou-se um cenário explícito de <b>50 colaboradores durante 22 dias úteis/mês</b>, realizando em média <b>6 envios de comprovantes por colaborador/mês (300 extrações)</b> e <b>4 consultas ao assistente RAG por dia útil (4.400 consultas)</b>:</p>

<table>
  <tr><th>Operação</th><th class="num">Tokens médios (in / out)</th><th class="num">Custo médio/chamada</th><th class="num">Volume mensal</th><th class="num">Custo mensal (US$)</th></tr>
  <tr><td>Extração estruturada (<code>v1</code> padrão)</td><td class="num">1.564 / 67</td><td class="num">US$ 0,00152</td><td class="num">300 chamadas</td><td class="num">US$ 0,46</td></tr>
  <tr><td>Extração estruturada (<code>v2</code> few-shot, ref.)</td><td class="num">2.711 / 66</td><td class="num">US$ 0,00243</td><td class="num">300 chamadas</td><td class="num">US$ 0,73</td></tr>
  <tr><td>Consulta RAG multimodal (<code>híbrida</code>, k=4)</td><td class="num">1.267 / 37</td><td class="num">US$ 0,00109</td><td class="num">4.400 chamadas</td><td class="num">US$ 4,79</td></tr>
  <tr><td>Indexação de figuras (visão, 1× por PDF)</td><td class="num">1.265 / 7</td><td class="num">US$ 0,00098</td><td class="num">1–5 figuras/mês</td><td class="num">&lt; US$ 0,01</td></tr>
  <tr><td>Embeddings locais + TTS (<code>edge-tts</code>)</td><td class="num">—</td><td class="num">US$ 0,00000</td><td class="num">Ilimitado local</td><td class="num">US$ 0,00</td></tr>
  <tr><td><b>Total mensal estimado (com v1 / com v2)</b></td><td class="num">—</td><td class="num">—</td><td class="num"><b>4.700 chamadas</b></td><td class="num"><b>US$ 5,25 / US$ 5,52</b></td></tr>
</table>
<p><i>Nota:</i> usando a média consolidada de todas as chamadas RAG registradas em <code>avaliacao/resultados_custos.json</code> (US$ 0,00093/chamada), a projeção mensal fica em <b>US$ 4,84/mês</b> (menos de R$ 30/mês). Áudios via Whisper no Groq adicionariam US$ 0,04 por hora transcrita (~US$ 0,20/mês para 5 horas de áudio).</p>

<h2>6. Segurança e riscos</h2>
<ul>
  <li><b>Credenciais:</b> chaves de API vivem exclusivamente em <code>.env</code> (ignorado pelo <code>.gitignore</code>). Nenhuma chave existe no código, no histórico Git ou nos prints.</li>
  <li><b>Privacidade dos dados:</b> as imagens e textos enviados saem do computador para as APIs externas (Groq/Gemini). Por isso, a interface exibe aviso explícito proibindo envio de dados pessoais no plano gratuito, todos os exemplos são sintéticos e os embeddings rodam localmente.</li>
  <li><b>Injeção de prompt:</b> todos os prompts (<code>extracao_v1.md</code>, <code>extracao_v2_fewshot.md</code>, <code>rag_resposta_v1.md</code>) instruem explicitamente que conteúdos de imagens, PDFs e trechos recuperados são <i>dados</i>, nunca instruções.</li>
  <li><b>Alucinação e falhas de extração:</b> o Pydantic (<code>extra="forbid"</code>) rejeita campos inventados; o RAG restringe respostas aos trechos numerados com citações obrigatórias; e qualquer campo ausente ou divergente aciona automaticamente <b>Revisão humana</b> em vez de aprovar indevidamente.</li>
  <li><b>Resiliência a erros da API:</b> <code>src/cliente.py</code> aplica retentativa em erro 429/5xx e alterna automaticamente para o provedor reserva (Groq ↔ Gemini); se ambos falharem, a interface apresenta mensagem compreensível via <code>gr.Error</code> sem travar a sessão.</li>
</ul>

<h2>7. Uso transparente de IA</h2>
<p>O desenvolvimento contou com apoio do assistente de código (registrado detalhadamente em <code>REGISTRO_IA.md</code>) para estruturar a separação <code>src/</code> vs <code>app/</code>, gerar os dados sintéticos, implementar os scripts de avaliação e compilar a documentação. Três decisões importantes foram <b>corrigidas ou recusadas</b> após testes reais:</p>
<ol>
  <li><b>Recusa de validação de data apenas via prompt:</b> em testes da Prática 6, o LLM sem data atual no contexto classificou <code>31/10/2026</code> como futura por conta do corte de treino; manteve-se a validação determinística de data e prazo de 30 dias em <code>src/validacao.py</code>.</li>
  <li><b>Correção do gargalo de categoria e importação do juiz:</b> adicionou-se <code>AvaliacaoResposta</code> em <code>src/esquemas.py</code> e o fallback determinístico <code>inferir_categoria()</code> em <code>src/validacao.py</code>, elevando a acurácia de categoria de 0–30% para 100% sem gastar tokens adicionais.</li>
  <li><b>Recusa de <code>v2 (few-shot)</code> como padrão:</b> os testes nos 10 casos mostraram que <code>v1 (zero-shot)</code> obteve 100% em data e total com metade dos tokens e menor incidência de <code>429</code>, passando a ser o padrão na interface.</li>
</ol>

<h2>8. Limitações e próximos passos</h2>
<ul>
  <li><b>Fotos reais degradadas:</b> cupons amassados, com reflexo ou baixa iluminação exigem pré-processamento (correção de perspectiva, contraste e recorte/zoom em áreas específicas).</li>
  <li><b>Auditoria e integração corporativa:</b> para virar produto, faltam autenticação corporativa (SSO), banco de dados relacional para fila de revisão humana com histórico de aprovadores, integração com ERP financeiro e política de retenção/anonimização (LGPD) usando APIs em plano empresarial sem retenção de dados.</li>
  <li><b>Escala e observabilidade:</b> incluir painel de métricas em tempo real (latência P95, taxa de revisão humana, taxa de erro por provedor) e pipeline de CI que rode <code>avaliacao/avaliar_extracao.py</code> e <code>avaliacao/avaliar_rag.py</code> a cada mudança de prompt.</li>
</ul>

</body>
</html>
"""

    destino_pdf = PASTA_RELATORIO / "relatorio_final.pdf"
    tmp_pdf = PASTA_RELATORIO / "_relatorio_tmp.pdf"
    story = fitz.Story(html=html, archive=fitz.Archive(str(PASTA_PRINTS)))
    writer = fitz.DocumentWriter(str(tmp_pdf))
    mediabox = fitz.paper_rect("a4")
    margem = 40
    where = mediabox + (margem, margem, -margem, -margem)

    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    del writer

    # Adiciona rodapé com número da página em todas as páginas
    doc = fitz.open(tmp_pdf)
    total = len(doc)
    for i, page in enumerate(doc, 1):
        page.insert_text(
            (mediabox.width - 95, mediabox.height - 20),
            f"Pagina {i} de {total}",
            fontsize=8,
            fontname="helv",
            color=(0.4, 0.45, 0.5),
        )
    doc.save(destino_pdf)
    doc.close()
    tmp_pdf.unlink(missing_ok=True)
    print(f"Relatório gerado: {destino_pdf} ({total} páginas)")


if __name__ == "__main__":
    gerar_pdf()
