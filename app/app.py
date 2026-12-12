"""Interface interativa em Gradio do Assistente Multimodal de Triagem de Reembolso.

Camada fina de interface: toda a lógica de extração, validação, memória, áudio e RAG
fica em src/triagem.py e nos demais módulos de src/.

Como rodar, a partir da pasta raiz do projeto:
    python app/app.py
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gradio as gr  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.triagem import (  # noqa: E402
    PASTA_EXEMPLOS,
    conversar_reembolso_stream,
    extrair_e_triar,
)

CSS = """
.gradio-container {
    max-width: 1280px !important;
    margin: 0 auto !important;
    padding-top: 16px !important;
}
.hero-banner {
    background: linear-gradient(135deg, #0f172a 0%, #0c4a6e 55%, #0f766e 100%);
    border-radius: 18px;
    padding: 24px 28px;
    color: #f8fafc;
    box-shadow: 0 12px 30px rgba(15, 23, 42, 0.18);
    margin-bottom: 18px;
    border: 1px solid rgba(255, 255, 255, 0.12);
}
.hero-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
}
.hero-title {
    margin: 0;
    font-size: 1.55rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #ffffff;
}
.hero-sub {
    margin: 6px 0 0 0;
    font-size: 0.94rem;
    color: #cbd5e1;
    max-width: 760px;
}
.hero-badges {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin-top: 14px;
}
.hero-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: rgba(255, 255, 255, 0.12);
    color: #e2e8f0;
    border: 1px solid rgba(255, 255, 255, 0.16);
}
.hero-pill-warn {
    background: rgba(245, 158, 11, 0.18);
    color: #fde68a;
    border-color: rgba(245, 158, 11, 0.35);
}
.section-card {
    background: var(--block-background-fill);
    border: 1px solid var(--border-color-primary);
    border-radius: 16px !important;
    padding: 16px !important;
    box-shadow: 0 4px 16px rgba(15, 23, 42, 0.05);
}
.step-heading {
    font-size: 0.82rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #0284c7;
    margin: 0 0 8px 0;
}
.status-card {
    border-radius: 14px;
    padding: 16px 18px;
    margin: 6px 0 10px 0;
    border: 1px solid;
}
.status-empty {
    background: rgba(148, 163, 184, 0.08);
    border-color: rgba(148, 163, 184, 0.25);
    color: var(--body-text-color-subdued);
    text-align: center;
    padding: 20px;
}
.status-ok {
    background: rgba(16, 185, 129, 0.10);
    border-color: rgba(16, 185, 129, 0.45);
}
.status-warn {
    background: rgba(245, 158, 11, 0.12);
    border-color: rgba(245, 158, 11, 0.55);
}
.status-title {
    font-size: 1.05rem;
    font-weight: 700;
    margin: 0 0 6px 0;
    display: flex;
    align-items: center;
    gap: 8px;
}
.status-ok .status-title { color: #059669; }
.status-warn .status-title { color: #d97706; }
.status-list {
    margin: 6px 0 0 18px;
    padding: 0;
    font-size: 0.92rem;
}
.kpi-strip {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(125px, 1fr));
    gap: 8px;
    margin-top: 8px;
}
.kpi-box {
    background: rgba(148, 163, 184, 0.09);
    border: 1px solid var(--border-color-primary);
    border-radius: 10px;
    padding: 8px 10px;
}
.kpi-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--body-text-color-subdued);
}
.kpi-val {
    font-size: 0.92rem;
    font-weight: 700;
    margin-top: 2px;
}
"""

HERO_HTML = """
<div class="hero-banner">
  <div class="hero-top">
    <div>
      <h1 class="hero-title">Triagem Inteligente de Reembolso Corporativo</h1>
      <p class="hero-sub">
        Envie fotos ou PDFs de comprovantes para validação automática contra a política financeira,
        ou converse por texto e voz com citações verificáveis da política.
      </p>
    </div>
  </div>
  <div class="hero-badges">
    <span class="hero-pill">Imagem · PDF · Áudio</span>
    <span class="hero-pill">Extração Pydantic + Regras da Política</span>
    <span class="hero-pill">RAG Híbrido (RRF) com Figuras</span>
    <span class="hero-pill">Memória em Resumo</span>
    <span class="hero-pill hero-pill-warn">Privacidade: use apenas dados sintéticos (sem CPF/dados reais)</span>
  </div>
</div>
"""

ESTADO_VAZIO_DECISAO = """
<div class="status-card status-empty">
  Envie um comprovante à esquerda ou selecione um dos exemplos sintéticos abaixo e clique em <b>Analisar comprovante</b>.
</div>
"""


def _render_decisao_html(dec: dict, nota) -> str:
    """Formata o cartão visual de decisão (aprovação automática ou revisão humana)."""
    if dec["status"] == "revisao_humana":
        itens = "".join(f"<li>{html.escape(p)}</li>" for p in dec["problemas"])
        return (
            '<div class="status-card status-warn">'
            '<div class="status-title">⚠ Revisão humana necessária</div>'
            '<div style="font-size:0.9rem;">Foram encontrados pontos que impedem a aprovação automática:</div>'
            f'<ul class="status-list">{itens}</ul>'
            "</div>"
        )
    teto = dec.get("teto_categoria")
    cat = html.escape(str(nota.categoria or "geral"))
    teto_txt = f" (teto da categoria <code>{cat}</code>: R$ {teto:.2f})" if teto else ""
    return (
        '<div class="status-card status-ok">'
        '<div class="status-title">✔ Aprovação automática</div>'
        f'<div style="font-size:0.92rem;">Todos os campos obrigatórios e regras da política foram atendidos{teto_txt}.</div>'
        "</div>"
    )


def _render_kpi_html(r, versao: str, lado: str, custo_usd: float) -> str:
    """Formata a barra de métricas (provedor/modelo, tokens, latência e custo)."""
    cache_tag = " (cache)" if r.do_cache else ""
    return (
        '<div class="kpi-strip">'
        f'<div class="kpi-box"><div class="kpi-label">Modelo ({html.escape(versao)})</div>'
        f'<div class="kpi-val">{html.escape(r.provedor)} · {html.escape(r.modelo)}</div></div>'
        f'<div class="kpi-box"><div class="kpi-label">Entrada enviada</div>'
        f'<div class="kpi-val">{html.escape(lado)}</div></div>'
        f'<div class="kpi-box"><div class="kpi-label">Tokens (in / out)</div>'
        f'<div class="kpi-val">{r.tok_entrada} / {r.tok_saida}</div></div>'
        f'<div class="kpi-box"><div class="kpi-label">Latência</div>'
        f'<div class="kpi-val">{r.latencia:.1f} s{cache_tag}</div></div>'
        f'<div class="kpi-box"><div class="kpi-label">Custo estimado</div>'
        f'<div class="kpi-val">US$ {custo_usd:.5f}</div></div>'
        "</div>"
    )


def _acao_triar(arquivo, versao_rotulo, lado_max):
    """Callback da aba de triagem: chama src.triagem.extrair_e_triar e formata saídas na tela."""
    if not arquivo:
        raise gr.Error("Envie a foto de um cupom ou um PDF antes de clicar em Analisar.", title="Arquivo ausente")

    versao = "v2" if str(versao_rotulo).startswith("v2") else "v1"
    try:
        res = extrair_e_triar(arquivo, lado_max=int(lado_max), versao_prompt=versao)
    except ValueError as erro:
        raise gr.Error(str(erro), title="Formato inválido")
    except ValidationError:
        raise gr.Error(
            "O modelo retornou dados fora do formato esperado pelo esquema Pydantic. Tente novamente ou use v2 (few-shot).",
            title="Erro de validação",
        )
    except RuntimeError as erro:
        raise gr.Error(f"Não foi possível consultar a API do modelo agora: {erro}", title="Erro de API")

    nota = res["nota"]
    dec = res["decisao"]
    r = res["resposta"]
    vista = res["vista"]

    if dec["status"] == "revisao_humana":
        gr.Warning("Este comprovante foi encaminhado para revisão humana.", title="Atenção")

    decisao_html = _render_decisao_html(dec, nota)
    lado = f"{vista.width} x {vista.height} px" if vista else "somente texto"
    consumo_html = _render_kpi_html(r, versao, lado, res["custo_usd"])
    return vista, decisao_html, nota.model_dump(), consumo_html


def _acao_conversar(message, history, estrategia, modo_busca, k, ler_em_voz):
    """Callback da aba de chat multimodal: delega o streaming para src.triagem.conversar_reembolso_stream."""
    texto = (message.get("text") or "").strip() if isinstance(message, dict) else str(message or "")
    arquivos = (message.get("files") or []) if isinstance(message, dict) else []
    try:
        for resposta, fontes_md, figuras, audio, painel in conversar_reembolso_stream(
            texto=texto,
            arquivos=arquivos,
            history=history,
            estrategia_memoria=estrategia,
            modo_busca=modo_busca,
            k=int(k),
            ler_em_voz=ler_em_voz,
        ):
            if ler_em_voz and painel and audio is None:
                gr.Warning("Síntese de fala indisponível no momento; resposta exibida em texto.", title="Atenção")
            yield resposta, fontes_md, figuras, audio, painel
    except ValueError as erro:
        raise gr.Error(str(erro), title="Entrada inválida")
    except RuntimeError as erro:
        raise gr.Error(f"Não foi possível concluir a chamada à API: {erro}", title="Erro de API")


def criar_tema() -> gr.Theme:
    """Tema visual moderno (tipografia Plus Jakarta Sans + paleta sky/slate)."""
    return gr.themes.Soft(
        primary_hue="sky",
        secondary_hue="teal",
        neutral_hue="slate",
        radius_size="lg",
        font=[gr.themes.GoogleFont("Plus Jakarta Sans"), "Inter", "system-ui", "sans-serif"],
        font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "monospace"],
    )


def criar_app() -> gr.Blocks:
    """Monta e devolve a aplicação Gradio com duas abas (Triagem Estruturada e Assistente RAG)."""
    with gr.Blocks(title="Triagem Multimodal de Reembolso Corporativo") as demo:
        gr.HTML(HERO_HTML)

        with gr.Tabs():
            with gr.Tab("🧾 1. Triagem de Comprovantes"):
                with gr.Row(equal_height=False):
                    with gr.Column(scale=5, elem_classes=["section-card"]):
                        gr.HTML('<p class="step-heading">Passo 1 · Enviar comprovante</p>')
                        arquivo = gr.File(
                            label="Cupom fiscal ou recibo (PNG, JPG, WEBP ou PDF)",
                            file_types=["image", ".pdf"],
                            type="filepath",
                        )
                        with gr.Accordion("Opções de extração (Prompt e Resolução)", open=False):
                            versao = gr.Radio(
                                ["v1 (zero-shot - recomendado)", "v2 (few-shot)"],
                                value="v1 (zero-shot - recomendado)",
                                label="Versão do prompt de extração",
                            )
                            lado_max = gr.Radio(
                                [512, 768, 1024],
                                value=768,
                                label="Lado maior da imagem enviada (px)",
                            )
                        with gr.Row():
                            btn_analisar = gr.Button("Analisar comprovante", variant="primary", scale=3)
                            btn_limpar = gr.Button("Limpar", variant="secondary", scale=1)

                        exemplos_triagem = [
                            [str(PASTA_EXEMPLOS / "caso_01_alimentacao_ok.png")],
                            [str(PASTA_EXEMPLOS / "caso_05_alimentacao_acima_teto.png")],
                            [str(PASTA_EXEMPLOS / "caso_07_data_futura.png")],
                            [str(PASTA_EXEMPLOS / "caso_09_bebida_alcoolica.png")],
                            [str(PASTA_EXEMPLOS / "caso_10_soma_divergente.png")],
                        ]
                        gr.Examples(
                            examples=[e for e in exemplos_triagem if Path(e[0]).exists()],
                            inputs=[arquivo],
                            label="Cupons sintéticos de demonstração (clique para carregar)",
                        )

                    with gr.Column(scale=7, elem_classes=["section-card"]):
                        gr.HTML('<p class="step-heading">Passo 2 · Decisão e auditoria</p>')
                        decisao = gr.HTML(ESTADO_VAZIO_DECISAO)
                        consumo = gr.HTML("")
                        with gr.Row():
                            vista = gr.Image(
                                label="O que o modelo recebeu",
                                height=290,
                                interactive=False,
                            )
                            nota_json = gr.JSON(label="Dados extraídos (validados com Pydantic)")

                btn_analisar.click(
                    _acao_triar,
                    inputs=[arquivo, versao, lado_max],
                    outputs=[vista, decisao, nota_json, consumo],
                    api_name="triar",
                )
                btn_limpar.click(
                    lambda: (None, None, ESTADO_VAZIO_DECISAO, None, ""),
                    inputs=None,
                    outputs=[arquivo, vista, decisao, nota_json, consumo],
                )

            with gr.Tab("💬 2. Assistente com RAG, Memória e Voz"):
                fontes_md = gr.Markdown(render=False)
                figuras_gal = gr.Gallery(
                    label="Figuras da política recuperadas",
                    columns=1,
                    height=260,
                    object_fit="contain",
                    render=False,
                )
                audio_out = gr.Audio(label="Resposta em voz", autoplay=True, interactive=False, render=False)
                painel_chat = gr.Markdown(render=False)

                with gr.Column(elem_classes=["section-card"]):
                    gr.ChatInterface(
                        _acao_conversar,
                        multimodal=True,
                        textbox=gr.MultimodalTextbox(
                            file_types=["image", ".pdf", "audio"],
                            sources=["upload", "microphone"],
                            placeholder="Pergunte sobre a política de reembolso, anexe um recibo/PDF ou grave um áudio...",
                        ),
                        additional_inputs=[
                            gr.Radio(["resumo", "janela", "completa", "nenhuma"], value="resumo", label="Estratégia de memória", render=False),
                            gr.Radio(["hibrida", "lexica", "semantica"], value="hibrida", label="Modo de busca RAG", render=False),
                            gr.Slider(2, 6, value=4, step=1, label="Trechos recuperados (k)", render=False),
                            gr.Checkbox(False, label="Ler resposta em voz alta", render=False),
                        ],
                        additional_inputs_accordion=gr.Accordion("Configurações (Memória, RAG e Voz)", open=False, render=False),
                        additional_outputs=[fontes_md, figuras_gal, audio_out, painel_chat],
                        examples=[
                            [{"text": "Qual é o teto de reembolso para transporte e qual código indica revisão do gestor no fluxograma?", "files": []}],
                            [{"text": "Perdi o recibo do táxi, ainda posso pedir reembolso?", "files": []}],
                            [{"text": "Este cupom pode ser aprovado automaticamente pela política?", "files": [str(PASTA_EXEMPLOS / "caso_01_alimentacao_ok.png")]}],
                        ],
                        save_history=True,
                        api_name="conversar",
                    )

                with gr.Row(equal_height=False):
                    with gr.Column(scale=5, elem_classes=["section-card"]):
                        gr.HTML('<p class="step-heading">Evidências, fontes e consumo</p>')
                        fontes_md.render()
                        painel_chat.render()
                        audio_out.render()
                    with gr.Column(scale=7, elem_classes=["section-card"]):
                        gr.HTML('<p class="step-heading">Figuras da política citadas</p>')
                        figuras_gal.render()

    return demo


if __name__ == "__main__":
    app = criar_app()
    app.launch(theme=criar_tema(), css=CSS)
