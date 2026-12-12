"""Avaliação automatizada do RAG multimodal sobre a Política Corporativa de Reembolso.

Mede acerto@1, acerto@3, acerto@5 e MRR nas 12 perguntas de dados/politicas/perguntas.json
comparando modos de busca (lexica, semantica, hibrida) e tamanhos de chunk (800 vs 300),
além de avaliação de respostas com modelo juiz (--juiz N).

Como rodar, a partir da raiz do projeto:
    python avaliacao/avaliar_rag.py --juiz 8
"""
import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.avaliacao_rag import avaliar_busca, carregar_perguntas, julgar, resumir  # noqa: E402
from src.config import PASTA_LOGS  # noqa: E402
from src.rag import indexar_pasta, responder  # noqa: E402

PASTA_POLITICAS = RAIZ / "dados" / "politicas"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--juiz", type=int, default=8, help="número de respostas avaliadas pelo modelo juiz")
    args = ap.parse_args()

    perguntas = carregar_perguntas(PASTA_POLITICAS / "perguntas.json")
    resultados_json = {}

    for tamanho, sobre in ((800, 150), (300, 60)):
        nome = "politicas" if tamanho == 800 else f"politicas_t{tamanho}"
        print(f"\n=== Indexando e avaliando RAG (chunk={tamanho}, sobreposicao={sobre}) ===")
        indice, _ = indexar_pasta(PASTA_POLITICAS, nome=nome, descrever=True, tamanho=tamanho, sobreposicao=sobre)
        tabela = avaliar_busca(indice, perguntas, k=args.k)
        resumo = resumir(tabela)
        print(resumo.to_string(index=False))
        PASTA_LOGS.mkdir(parents=True, exist_ok=True)
        tabela.to_csv(PASTA_LOGS / f"avaliacao_rag_t{tamanho}.csv", index=False)
        resultados_json[f"chunk_{tamanho}"] = resumo.to_dict(orient="records")

        if tamanho == 800 and args.juiz > 0:
            print(f"\n=== Avaliação de geração com modelo juiz ({args.juiz} perguntas, busca hibrida, k=4) ===")
            escolhidas = []
            for tipo in ("literal", "parafrase", "tabela", "figura"):
                escolhidas += [p for p in perguntas if p["tipo"] == tipo][: max(1, args.juiz // 4)]
            linhas = []
            for p in escolhidas[: args.juiz]:
                r = responder(p["pergunta"], indice, k=4, modo="hibrida")
                v = julgar(p["pergunta"], p["resposta"], r)
                linhas.append({
                    "id": p["id"],
                    "tipo": p["tipo"],
                    "pergunta": p["pergunta"],
                    "correta": v.correta,
                    "fiel": v.fiel,
                    "citou": v.citou,
                    "juiz": v.justificativa,
                    "resposta": r.texto.strip()[:200],
                })
                print(f"  [{p['tipo']:<9}] correta={v.correta!s:<5} fiel={v.fiel!s:<5} citou={v.citou!s:<5} {p['pergunta'][:52]}")
                time.sleep(1.0)
            df_j = pd.DataFrame(linhas)
            df_j.to_csv(PASTA_LOGS / "avaliacao_rag_juiz.csv", index=False)
            print(
                f"\nResumo juiz: Corretas={df_j.correta.mean():.0%} | "
                f"Fiéis={df_j.fiel.mean():.0%} | Com citação={df_j.citou.mean():.0%}"
            )
            resultados_json["juiz"] = {
                "corretas": float(df_j.correta.mean()),
                "fieis": float(df_j.fiel.mean()),
                "citou": float(df_j.citou.mean()),
                "detalhes": linhas,
            }

    saida = RAIZ / "avaliacao" / "resultados_rag.json"
    saida.write_text(json.dumps(resultados_json, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nResultados salvos em {saida}.")


if __name__ == "__main__":
    main()
