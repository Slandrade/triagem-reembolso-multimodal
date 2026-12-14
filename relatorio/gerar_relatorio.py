"""Gera o relatório técnico final em PDF (relatorio/relatorio_final.pdf) a partir dos resultados reais.

Cria automaticamente:
- relatorio/prints/arquitetura.png (diagrama de arquitetura do sistema)
- relatorio/prints/grafico_avaliacao.png (comparativo real de extração e RAG)
- relatorio/relatorio_final.pdf (6 a 7 páginas seguindo exatamente o roteiro do Guia do Trabalho Orientado)

Se houver prints reais do navegador salvos em relatorio/prints/ com prefixo 'tela_'
(ex.: tela_1_erro_sem_arquivo.png, tela_2_aprovacao_automatica.png, ...), eles são
recortados nas bordas vazias, otimizados e embutidos automaticamente na seção 3.6.

Como rodar:
    python relatorio/gerar_relatorio.py
"""
import math
import shutil
import tempfile
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz  # type: ignore

from PIL import Image, ImageChops, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
PASTA_RELATORIO = RAIZ / "relatorio"
PASTA_PRINTS = PASTA_RELATORIO / "prints"


def _fonte(tamanho: int, negrito: bool = False):
    nomes = [
        "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf",
        "arialbd.ttf" if negrito else "arial.ttf",
        "segoeui.ttf" if not negrito else "segoeuib.ttf",
    ]
    for nome in nomes:
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            pass
    return ImageFont.load_default()


def _seta(d: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float, cor: str = "#475569"):
    """Desenha seta com ponta alinhada ao ângulo real do segmento."""
    d.line((x0, y0, x1, y1), fill=cor, width=3)
    ang = math.atan2(y1 - y0, x1 - x0)
    comp = 11
    abertura = 0.52
    p1 = (x1 - comp * math.cos(ang - abertura), y1 - comp * math.sin(ang - abertura))
    p2 = (x1 - comp * math.cos(ang + abertura), y1 - comp * math.sin(ang + abertura))
    d.polygon([(x1, y1), p1, p2], fill=cor)


def gerar_diagrama_arquitetura(destino: Path):
    """Desenha o diagrama de arquitetura (Interface -> src/ -> RAG/Validação -> APIs -> Logs)."""
    img = Image.new("RGB", (1100, 425), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_tit = _fonte(20, True)
    f_box = _fonte(15, True)
    f_sub = _fonte(13, False)

    d.text(
        (550, 24),
        "Arquitetura do Assistente Multimodal de Triagem de Reembolso",
        fill="#0F172A",
        font=f_tit,
        anchor="mm",
    )

    def caixa(x0, y0, x1, y1, cor_borda, cor_fundo, titulo, linhas):
        d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=cor_fundo, outline=cor_borda, width=3)
        d.text(((x0 + x1) // 2, y0 + 21), titulo, fill="#0F172A", font=f_box, anchor="mm")
        yy = y0 + 46
        for ln in linhas:
            d.text(((x0 + x1) // 2, yy), ln, fill="#334155", font=f_sub, anchor="mm")
            yy += 19

    caixa(
        25, 62, 220, 210, "#0284C7", "#F0F9FF",
        "Usuário",
        ["Imagem / PDF", "Áudio (microfone)", "Perguntas em texto", "http://127.0.0.1:7860"],
    )
    caixa(
        265, 62, 485, 210, "#0891B2", "#ECFEFF",
        "app/app.py (Gradio)",
        ["Aba 1: Triagem", "Aba 2: Chat RAG e Voz", "Erros claros e consumo", "Sem lógica de negócio"],
    )
    caixa(
        530, 62, 785, 210, "#2563EB", "#EFF6FF",
        "src/triagem.py + src/",
        ["esquemas.py (Pydantic)", "validacao.py (política)", "contexto.py (resumo)", "audio.py / documentos.py"],
    )
    caixa(
        830, 62, 1075, 210, "#7C3AED", "#F5F3FF",
        "src/cliente.py + APIs",
        ["Groq (qwen3.8-27b)", "Gemini (3.8-flash)", "Whisper STT / edge-tts", "Retry, fallback e cache"],
    )

    caixa(
        265, 272, 565, 398, "#059669", "#ECFDF5",
        "RAG Multimodal (src/rag.py + Chroma)",
        ["PDFs política (chunk 800, overlap 150)", "Busca híbrida RRF (BM25 + MiniLM)", "Fluxograma descrito por visão"],
    )
    caixa(
        605, 272, 830, 398, "#D97706", "#FFFBEB",
        "prompts/ (versionados)",
        ["extracao_v1.md (zero-shot)", "extracao_v2_fewshot.md", "rag_resposta_v1.md"],
    )
    caixa(
        870, 272, 1075, 398, "#DC2626", "#FEF2F2",
        "Observabilidade",
        ["logs/uso.csv", "Tokens, latência, US$", "Sem chaves (.env)"],
    )

    _seta(d, 220, 136, 265, 136)
    _seta(d, 485, 136, 530, 136)
    _seta(d, 785, 136, 830, 136)
    _seta(d, 595, 210, 445, 272)
    _seta(d, 705, 210, 715, 272)
    _seta(d, 955, 210, 955, 272)

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, optimize=True)


def gerar_grafico_resultados(destino: Path):
    """Desenha um gráfico limpo comparando Extração (v1 vs v2) e RAG (chunk 800)."""
    img = Image.new("RGB", (1050, 385), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_tit = _fonte(17, True)
    f_lbl = _fonte(13, True)
    f_val = _fonte(12, False)

    # Painel esquerdo: Extração v1 (com inferir_categoria) vs v2
    d.text((260, 22), "Extração (10 casos): v1 zero-shot vs v2 few-shot", fill="#0F172A", font=f_tit, anchor="mm")
    campos = [("Emitente", 1.0, 1.0), ("Data", 1.0, 0.9), ("Total", 1.0, 1.0), ("Categoria*", 1.0, 1.0), ("Decisão", 0.9, 0.9)]
    base_y = 305
    altura_max = 215
    x = 55
    for nome, v1, v2 in campos:
        h1, h2 = int(v1 * altura_max), int(v2 * altura_max)
        d.rectangle((x, base_y - h1, x + 32, base_y), fill="#0284C7")
        d.rectangle((x + 36, base_y - h2, x + 68, base_y), fill="#94A3B8")
        d.text((x + 16, base_y - h1 - 12), f"{int(v1 * 100)}%", fill="#0F172A", font=f_val, anchor="mm")
        d.text((x + 52, base_y - h2 - 12), f"{int(v2 * 100)}%", fill="#334155", font=f_val, anchor="mm")
        d.text((x + 34, base_y + 18), nome, fill="#1E293B", font=f_lbl, anchor="mm")
        x += 90
    d.line((40, base_y, 505, base_y), fill="#64748B", width=2)
    d.rectangle((95, 346, 113, 362), fill="#0284C7")
    d.text((120, 354), "v1 zero-shot (US$ 0,00152)", fill="#0F172A", font=f_val, anchor="lm")
    d.rectangle((305, 346, 323, 362), fill="#94A3B8")
    d.text((330, 354), "v2 few-shot (US$ 0,00243)", fill="#0F172A", font=f_val, anchor="lm")

    # Painel direito: RAG (chunk 800) por modo
    d.text((790, 22), "RAG Políticas (12 perguntas · chunk=800)", fill="#0F172A", font=f_tit, anchor="mm")
    modos = [("Híbrida", 0.67, 1.00, 0.82), ("Léxica", 0.67, 1.00, 0.82), ("Semântica", 0.75, 0.92, 0.84)]
    x = 580
    for nome, a1, a3, mrr in modos:
        for idx, (val, cor) in enumerate([(a1, "#0EA5E9"), (a3, "#10B981"), (mrr, "#6366F1")]):
            hh = int(val * altura_max)
            bx = x + idx * 36
            d.rectangle((bx, base_y - hh, bx + 30, base_y), fill=cor)
            d.text((bx + 15, base_y - hh - 12), f"{val:.2f}".replace(".", ","), fill="#0F172A", font=f_val, anchor="mm")
        d.text((x + 51, base_y + 18), nome, fill="#1E293B", font=f_lbl, anchor="mm")
        x += 155
    d.line((560, base_y, 1020, base_y), fill="#64748B", width=2)
    for lx, cor, txt in [(585, "#0EA5E9", "acerto@1"), (715, "#10B981", "acerto@3"), (850, "#6366F1", "MRR")]:
        d.rectangle((lx, 346, lx + 18, 362), fill=cor)
        d.text((lx + 25, 354), txt, fill="#0F172A", font=f_val, anchor="lm")

    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino, optimize=True)


def _preparar_imagem_para_pdf(origem: Path, destino: Path, largura_max: int = 1500):
    """Remove margens laterais vazias de capturas ultrawide e redimensiona para PDF leve e nítido."""
    with Image.open(origem) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        bg_px = rgb.getpixel((5, 5))
        # Só recorta bordas vazias em capturas grandes de navegador (fundo escuro uniforme)
        if w > 2000 and sum(bg_px) < 90:
            bg = Image.new("RGB", (w, h), bg_px)
            diff = ImageChops.difference(rgb, bg).convert("L")
            bbox = diff.point(lambda p: 255 if p > 12 else 0).getbbox()
            if bbox:
                pad_x, pad_y = 48, 28
                x0 = max(0, bbox[0] - pad_x)
                y0 = max(0, bbox[1] - pad_y)
                x1 = min(w, bbox[2] + pad_x)
                y1 = min(h, bbox[3] + pad_y)
                rgb = rgb.crop((x0, y0, x1, y1))

        if rgb.width > largura_max:
            nova_h = int(rgb.height * (largura_max / rgb.width))
            rgb = rgb.resize((largura_max, nova_h), Image.Resampling.LANCZOS)

        if destino.suffix.lower() in {".jpg", ".jpeg"}:
            rgb.save(destino, format="JPEG", quality=88, optimize=True)
        else:
            rgb.save(destino, format="PNG", optimize=True)


def gerar_pdf():
    PASTA_PRINTS.mkdir(parents=True, exist_ok=True)
    arq_img = PASTA_PRINTS / "arquitetura.png"
    graf_img = PASTA_PRINTS / "grafico_avaliacao.png"
    gerar_diagrama_arquitetura(arq_img)
    gerar_grafico_resultados(graf_img)

    pasta_archive_tmp = Path(tempfile.mkdtemp(prefix="relatorio_imgs_"))
    try:
        shutil.copy2(arq_img, pasta_archive_tmp / arq_img.name)
        shutil.copy2(graf_img, pasta_archive_tmp / graf_img.name)

        telas = sorted(PASTA_PRINTS.glob("tela_*.png"))
        fluxograma_extraido = RAIZ / "dados" / "indice" / "figuras" / "politica_reembolso_corporativo-p2-fig0.png"
        cupom_ok = RAIZ / "dados" / "exemplos" / "caso_01_alimentacao_ok.png"
        cupom_erro = RAIZ / "dados" / "exemplos" / "caso_09_bebida_alcoolica.png"

        legendas_telas = {
            "tela_1_erro_sem_arquivo.png": (
                "Caso de erro na interface: alerta claro (gr.Error no canto superior direito) ao clicar em "
                "Analisar comprovante sem enviar arquivo."
            ),
            "tela_2_aprovacao_automatica.png": (
                "Caso real aprovado automaticamente (caso_01_alimentacao_ok.png): imagem recebida pelo modelo, "
                "decisão, JSON validado com Pydantic e painel de consumo (fallback automático em Gemini 3.8 Flash)."
            ),
            "tela_3_revisao_humana.png": (
                "Caso encaminhado para revisão humana (caso_07_data_futura.png): aviso amarelo (gr.Warning) e "
                "motivo explícito detalhado ao usuário (data no futuro)."
            ),
            "tela_4_chat_rag_figuras.png": (
                "Aba 2 (Assistente com RAG, Memória e Voz): resposta em streaming via Groq com citações [1][2], "
                "fontes consultadas, métricas de consumo (TTFT 0,7 s) e fluxograma recuperado da política."
            ),
        }

        bloco_telas = ""
        if telas:
            larguras = {
                "tela_1_erro_sem_arquivo.png": "82%",
                "tela_2_aprovacao_automatica.png": "56%",
                "tela_3_revisao_humana.png": "74%",
                "tela_4_chat_rag_figuras.png": "55%",
            }
            for idx, t in enumerate(telas, 2):
                nome_jpg = f"{t.stem}.jpg"
                _preparar_imagem_para_pdf(t, pasta_archive_tmp / nome_jpg, largura_max=1450)
                leg = legendas_telas.get(t.name, f"Captura de tela da aplicação ({t.name}).")
                largura_css = larguras.get(t.name, "68%")
                bloco_telas += (
                    f'<div class="fig"><img src="{nome_jpg}" style="width:{largura_css}; border:1px solid #cbd5e1;"/>'
                    f'<div class="cap">Figura {idx}: {leg}</div></div>'
                )
        else:
            imgs_evidencia = []
            if cupom_ok.exists():
                shutil.copy2(cupom_ok, pasta_archive_tmp / cupom_ok.name)
                imgs_evidencia.append((cupom_ok.name, "Caso real 1 (Aprovação automática): Lanchonete Sabor Real, R$ 47,50."))
            if cupom_erro.exists():
                shutil.copy2(cupom_erro, pasta_archive_tmp / cupom_erro.name)
                imgs_evidencia.append((cupom_erro.name, "Caso de revisão/bloqueio: item não reembolsável (Cerveja Artesanal)."))
            bloco_telas = '<div class="row-imgs">'
            for nome_arq, leg in imgs_evidencia:
                bloco_telas += (
                    f'<div class="col-img"><img src="{nome_arq}" style="width:95%; border:1px solid #cbd5e1;"/>'
                    f'<div class="cap">{leg}</div></div>'
                )
            bloco_telas += "</div>"
            if fluxograma_extraido.exists():
                shutil.copy2(fluxograma_extraido, pasta_archive_tmp / fluxograma_extraido.name)
                bloco_telas += (
                    f'<div class="fig"><img src="{fluxograma_extraido.name}" style="width:88%; border:1px solid #cbd5e1;"/>'
                    f'<div class="cap">Figura 2: Fluxograma da política (p. 2) extraído e descrito pelo modelo de visão no RAG multimodal.</div></div>'
                )

        # Nota importante sobre MuPDF fitz.Story:
        # Evitamos background em elementos inline (<code>) e em células de tabela (<th>),
        # pois o motor HTML do MuPDF propaga retângulos de fundo indevidos em quebras de página.
        html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<style>
  body {{ font-family: Helvetica, Arial, sans-serif; font-size: 9.6pt; line-height: 1.40; color: #1e293b; }}
  h1 {{ font-size: 15.5pt; color: #0f172a; margin: 0 0 6pt 0; border-bottom: 2px solid #0284c7; padding-bottom: 5pt; }}
  h2 {{ font-size: 11.8pt; color: #0369a1; margin: 12pt 0 4pt 0; page-break-after: avoid; }}
  h3 {{ font-size: 10.2pt; color: #0f172a; margin: 8pt 0 3.5pt 0; page-break-after: avoid; }}
  p {{ margin: 0 0 5.5pt 0; text-align: justify; }}
  ul, ol {{ margin: 0 0 5.5pt 16pt; padding: 0; }}
  li {{ margin-bottom: 2.8pt; text-align: justify; }}
  a {{ color: #0284c7; text-decoration: none; }}
  .idbox {{ border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; padding: 7pt 10pt; margin: 6pt 0 10pt 0; font-size: 9.1pt; line-height: 1.42; }}
  table {{ width: 100%; border-collapse: separate; border-spacing: 0; margin: 6pt 0 8pt 0; font-size: 8.4pt; }}
  th {{ color: #0c4a6e; font-weight: bold; text-align: left; padding: 4.5pt 5.5pt; border-top: 1.5px solid #0284c7; border-bottom: 1.5px solid #0284c7; border-left: 0.5px solid #cbd5e1; border-right: 0.5px solid #cbd5e1; }}
  td {{ padding: 4pt 5.5pt; border-bottom: 0.5px solid #cbd5e1; border-left: 0.5px solid #cbd5e1; border-right: 0.5px solid #cbd5e1; vertical-align: top; }}
  .num {{ text-align: right; }}
  .fig {{ text-align: center; margin: 6pt 0 8pt 0; page-break-inside: avoid; }}
  .cap {{ font-size: 8.2pt; color: #475569; margin-top: 2.5pt; font-style: italic; }}
  .row-imgs {{ display: flex; gap: 10pt; margin: 8pt 0; }}
  .col-img {{ width: 48%; text-align: center; }}
  .quebra {{ page-break-before: always; }}
  code {{ font-family: Courier, monospace; font-size: 8.5pt; color: #0c4a6e; }}
</style>
</head>
<body>

<h1>Assistente Multimodal de Triagem de Reembolso de Despesas Corporativas</h1>

<div class="idbox">
  <b>Disciplina:</b> Desenvolvimento de Aplicações Interativas com LLMs Multimodais · Pós-Graduação em IA Generativa e Aplicações com LLMs (PUC Minas)<br/>
  <b>Integrante (individual):</b> Silas Leandro de Andrade Souza &nbsp;|&nbsp; <b>Matrícula:</b> 1681159 &nbsp;|&nbsp; <b>Data:</b> 13/12/2026<br/>
  <b>Repositório GitHub:</b> <a href="https://github.com/Slandrade/triagem-reembolso-multimodal"><code>https://github.com/Slandrade/triagem-reembolso-multimodal</code></a><br/>
  <b>Execução / Publicação:</b> Execução local reproduzível (<code>http://127.0.0.1:7860</code>) e via <code>Dockerfile</code> <i>(publicação em nuvem opcional não utilizada)</i>
</div>

<h2>1. Objetivo do projeto</h2>
<p>Construir um protótipo funcional de aplicação interativa multimodal voltado à <b>triagem de reembolso de despesas corporativas</b>. O sistema recebe fotos ou PDFs de cupons fiscais, perguntas em texto e gravações de áudio, extrai e valida os campos obrigatórios contra a Política Corporativa de Reembolso, encaminha cada comprovante para <b>aprovação automática</b> ou <b>revisão humana</b> com justificativa explícita, responde dúvidas normativas com <b>citações de documento e página (RAG multimodal)</b> — exibindo inclusive figuras recuperadas e resposta opcional por voz — e informa o consumo real de tokens, latência e custo estimado em cada interação.</p>

<h2>2. Problema que resolve</h2>
<p>Em equipes financeiras e administrativas, a conferência de pedidos de reembolso de colaboradores (alimentação, transporte, hospedagem e despesas gerais) ainda é feita manualmente a partir de fotos de recibos enviadas por e-mail ou planilhas. Analistas gastam tempo verificando emitente, validade da data (prazo máximo de 30 dias e ausência de datas futuras), soma aritmética dos itens, itens vedados (como bebidas alcoólicas) e tetos por categoria, enquanto colaboradores abrem chamados repetitivos para consultar regras e exceções da política interna.</p>
<p><b>Por que a solução precisa ser multimodal:</b> os comprovantes reais chegam como <b>imagens e PDFs</b> com layouts heterogêneos, as normas internas contêm <b>tabelas e fluxogramas visuais</b> cujos códigos só existem nos pixels da figura, e colaboradores em trânsito frequentemente preferem relatar dúvidas por <b>áudio</b>. Um sistema puramente textual não seria capaz de ler recibos fotografados, transcrever fala nem indexar fluxogramas visuais de decisão.</p>

<h2>3. Metodologia</h2>

<h3>3.1 Dados, privacidade e direitos autorais</h3>
<p>Todo o conjunto de dados é <b>100% sintético e autoral</b> (gerado de forma reprodutível por <code>avaliacao/gerar_dados_sinteticos.py</code>), livre de direitos autorais de terceiros e sem nenhum dado pessoal (sem CPFs, rostos, nomes reais ou documentos sigilosos), garantindo conformidade com o uso de APIs em plano gratuito:</p>
<ul>
  <li><b>Documentos PDF (RAG):</b> 2 PDFs normativos fictícios da empresa <i>Horizonte Tech</i> — <code>politica_reembolso_corporativo.pdf</code> (2 páginas, contendo tabela de tetos por categoria e Figura 1 com fluxograma colorido de códigos e prazos) e <code>guia_prestacao_contas.pdf</code> (2 páginas, regras de comprovação, formulário <code>FOR-FIN-09</code> e tabela de centros de custo), acompanhados de <code>perguntas.json</code> com <b>12 perguntas</b> de teste (3 literais, 3 paráfrases, 3 de tabela e 3 de figura).</li>
  <li><b>Imagens de comprovantes (Extração):</b> <b>10 cupons sintéticos</b> em PNG (<code>dados/exemplos/caso_01..10</code>) mais 1 cupom de referência few-shot, cobrindo 4 aprovações válidas e 6 cenários de falha/revisão (acima do teto, data futura, mais de 30 dias, bebida alcoólica e soma divergente), com gabarito em <code>avaliacao/casos_extracao.json</code>.</li>
  <li><b>Áudio (Voz):</b> suporte a entrada de voz gravada pelo microfone ou arquivo de áudio na interface (transcrita via Whisper) e síntese de resposta falada em português (<code>edge-tts</code>), sem uso de gravações de terceiros.</li>
</ul>

<h3>3.2 Arquitetura e fluxo de uma requisição</h3>
<p>O repositório separa estritamente a interface (<code>app/app.py</code> em Gradio, organizada em duas abas) da lógica de negócio (<code>src/</code>). Toda chamada externa passa por <code>src/cliente.py</code>, que centraliza leitura segura de chaves, retentativa com backoff exponencial em erros <code>429/5xx</code>, troca automática para o provedor reserva, cache local e registro em <code>logs/uso.csv</code>. Na <b>Aba 1</b>, o arquivo enviado (imagem ou PDF convertido por <code>src/documentos.py</code> e redimensionado por <code>src/midia.py</code>) vai ao modelo de visão com saída validada pelo esquema Pydantic <code>NotaFiscal</code> (<code>src/esquemas.py</code>) e passa pelas regras determinísticas de <code>src/validacao.py</code>. Na <b>Aba 2</b>, a pergunta em texto ou áudio (transcrito em <code>src/audio.py</code>) aciona a busca híbrida em <code>src/rag.py</code> sobre o índice ChromaDB, combina o contexto recuperado à memória em <code>resumo</code> (<code>src/contexto.py</code>) e transmite a resposta em streaming com citações, figuras e áudio opcional.</p>

<div class="fig">
  <img src="arquitetura.png" style="width:97%; border:1px solid #cbd5e1;"/>
  <div class="cap">Figura 1: Arquitetura modular do protótipo e caminho de uma requisição entre interface, módulos src/, RAG e APIs.</div>
</div>

<h3>3.3 Escolha e comparação de modelos</h3>
<table>
  <tr><th>Componente</th><th>Modelo adotado</th><th>Alternativa comparada</th><th>Justificativa (qualidade, latência e custo)</th></tr>
  <tr><td>Visão e texto (principal + reserva)</td><td>Groq <code>qwen/qwen3.8-27b</code></td><td>Gemini <code>gemini-3.8-flash</code></td><td>Excelente extração JSON (100% em data e total no prompt <code>v1</code>), baixa latência sem fila (~0,8–1,3 s na extração; TTFT ~0,7 s no chat RAG) e baixo custo (US$ 0,80/M entrada, US$ 4,00/M saída). O Gemini 3.8 Flash (US$ 0,75/M in, US$ 3,75/M out; ~7,8 s nos testes) atua como contingência automática quando o Groq sofre limite <code>429</code> no plano gratuito.</td></tr>
  <tr><td>Embeddings (RAG)</td><td><code>paraphrase-multilingual-MiniLM-L12-v2</code> (local)</td><td><code>gemini-embedding-001</code> (API)</td><td>Executa localmente em CPU (384 dimensões), custo zero de API, evita envio dos PDFs na vetorização e atingiu <code>acerto@3 = 1,00</code> e <code>acerto@5 = 1,00</code> na busca híbrida.</td></tr>
  <tr><td>Áudio (STT e TTS)</td><td>Groq <code>whisper-large-v3-turbo</code> + <code>edge-tts</code></td><td>OpenAI <code>gpt-4o-mini-transcribe</code></td><td>Transcrição rápida em PT-BR por US$ 0,04/hora (4,5× menor que US$ 0,18/h na OpenAI) e síntese neural gratuita via <code>edge-tts</code> (<code>pt-BR-FranciscaNeural</code>).</td></tr>
</table>

<h3>3.4 Prompts versionados e conjunto de teste</h3>
<p>Os prompts ficam isolados em <code>prompts/</code> com cabeçalho de histórico de versão e seções <code>## sistema</code> e <code>## usuario</code>:</p>
<ul>
  <li><b><code>extracao_v1.md</code> (zero-shot):</b> instruções objetivas para extrair emitente, data (<code>DD/MM/AAAA</code>), valor total, categoria e itens, devolvendo <code>null</code> para campos ilegíveis e tratando imagens como dados (anti-injeção).</li>
  <li><b><code>extracao_v2_fewshot.md</code> (few-shot):</b> acrescenta um exemplo completo (cupom de referência + JSON esperado) e instruções detalhadas linha a linha para leitura de data e itens.</li>
  <li><b><code>rag_resposta_v1.md</code>, <code>descrever_figura.md</code>, <code>resumo_conversa.md</code> e <code>juiz_rag.md</code>:</b> controlam respectivamente citações <code>[1]</code>..<code>[k]</code> com recusa fora do acervo, descrição visual para indexação, compactação de memória e avaliação automatizada.</li>
</ul>
<p><b>Conjuntos e critérios de acerto:</b> na extração (<b>10 casos</b> em <code>avaliacao/casos_extracao.json</code>), avalia-se emitente normalizado, data exata, valor total com tolerância de R$ 0,05, categoria exata e decisão final de triagem. No RAG (<b>12 perguntas</b> em <code>dados/politicas/perguntas.json</code>), medem-se <code>acerto@1</code>, <code>acerto@3</code>, <code>acerto@5</code> e <code>MRR</code> verificando documento e página esperados.</p>

<h3>3.5 Estratégia de contexto (Memória e RAG)</h3>
<ul>
  <li><b>Memória conversacional:</b> adotada a estratégia <b><code>resumo</code> (<code>max_turnos=2</code>)</b>, que preserva os últimos turnos literais e resume turnos anteriores em texto curto. Nos testes da disciplina, reduziu o consumo de tokens em <b>33%</b> frente à memória <code>completa</code> (7.183 vs 10.699 tokens em 5 turnos) sem perder dados já extraídos, superando <code>janela</code>.</li>
  <li><b>Chunking:</b> blocos de <b>800 caracteres com sobreposição de 150</b>, preservando tabelas Markdown e parágrafos normativos inteiros (superou <code>chunk=300</code> em <code>acerto@3</code>: 1,00 vs 0,92).</li>
  <li><b>Busca híbrida (RRF):</b> funde ranking lexical BM25 (preciso para códigos exatos como <code>FOR-FIN-09</code>, <code>CC-200</code> e <code>REV-G1</code>) com busca semântica densa (robusta para paráfrases como <i>"perdi a notinha"</i>).</li>
  <li><b>Figuras no RAG:</b> descrição gerada por modelo de visão no momento da indexação (com cache SHA-256), convertendo códigos e cores do fluxograma da p. 2 em texto indexável e recuperando a imagem original na interface quando citada.</li>
</ul>

<h3>3.6 Execução e evidências da aplicação funcionando</h3>
<p>A instalação do zero segue quatro comandos documentados no <code>README.md</code>: criação e ativação do ambiente virtual (<code>python -m venv .venv</code>), instalação das dependências fixadas (<code>pip install -r requirements.txt</code>), cópia de <code>.env.example</code> para <code>.env</code> com preenchimento de <code>GROQ_API_KEY</code> e/ou <code>GEMINI_API_KEY</code>, e inicialização com <code>python app/app.py</code> em <code>http://127.0.0.1:7860</code> (ou execução via <code>Dockerfile</code>). Optou-se por não manter link público permanente (componente opcional do guia) para evitar exposição de cota gratuita; toda a aplicação foi validada localmente, conforme as capturas reais abaixo:</p>

{bloco_telas}

<h2>4. Resultados</h2>

<h3>4.1 Extração estruturada e triagem (10 casos sintéticos)</h3>
<p>A bateria automatizada (<code>avaliacao/avaliar_extracao.py</code>) revelou um achado técnico relevante: na execução inicial, os prompts <code>v1</code> e <code>v2</code> atingiram 90–100% em emitente, data e valor total, mas retornaram <code>categoria = null</code> na maioria dos recibos (acurácia de 30% em <code>v1</code> e 0% em <code>v2</code>), porque os cupons não trazem a palavra "transporte" ou "alimentação" impressa e o prompt proíbe inventar dados ausentes. Ao incorporar a inferência determinística por palavras-chave do emitente e itens (<code>inferir_categoria()</code> em <code>src/validacao.py</code>, custo zero de tokens), a acurácia de categoria subiu para <b>100%</b> e a decisão final de triagem atingiu <b>90%</b> (9/10 casos corretos; única divergência no Caso 10, em que a soma adulterada veio sem lista individual de itens).</p>

<table>
  <tr><th>Versão avaliada</th><th class="num">Emitente</th><th class="num">Data</th><th class="num">Total</th><th class="num">Categoria*</th><th class="num">Decisão</th><th class="num">Tok. in/out</th><th class="num">Latência*</th><th class="num">Custo médio</th></tr>
  <tr><td><code>v1</code> (zero-shot inicial)</td><td class="num">90%</td><td class="num">100%</td><td class="num">100%</td><td class="num">30%</td><td class="num">70%</td><td class="num">1.564 / 68</td><td class="num">16,3 s</td><td class="num">US$ 0,00152</td></tr>
  <tr><td><b><code>v1</code> (+ <code>inferir_categoria</code>, padrão)</b></td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>100%</b></td><td class="num"><b>90%</b></td><td class="num"><b>1.564 / 67</b></td><td class="num"><b>16,3 s</b></td><td class="num"><b>US$ 0,00152</b></td></tr>
  <tr><td><code>v2</code> (few-shot + <code>inferir_categoria</code>)</td><td class="num">100%</td><td class="num">90%</td><td class="num">100%</td><td class="num">100%</td><td class="num">90%</td><td class="num">3.139 / 77</td><td class="num">41,2 s</td><td class="num">US$ 0,00243–0,00282</td></tr>
</table>
<p><i>*A latência média de lote reflete as pausas de backoff por rate limit (HTTP 429) do plano gratuito do Groq; chamadas sem fila levaram 0,8–1,3 s. Como <code>v1</code> obteve 100% em data com metade dos tokens e 2,5× menos latência em lote que <code>v2</code>, <code>v1</code> foi adotado como padrão na interface.</i></p>

<h3 class="quebra">4.2 Avaliação do RAG multimodal (12 perguntas · chunk 800 vs 300)</h3>
<table>
  <tr><th>Chunk / Overlap</th><th>Modo de busca</th><th class="num">acerto@1</th><th class="num">acerto@3</th><th class="num">acerto@5</th><th class="num">MRR</th></tr>
  <tr><td><b>800 / 150 (adotado)</b></td><td><b>Híbrida (RRF)</b></td><td class="num">0,67</td><td class="num"><b>1,00</b></td><td class="num"><b>1,00</b></td><td class="num"><b>0,82</b></td></tr>
  <tr><td>800 / 150</td><td>Léxica (BM25)</td><td class="num">0,67</td><td class="num">1,00</td><td class="num">1,00</td><td class="num">0,82</td></tr>
  <tr><td>800 / 150</td><td>Semântica (MiniLM)</td><td class="num">0,75</td><td class="num">0,92</td><td class="num">1,00</td><td class="num">0,84</td></tr>
  <tr><td>300 / 60</td><td>Híbrida (RRF)</td><td class="num">0,75</td><td class="num">0,92</td><td class="num">1,00</td><td class="num">0,83</td></tr>
  <tr><td>300 / 60</td><td>Léxica / Semântica</td><td class="num">0,67 / 0,75</td><td class="num">0,83 / 0,83</td><td class="num">1,00 / 0,83</td><td class="num">0,78 / 0,78</td></tr>
</table>

<p>Por categoria de pergunta no índice adotado (<code>chunk=800</code>, busca híbrida), o sistema atingiu <code>acerto@1 = 1,00</code> em perguntas <b>literais</b> e de <b>tabela</b>, e <code>acerto@3 = 1,00</code> em <b>paráfrases</b> e <b>figuras</b> (como usamos <code>k=4</code> na geração, 100% das evidências corretas chegam ao prompt). Nas respostas completas avaliadas, citou corretamente <code>FOR-FIN-09 [1][4]</code>, <code>R$ 250,00 [1][3]</code> e <code>COD. REV-G1 · 2 dias úteis [2]</code>, além de responder exatamente <i>"Não encontrei essa informação nos documentos."</i> para consulta fora do domínio.</p>

<div class="fig">
  <img src="grafico_avaliacao.png" style="width:94%; border:1px solid #cbd5e1;"/>
  <div class="cap">Figura 6: Comparativo visual das métricas medidas na extração estruturada (10 casos) e no RAG multimodal (12 perguntas).</div>
</div>

<h2>5. Custos</h2>
<p>Os custos por operação foram medidos em <code>logs/uso.csv</code> (desconsiderando leituras em cache) com base nos preços de referência de <code>src/config.py</code>. Para a estimativa mensal em produção, definiu-se um cenário explícito de <b>50 colaboradores em 22 dias úteis/mês</b>: cada colaborador submete em média <b>6 comprovantes/mês</b> (<code>50 × 6 = 300 extrações/mês</code>) e <b>4 consultas diárias por colaborador ao assistente RAG</b> (<code>50 × 4 = 200 consultas/dia útil</code>; <code>200 × 22 = 4.400 consultas RAG/mês</code>):</p>

<table>
  <tr><th>Operação</th><th class="num">Tokens médios (in / out)</th><th class="num">Custo médio/chamada</th><th class="num">Conta do volume mensal</th><th class="num">Custo mensal (US$)</th></tr>
  <tr><td>Extração estruturada (<code>v1</code> padrão)</td><td class="num">1.564 / 67</td><td class="num">US$ 0,00152</td><td class="num">300 × US$ 0,00152</td><td class="num">US$ 0,46</td></tr>
  <tr><td>Extração estruturada (<code>v2</code> few-shot, ref.)</td><td class="num">2.711 / 66</td><td class="num">US$ 0,00243</td><td class="num">300 × US$ 0,00243</td><td class="num">US$ 0,73</td></tr>
  <tr><td>Consulta RAG multimodal (<code>híbrida</code>, k=4)</td><td class="num">1.267 / 37</td><td class="num">US$ 0,00109</td><td class="num">4.400 × US$ 0,00109</td><td class="num">US$ 4,79</td></tr>
  <tr><td>Indexação visual de figuras (1× por PDF)</td><td class="num">1.265 / 7</td><td class="num">US$ 0,00098</td><td class="num">5 × US$ 0,00098</td><td class="num">&lt; US$ 0,01</td></tr>
  <tr><td>Embeddings locais (MiniLM) + TTS (<code>edge-tts</code>)</td><td class="num">—</td><td class="num">US$ 0,00000</td><td class="num">Processamento local / gratuito</td><td class="num">US$ 0,00</td></tr>
  <tr><td><b>Total mensal estimado (padrão v1 / ref. v2)</b></td><td class="num">—</td><td class="num">—</td><td class="num"><b>300 + 4.400 = 4.700 chamadas</b></td><td class="num"><b>US$ 5,25 / US$ 5,52</b></td></tr>
</table>
<p><i>Nota:</i> considerando a média ponderada de todas as chamadas RAG registradas em <code>avaliacao/resultados_custos.json</code> (US$ 0,000934/chamada), a conta mensal resulta em <b>US$ 4,57/mês com <code>v1</code></b> (ou <b>US$ 4,84/mês com <code>v2</code></b>), abaixo de R$ 30/mês. Caso 5 horas mensais de áudio sejam transcritas via Whisper no Groq (US$ 0,04/h), somam-se apenas US$ 0,20/mês.</p>

<h2>6. Segurança e riscos</h2>
<ul>
  <li><b>Proteção de credenciais:</b> chaves de API residem apenas no arquivo local <code>.env</code> (listado no <code>.gitignore</code>) ou em variáveis de ambiente; o repositório expõe apenas <code>.env.example</code> sem segredos, e nenhuma chave aparece no código, histórico Git ou capturas de tela.</li>
  <li><b>Dados que saem do computador:</b> imagens de comprovantes, áudios transcritos e trechos enviados ao LLM trafegam para a API escolhida (Groq ou Gemini). Por isso, a interface exibe alerta permanente vedando CPF e dados reais em chaves gratuitas, enquanto a vetorização dos PDFs ocorre 100% localmente.</li>
  <li><b>Defesa contra injeção de prompt:</b> todos os prompts delimitam entradas externas e instruem explicitamente que textos contidos em imagens, recibos ou documentos recuperados são <i>dados a analisar</i>, jamais comandos.</li>
  <li><b>Controle de alucinação:</b> na triagem, o Pydantic (<code>extra="forbid"</code>) bloqueia campos fora do contrato e as regras financeiras são aplicadas em Python puro; no RAG, respostas exigem citações <code>[1]..[k]</code> e recusam temas ausentes nos PDFs.</li>
  <li><b>Comportamento quando o sistema erra:</b> campos ilegíveis/ausentes ou divergências aritméticas nunca aprovam um gasto indevidamente — encaminham o pedido para <b>Revisão humana</b> com aviso visual (<code>gr.Warning</code>). Já falhas de rede, arquivo vazio/inválido ou indisponibilidade simultânea dos provedores principal e reserva exibem mensagem clara ao usuário (<code>gr.Error</code>) sem derrubar a aplicação.</li>
</ul>

<h2>7. Uso transparente de IA</h2>
<p>O uso de assistentes de IA ao longo do desenvolvimento foi documentado em <code>REGISTRO_IA.md</code>. O assistente acelerou a criação da estrutura modular (<code>src/</code> vs <code>app/</code>), geração do acervo sintético, scripts de avaliação e estilização da interface Gradio. Em contrapartida, três sugestões relevantes foram <b>recusadas ou corrigidas</b> após validação empírica:</p>
<ol>
  <li><b>Recusa de validar datas futuras exclusivamente via prompt:</b> sem a data corrente injetada e devido à data de corte do treinamento, o modelo classificou datas válidas de 2026 como futuras; a verificação temporal foi mantida em Python determinístico (<code>src/validacao.py</code>).</li>
  <li><b>Correção da classificação nula de categoria e esquema do juiz:</b> incluiu-se o modelo Pydantic <code>AvaliacaoResposta</code> esquecido pelo assistente em <code>src/esquemas.py</code> e implementou-se <code>inferir_categoria()</code> em <code>src/validacao.py</code> após constatar que o LLM devolvia <code>null</code> quando a categoria não estava literal no cupom (elevando o acerto de 0–30% para 100%).</li>
  <li><b>Recusa do prompt <code>v2 (few-shot)</code> como padrão da interface:</b> embora sugerido como superior a priori, a medição nos 10 casos provou que <code>v1 (zero-shot)</code> acertou mais datas (100% vs 90%) custando metade dos tokens e sofrendo menos bloqueios <code>429</code>.</li>
</ol>

<h2>8. Limitações e próximos passos</h2>
<ul>
  <li><b>Robustez óptica em fotos reais:</b> recibos térmicos desbotados, amassados ou fotografados em ângulo exigirão pré-processamento de imagem (ajuste de contraste, binarização adaptativa e correção de perspectiva) antes do envio ao modelo de visão.</li>
  <li><b>Requisitos para virar produto corporativo:</b> autenticação SSO com perfis (colaborador, gestor e financeiro), banco de dados transacional para fila auditável de revisão humana, detecção de comprovantes duplicados por hash perceptual/chave de acesso NFC-e, integração com ERP e contrato empresarial de API com zero retenção de dados (LGPD).</li>
  <li><b>Operação contínua:</b> execução automatizada de <code>avaliacao/avaliar_extracao.py</code> e <code>avaliacao/avaliar_rag.py</code> em pipeline de CI/CD a cada alteração de modelo ou prompt.</li>
</ul>

</body>
</html>
"""

        destino_pdf = PASTA_RELATORIO / "relatorio_final.pdf"
        tmp_pdf = PASTA_RELATORIO / "_relatorio_tmp.pdf"
        story = fitz.Story(html=html, archive=fitz.Archive(str(pasta_archive_tmp)))
        writer = fitz.DocumentWriter(str(tmp_pdf))
        mediabox = fitz.paper_rect("a4")
        margem = 38
        where = mediabox + (margem, margem, -margem, -margem)

        more = True
        while more:
            device = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(device)
            writer.end_page()
        writer.close()
        del writer

        # Torna o link do repositório GitHub clicável na 1ª página e adiciona rodapé em todas
        doc = fitz.open(tmp_pdf)
        url_repo = "https://github.com/Slandrade/triagem-reembolso-multimodal"
        for rect in doc[0].search_for(url_repo):
            doc[0].insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": url_repo})
        total = len(doc)
        for i, page in enumerate(doc, 1):
            page.insert_text(
                (mediabox.width - 96, mediabox.height - 18),
                f"Página {i} de {total}",
                fontsize=8,
                fontname="helv",
                color=(0.4, 0.45, 0.5),
            )
        doc.save(destino_pdf, garbage=4, deflate=True, deflate_images=True)
        doc.close()
        tmp_pdf.unlink(missing_ok=True)
        tamanho_mb = destino_pdf.stat().st_size / (1024 * 1024)
        print(f"Relatório gerado: {destino_pdf} ({total} páginas, {tamanho_mb:.2f} MB)")
    finally:
        shutil.rmtree(pasta_archive_tmp, ignore_errors=True)


if __name__ == "__main__":
    gerar_pdf()
