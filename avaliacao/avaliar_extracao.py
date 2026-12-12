"""Avaliação automatizada da extração estruturada: prompt v1 (zero-shot) vs v2 (few-shot).

Executa os 10 casos sintéticos de avaliacao/casos_extracao.json, mede acurácia por campo
(emitente, data, valor_total, categoria e decisão de triagem), tokens, latência e custo.

Como rodar, a partir da raiz do projeto:
    python avaliacao/avaliar_extracao.py
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.config import PASTA_LOGS  # noqa: E402
from src.triagem import extrair_e_triar  # noqa: E402

ARQUIVO_CASOS = RAIZ / "avaliacao" / "casos_extracao.json"
REFERENCIA = datetime(2026, 12, 12)


def _igual_texto(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return a.strip().lower() == b.strip().lower()


def avaliar(versoes=("v1", "v2"), lado_max=768, pausa=1.0):
    casos = json.loads(ARQUIVO_CASOS.read_text(encoding="utf-8"))
    linhas = []

    for versao in versoes:
        print(f"\n=== Avaliando extração · prompt {versao} ({len(casos)} casos) ===")
        for caso in casos:
            gab = caso["gabarito"]
            res = extrair_e_triar(
                RAIZ / caso["arquivo"],
                lado_max=lado_max,
                versao_prompt=versao,
                referencia=REFERENCIA,
                etiqueta="eval-extracao",
            )
            nota = res["nota"]
            dec = res["decisao"]
            r = res["resposta"]

            ok_emitente = _igual_texto(nota.emitente, gab["emitente"])
            ok_data = (nota.data == gab["data"])
            ok_total = nota.valor_total is not None and abs(nota.valor_total - gab["valor_total"]) <= 0.05
            ok_categoria = (nota.categoria == gab["categoria"])
            ok_decisao = (dec["status"] == gab["status_esperado"])

            linhas.append({
                "versao": versao,
                "caso": caso["id"],
                "arquivo": Path(caso["arquivo"]).name,
                "ok_emitente": ok_emitente,
                "ok_data": ok_data,
                "ok_total": ok_total,
                "ok_categoria": ok_categoria,
                "ok_decisao": ok_decisao,
                "tok_entrada": r.tok_entrada,
                "tok_saida": r.tok_saida,
                "latencia_s": round(r.latencia, 2),
                "custo_usd": round(res["custo_usd"], 6),
                "provedor": r.provedor,
                "modelo": r.modelo,
                "data_extraida": nota.data,
                "status_obtido": dec["status"],
                "status_esperado": gab["status_esperado"],
            })
            print(
                f"  caso {caso['id']:02d} ({versao}): emit={int(ok_emitente)} data={int(ok_data)} "
                f"tot={int(ok_total)} cat={int(ok_categoria)} dec={int(ok_decisao)} "
                f"| {r.tok_entrada} in / {r.tok_saida} out | US$ {res['custo_usd']:.5f}"
            )
            if not r.do_cache:
                time.sleep(pausa)

    df = pd.DataFrame(linhas)
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    df.to_csv(PASTA_LOGS / "avaliacao_extracao.csv", index=False)

    resumo = df.groupby("versao").agg(
        casos=("caso", "count"),
        acuracia_emitente=("ok_emitente", "mean"),
        acuracia_data=("ok_data", "mean"),
        acuracia_total=("ok_total", "mean"),
        acuracia_categoria=("ok_categoria", "mean"),
        acuracia_decisao=("ok_decisao", "mean"),
        tok_entrada_medio=("tok_entrada", "mean"),
        tok_saida_medio=("tok_saida", "mean"),
        latencia_media_s=("latencia_s", "mean"),
        custo_medio_usd=("custo_usd", "mean"),
    ).reset_index()

    print("\n=== Resumo comparativo (v1 zero-shot vs v2 few-shot) ===")
    print(resumo.to_string(index=False))

    saida_json = RAIZ / "avaliacao" / "resultados_extracao.json"
    saida_json.write_text(
        json.dumps({"resumo": resumo.to_dict(orient="records"), "detalhes": linhas}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSalvo em {saida_json} e {PASTA_LOGS / 'avaliacao_extracao.csv'}.")


if __name__ == "__main__":
    avaliar()
