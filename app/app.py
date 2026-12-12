"""Interface interativa em Gradio do Assistente Multimodal de Triagem de Reembolso.

Camada fina de interface: toda a lógica de extração, validação, memória, áudio e RAG
fica em src/triagem.py e nos demais módulos de src/.

Como rodar, a partir da pasta raiz do projeto:
    python app/app.py
"""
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
        decisao_md = "### ⚠ Revisão humana necessária\n" + "\n".join(f"- {p}" for p in dec["problemas"])
        gr.Warning("Este comprovante foi encaminhado para revisão humana.", title="Atenção")
    else:
        teto = dec.get("teto_categoria")
        teto_txt = f" (teto da categoria `{nota.categoria}`: R$ {teto:.2f})" if teto else ""
        decisao_md = f"### ✔ Aprovação automática\nTodos os campos obrigatórios e regras da política foram atendidos{teto_txt}."

    lado = f"{vista.width} x {vista.height} px" if vista else "somente texto"
    consumo_md = (
        f"**{r.provedor}** · `{r.modelo}` · prompt `{versao}` · imagem enviada: {lado}  \n"
        f"{r.tok_entrada} tokens entrada · {r.tok_saida} saída · {r.latencia:.1f} s · "
        f"US$ {res['custo_usd']:.5f}" + (" · resposta do cache" if r.do_cache else "")
    )
    return vista, decisao_md, nota.model_dump(), consumo_md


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


def criar_app() -> gr.Blocks:
    """Monta e devolve a aplicação Gradio com duas abas (Triagem Estruturada e Assistente RAG)."""
    with gr.Blocks(title="Triagem Multimodal de Reembolso Corporativo") as demo:
        gr.Markdown(
            "# Triagem Multimodal de Reembolso de Despesas Corporativas\n"
            "Recebe **imagem, PDF ou áudio**, valida campos obrigatórios contra a política corporativa "
            "e monitora **tokens, latência e custo**.  \n"
            "*Aviso de privacidade: não envie documentos reais com dados pessoais (CPF, nomes ou cartões).*"
        )

        with gr.Tabs():
            with gr.Tab("1. Triagem de Comprovantes"):
                with gr.Row():
                    with gr.Column(scale=1):
                        arquivo = gr.File(
                            label="Comprovante (imagem PNG/JPG/WEBP ou PDF)",
                            file_types=["image", ".pdf"],
                            type="filepath",
                        )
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
                            btn_analisar = gr.Button("Analisar comprovante", variant="primary")
                            btn_limpar = gr.Button("Limpar")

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
                            label="Exemplos sintéticos (sem dados pessoais)",
                        )

                    with gr.Column(scale=1):
                        vista = gr.Image(label="O que o modelo recebeu", height=260, interactive=False)
                        decisao = gr.Markdown()
                        nota_json = gr.JSON(label="Dados extraídos (validados com Pydantic)")
                        consumo = gr.Markdown()

                btn_analisar.click(
                    _acao_triar,
                    inputs=[arquivo, versao, lado_max],
                    outputs=[vista, decisao, nota_json, consumo],
                    api_name="triar",
                )
                btn_limpar.click(
                    lambda: (None, None, "", None, ""),
                    inputs=None,
                    outputs=[arquivo, vista, decisao, nota_json, consumo],
                )

            with gr.Tab("2. Assistente com RAG, Memória e Voz"):
                fontes_md = gr.Markdown(render=False)
                figuras_gal = gr.Gallery(label="Figuras da política recuperadas", columns=2, height=240, render=False)
                audio_out = gr.Audio(label="Resposta em voz", autoplay=True, interactive=False, render=False)
                painel_chat = gr.Markdown(render=False)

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
                    additional_inputs_accordion=gr.Accordion("Configurações (Memória, RAG e Voz)", open=True, render=False),
                    additional_outputs=[fontes_md, figuras_gal, audio_out, painel_chat],
                    examples=[
                        [{"text": "Qual é o teto de reembolso para transporte e qual código indica revisão do gestor no fluxograma?", "files": []}],
                        [{"text": "Perdi o recibo do táxi, ainda posso pedir reembolso?", "files": []}],
                        [{"text": "Este cupom pode ser aprovado automaticamente pela política?", "files": [str(PASTA_EXEMPLOS / "caso_01_alimentacao_ok.png")]}],
                    ],
                    title="Assistente Corporativo de Reembolso",
                    description="Consulta a Política de Reembolso (RAG híbrido com citações e figuras), mantém memória em resumo e aceita voz.",
                    save_history=True,
                    api_name="conversar",
                )
                with gr.Row():
                    with gr.Column(scale=1):
                        fontes_md.render()
                        painel_chat.render()
                        audio_out.render()
                    with gr.Column(scale=1):
                        figuras_gal.render()

    return demo


if __name__ == "__main__":
    app = criar_app()
    app.launch(theme=gr.themes.Soft(primary_hue="cyan"))
