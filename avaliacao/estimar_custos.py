"""Calcula custo médio observado em logs/uso.csv e projeta o custo mensal em produção.

Como rodar, a partir da raiz do projeto:
    python avaliacao/estimar_custos.py
"""
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.config import PASTA_LOGS  # noqa: E402

ARQUIVO_USO = PASTA_LOGS / "uso.csv"


def main():
    if not ARQUIVO_USO.exists():
        sys.exit("logs/uso.csv ainda não existe. Rode avaliacao/avaliar_extracao.py e avaliacao/avaliar_rag.py primeiro.")

    df = pd.read_csv(ARQUIVO_USO)
    reais = df[df["do_cache"] == False] if "do_cache" in df.columns else df  # noqa: E712

    por_etiqueta = reais.groupby("etiqueta").agg(
        chamadas=("custo_usd", "count"),
        tok_entrada_medio=("tok_entrada", "mean"),
        tok_saida_medio=("tok_saida", "mean"),
        latencia_media_s=("latencia_s", "mean"),
        custo_medio_usd=("custo_usd", "mean"),
        custo_total_usd=("custo_usd", "sum"),
    ).reset_index()

    print("=== Consumo real registrado em logs/uso.csv (excluindo hits de cache) ===")
    print(por_etiqueta.to_string(index=False))

    # Cenário mensal explícito: 50 colaboradores, 6 envios de recibos/mês (300 extrações) + 4 dúvidas RAG/dia útil (22 dias = 4.400 consultas)
    custo_ext_v2 = float(por_etiqueta.loc[por_etiqueta["etiqueta"] == "eval-extracao-v2", "custo_medio_usd"].mean())
    custo_rag = float(por_etiqueta.loc[por_etiqueta["etiqueta"].str.startswith("rag"), "custo_medio_usd"].mean())
    if pd.isna(custo_ext_v2):
        custo_ext_v2 = float(reais["custo_usd"].mean())
    if pd.isna(custo_rag):
        custo_rag = float(reais["custo_usd"].mean())

    usuarios = 50
    dias_uteis = 22
    extracoes_mes = usuarios * 6                      # 6 recibos por colaborador/mês = 300 extrações
    perguntas_rag_mes = usuarios * 4 * dias_uteis     # 4 perguntas/dia útil por colaborador = 4.400 perguntas RAG
    custo_mensal_ext = extracoes_mes * custo_ext_v2
    custo_mensal_rag = perguntas_rag_mes * custo_rag
    custo_mensal_total = custo_mensal_ext + custo_mensal_rag

    cenario = {
        "usuarios": usuarios,
        "dias_uteis": dias_uteis,
        "extracoes_mes": extracoes_mes,
        "perguntas_rag_mes": perguntas_rag_mes,
        "custo_medio_extracao_v2_usd": round(custo_ext_v2, 6),
        "custo_medio_rag_usd": round(custo_rag, 6),
        "custo_mensal_extracao_usd": round(custo_mensal_ext, 4),
        "custo_mensal_rag_usd": round(custo_mensal_rag, 4),
        "custo_mensal_total_usd": round(custo_mensal_total, 4),
    }

    print("\n=== Projeção mensal (50 colaboradores · 22 dias úteis) ===")
    print(f"  300 extrações (v2 few-shot) x US$ {custo_ext_v2:.5f} = US$ {custo_mensal_ext:.2f}/mês")
    print(f"  4.400 consultas RAG         x US$ {custo_rag:.5f} = US$ {custo_mensal_rag:.2f}/mês")
    print(f"  TOTAL ESTIMADO                                     = US$ {custo_mensal_total:.2f}/mês")

    saida = RAIZ / "avaliacao" / "resultados_custos.json"
    saida.write_text(
        json.dumps({"por_etiqueta": por_etiqueta.to_dict(orient="records"), "cenario_mensal": cenario}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSalvo em {saida}.")


if __name__ == "__main__":
    main()
