"""Regras de negócio da Política Corporativa de Reembolso de Despesas.

Terceira camada de validação (após o modelo e o esquema Pydantic): verifica campos obrigatórios,
data válida (nem futura nem vencida > 30 dias), soma dos itens, itens não reembolsáveis e tetos por categoria.
"""
from datetime import datetime

from src.esquemas import NotaFiscal

TETOS_CATEGORIA = {
    "alimentacao": 120.00,
    "transporte": 250.00,
    "hospedagem": 600.00,
    "outros": 150.00,
}

PRAZO_MAX_DIAS = 30
TOLERANCIA_SOMA = 0.05
TERMOS_NAO_REEMBOLSAVEIS = ("cerveja", "chopp", "vinho", "whisky", "vodka", "cigarro", "bebida alcoolica")


def inferir_categoria(nota: NotaFiscal) -> str | None:
    """Infere a categoria da despesa a partir do emitente e dos itens quando o LLM devolve null."""
    if nota.categoria in TETOS_CATEGORIA:
        return nota.categoria
    texto = " ".join([nota.emitente or ""] + [i.descricao for i in nota.itens]).lower()
    if not texto.strip():
        return None
    if any(k in texto for k in ("hotel", "pousada", "hosped", "diaria standard", "diaria execut")):
        return "hospedagem"
    if any(k in texto for k in ("taxi", "uber", "corrida", "transfer", "estacion", "garagem", "pedag", "combust", "locadora")):
        return "transporte"
    if any(k in texto for k in ("lanchonete", "restaurante", "padaria", "cafe", "cantina", "bar ", "prato", "almoco", "suco", "lasanha", "file", "cappuccino")):
        return "alimentacao"
    return "outros"


def conferir(nota: NotaFiscal, referencia: datetime | None = None) -> list[str]:
    """Confere uma NotaFiscal contra a política de reembolso; lista vazia indica aprovação automática."""
    agora = referencia or datetime.now()
    problemas: list[str] = []

    if not nota.categoria:
        nota.categoria = inferir_categoria(nota)

    if not nota.emitente:
        problemas.append("emitente ausente")
    if nota.valor_total is None:
        problemas.append("valor total ausente")
    if not nota.categoria:
        problemas.append("categoria ausente")

    try:
        data = datetime.strptime(nota.data or "", "%d/%m/%Y")
        if data.date() > agora.date():
            problemas.append("data no futuro")
        elif (agora.date() - data.date()).days > PRAZO_MAX_DIAS:
            problemas.append(f"comprovante fora do prazo de {PRAZO_MAX_DIAS} dias")
    except ValueError:
        problemas.append("data ausente ou inválida")

    valores = [i.valor for i in nota.itens if i.valor is not None]
    if nota.valor_total is not None and valores and abs(sum(valores) - nota.valor_total) > TOLERANCIA_SOMA:
        problemas.append(
            f"total (R$ {nota.valor_total:.2f}) diverge da soma dos itens (R$ {sum(valores):.2f})"
        )

    for item in nota.itens:
        desc = item.descricao.lower()
        if any(termo in desc for termo in TERMOS_NAO_REEMBOLSAVEIS):
            problemas.append(f"item potencialmente não reembolsável: {item.descricao}")
            break

    if nota.valor_total is not None and nota.categoria in TETOS_CATEGORIA:
        teto = TETOS_CATEGORIA[nota.categoria]
        if nota.valor_total > teto:
            problemas.append(
                f"valor (R$ {nota.valor_total:.2f}) acima do teto de {nota.categoria} (R$ {teto:.2f})"
            )

    return problemas


def decisao_triagem(nota: NotaFiscal, referencia: datetime | None = None) -> dict:
    """Retorna a decisão consolidada de triagem ('aprovacao_automatica' ou 'revisao_humana') e motivos."""
    problemas = conferir(nota, referencia=referencia)
    return {
        "status": "revisao_humana" if problemas else "aprovacao_automatica",
        "problemas": problemas,
        "teto_categoria": TETOS_CATEGORIA.get(nota.categoria or ""),
    }
