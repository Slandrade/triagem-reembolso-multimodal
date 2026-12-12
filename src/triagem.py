"""Orquestração de negócio da triagem de reembolso de despesas corporativas.

Encaixa-se entre as interfaces em app/ e os módulos básicos de src/ (cliente, midia, documentos,
esquemas, validacao, contexto e rag), centralizando extração estruturada e chat RAG multimodal.
"""
import json
from datetime import datetime
from pathlib import Path

from PIL import Image

from src.audio import sintetizar, transcrever
from src.cliente import chamar_modelo, chamar_modelo_stream
from src.config import PASTA_DADOS
from src.contexto import eh_audio, eh_imagem, eh_pdf, ler_historico_gradio, montar_historico
from src.documentos import preparar_pdf
from src.esquemas import NotaFiscal
from src.midia import gerar_cupom, mensagem
from src.prompts import carregar
from src.rag import indexar_pasta, montar_contexto
from src.uso import custo
from src.validacao import decisao_triagem

PASTA_POLITICAS = PASTA_DADOS / "politicas"
PASTA_EXEMPLOS = PASTA_DADOS / "exemplos"
CUPOM_FEWSHOT = PASTA_EXEMPLOS / "cupom_referencia_fewshot.png"

GABARITO_FEWSHOT = {
    "emitente": "PADARIA CENTRAL LTDA",
    "data": "05/12/2026",
    "valor_total": 34.50,
    "categoria": "alimentacao",
    "itens": [
        {"descricao": "1 CAFE EXPRESSO", "valor": 8.50},
        {"descricao": "1 MISTO QUENTE", "valor": 16.00},
        {"descricao": "1 SUCO NATURAL", "valor": 10.00},
    ],
}

_INDICE_CACHE = None


def garantir_cupom_fewshot() -> Path:
    """Garante que o cupom sintético de referência (few-shot) exista em dados/exemplos/."""
    if not CUPOM_FEWSHOT.exists():
        gerar_cupom(
            "PADARIA CENTRAL LTDA",
            "05/12/2026",
            [("CAFE EXPRESSO", 8.50), ("MISTO QUENTE", 16.00), ("SUCO NATURAL", 10.00)],
            CUPOM_FEWSHOT,
        )
    return CUPOM_FEWSHOT


def _historico_fewshot(usuario_prompt: str, lado_max: int) -> list[dict]:
    """Monta um turno de exemplo (imagem + JSON esperado) para extração few-shot."""
    ref = garantir_cupom_fewshot()
    return [
        {"role": "user", "content": mensagem(usuario_prompt, [ref], lado_max=lado_max)},
        {"role": "assistant", "content": json.dumps(GABARITO_FEWSHOT, ensure_ascii=False)},
    ]


def extrair_e_triar(
    arquivo: str | Path,
    lado_max: int = 768,
    versao_prompt: str = "v2",
    referencia: datetime | None = None,
    etiqueta: str = "triagem-extrator",
) -> dict:
    """Extrai dados de um comprovante (imagem ou PDF) e aplica as regras de triagem de reembolso."""
    caminho = Path(arquivo)
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    nome_prompt = "extracao_v2_fewshot" if versao_prompt == "v2" else "extracao_v1"
    sistema, usuario = carregar(nome_prompt)

    pedido = usuario
    if eh_pdf(caminho):
        texto_pdf, imagens = preparar_pdf(caminho, max_paginas=2)
        if texto_pdf.strip():
            pedido += f"\n\nTexto extraído do PDF:\n{texto_pdf}"
    elif eh_imagem(caminho):
        imagens = [caminho]
    else:
        raise ValueError("Formato não suportado. Envie PNG, JPG, WEBP ou PDF.")

    vista = None
    if imagens:
        vista = Image.open(imagens[0]).convert("RGB")
        vista.thumbnail((lado_max, lado_max))

    historico = _historico_fewshot(usuario, lado_max) if versao_prompt == "v2" else None
    r = chamar_modelo(
        mensagem(pedido, imagens, lado_max=lado_max) if imagens else pedido,
        esquema=NotaFiscal,
        sistema=sistema,
        historico=historico,
        max_tokens=500,
        etiqueta=f"{etiqueta}-{versao_prompt}",
    )

    nota: NotaFiscal = r.conteudo
    decisao = decisao_triagem(nota, referencia=referencia)
    gasto = custo(r.provedor, r.tok_entrada, r.tok_saida)

    return {
        "vista": vista,
        "nota": nota,
        "decisao": decisao,
        "resposta": r,
        "custo_usd": gasto,
        "versao_prompt": versao_prompt,
    }


def obter_indice_politicas(reindexar: bool = False, tamanho: int = 800, sobreposicao: int = 150):
    """Carrega (ou cria na primeira vez) o índice RAG da pasta dados/politicas/."""
    global _INDICE_CACHE
    if _INDICE_CACHE is None or reindexar:
        _INDICE_CACHE, _ = indexar_pasta(
            PASTA_POLITICAS,
            nome="politicas",
            descrever=True,
            reindexar=reindexar,
            tamanho=tamanho,
            sobreposicao=sobreposicao,
            mostrar=False,
        )
    return _INDICE_CACHE


def conversar_reembolso_stream(
    texto: str,
    arquivos: list[str],
    history: list,
    estrategia_memoria: str = "resumo",
    modo_busca: str = "hibrida",
    k: int = 4,
    ler_em_voz: bool = False,
):
    """Processa uma interação multimodal (texto, áudio, imagem, PDF) com RAG nas políticas e memória.

    Produz tuplas (resposta_texto, fontes_md, figuras_galeria, caminho_audio, painel_consumo).
    """
    texto = (texto or "").strip()
    arquivos = arquivos or []
    imagens_usuario = [a for a in arquivos if eh_imagem(a)]
    prefixo, extra_doc = "", ""

    for a in [a for a in arquivos if eh_audio(a)][:1]:
        yield "_Transcrevendo o áudio..._", "", [], None, ""
        fala = transcrever(a)
        prefixo += f"_Você disse:_ «{fala}»\n\n"
        texto = f"{texto} {fala}".strip()

    for p in [a for a in arquivos if eh_pdf(a)][:1]:
        conteudo_pdf, paginas = preparar_pdf(p, max_paginas=2)
        imagens_usuario += paginas
        extra_doc = f"\n\nConteúdo do anexo {Path(p).name}:\n{conteudo_pdf}"
        prefixo += f"_Documento anexado: {Path(p).name}._\n\n"

    if not texto and not imagens_usuario:
        raise ValueError("Escreva uma pergunta ou envie uma imagem, um PDF ou um áudio.")

    pergunta = texto or "Faça a triagem deste comprovante conforme a política de reembolso."

    # 1. Busca RAG na Política Corporativa de Reembolso
    indice = obter_indice_politicas()
    resultados = indice.buscar(pergunta, k=k, modo=modo_busca)
    contexto, imagens_rag, rotulos_rag = montar_contexto(resultados)

    fontes_linhas = [f"- **[{i}]** `{t.fonte()}`" for i, (t, _) in enumerate(resultados, 1)]
    fontes_md = "### Fontes consultadas\n" + "\n".join(fontes_linhas)
    figuras_galeria = [
        (t.imagem, f"[{i}] {t.fonte()}")
        for i, (t, _) in enumerate(resultados, 1)
        if t.imagem and Path(t.imagem).exists()
    ]

    # 2. Montagem do prompt e das imagens (anexos do usuário + figuras recuperadas do RAG)
    sistema, template_usuario = carregar("rag_resposta_v1")
    pedido = template_usuario.replace("{contexto}", contexto).replace("{pergunta}", pergunta + extra_doc)

    todas_imagens = list(imagens_usuario) + list(imagens_rag)
    rotulos = [f"Anexo do usuário {i}" for i in range(1, len(imagens_usuario) + 1)] + list(rotulos_rag)
    conteudo = mensagem(pedido, todas_imagens, rotulos=rotulos) if todas_imagens else pedido

    # 3. Memória conversacional (estratégia padrão: resumo com max_turnos=2)
    turnos = ler_historico_gradio(history)
    historico = montar_historico(turnos, estrategia=estrategia_memoria, max_turnos=2)

    # 4. Streaming da resposta
    info, resposta = {}, prefixo
    for pedaco in chamar_modelo_stream(
        conteudo,
        sistema=sistema,
        historico=historico,
        max_tokens=500,
        etiqueta=f"chat-rag-{estrategia_memoria}",
        info=info,
    ):
        resposta += pedaco
        yield resposta, fontes_md, figuras_galeria, None, "_Gerando resposta..._"

    audio = sintetizar(info.get("texto", "")) if ler_em_voz else None
    painel = (
        f"Memória **{estrategia_memoria}** ({len(historico)} msgs reenviadas) · "
        f"Busca **{modo_busca}** (k={k}) · "
        f"{info.get('tok_entrada', 0)} tokens entrada · {info.get('tok_saida', 0)} saída · "
        f"TTFT {info.get('ttft', 0.0):.1f} s · total {info.get('latencia', 0.0):.1f} s · "
        f"US$ {info.get('custo', 0.0):.5f} · `{info.get('provedor', '')}`"
    )
    yield resposta, fontes_md, figuras_galeria, audio, painel
