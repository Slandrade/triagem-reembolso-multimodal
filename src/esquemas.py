"""Esquemas Pydantic do domínio de triagem de reembolso de despesas corporativas.

Define o contrato estruturado devolvido pelo modelo multimodal ao ler cupons e recibos
(emitente, data normalizada em DD/MM/AAAA, valor total, categoria e lista de itens).
"""
import re
import unicodedata
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

CATEGORIAS_VALIDAS = ("alimentacao", "transporte", "hospedagem", "outros")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


class ItemDespesa(BaseModel):
    """Linha de produto ou serviço presente no comprovante."""

    model_config = ConfigDict(extra="forbid")

    descricao: str = Field(
        description="descrição do item ou serviço como aparece no comprovante",
        validation_alias=AliasChoices("descricao", "descrição", "produto", "nome"),
    )
    valor: float | None = Field(
        description="valor total da linha do item em reais, número com ponto decimal",
        validation_alias=AliasChoices("valor", "preco", "preço", "valor_item", "total"),
    )


class NotaFiscal(BaseModel):
    """Dados estruturados extraídos de um comprovante de despesa para triagem de reembolso."""

    model_config = ConfigDict(extra="forbid")

    emitente: str | None = Field(description="nome do estabelecimento ou fornecedor no topo do comprovante")
    data: str | None = Field(description="data da compra no formato DD/MM/AAAA, sem a hora")
    valor_total: float | None = Field(description="valor total pago em reais, número com ponto decimal")
    categoria: Literal["alimentacao", "transporte", "hospedagem", "outros"] | None = Field(
        default=None,
        description="categoria da despesa: alimentacao, transporte, hospedagem ou outros",
    )
    itens: list[ItemDespesa] = Field(
        default_factory=list,
        description="itens ou serviços listados no comprovante, na ordem em que aparecem",
        validation_alias=AliasChoices("itens", "items", "produtos"),
    )

    @field_validator("data", mode="before")
    @classmethod
    def normalizar_data(cls, valor):
        """Aceita datas em formatos comuns (DD/MM/AAAA, AAAA-MM-DD, com hora) e devolve DD/MM/AAAA."""
        if valor is None:
            return None
        texto = str(valor).strip()
        iso = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
        br = re.search(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})", texto)
        if iso:
            ano, mes, dia = iso.groups()
        elif br:
            dia, mes, ano = br.groups()
            if len(ano) == 2:
                ano = "20" + ano
        else:
            return None
        return f"{int(dia):02d}/{int(mes):02d}/{ano}"

    @field_validator("categoria", mode="before")
    @classmethod
    def normalizar_categoria(cls, valor):
        """Normaliza acentos e sinônimos comuns para uma das 4 categorias da política."""
        if valor is None:
            return None
        limpo = _sem_acento(str(valor).strip().lower())
        if not limpo or limpo in ("null", "none", "n/a"):
            return None
        if limpo in CATEGORIAS_VALIDAS:
            return limpo
        if any(k in limpo for k in ("aliment", "refeic", "restaur", "lanche", "cafe", "supermerc")):
            return "alimentacao"
        if any(k in limpo for k in ("transp", "taxi", "uber", "combust", "estacion", "passag", "pedag")):
            return "transporte"
        if any(k in limpo for k in ("hosped", "hotel", "pousada", "diaria")):
            return "hospedagem"
        return "outros"


class AvaliacaoResposta(BaseModel):
    """Veredito do modelo juiz sobre uma resposta do RAG (usado por src/avaliacao_rag.py)."""

    correta: bool = Field(description="A resposta diz o mesmo que a referência")
    fiel: bool = Field(description="Tudo que a resposta afirma está apoiado nos trechos recuperados")
    citou: bool = Field(description="A resposta cita os trechos com números entre colchetes")
    justificativa: str = Field(description="Uma frase explicando o veredito")

