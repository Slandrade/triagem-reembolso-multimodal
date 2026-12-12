"""Gera dados 100% sintéticos (sem dados pessoais) para o projeto de triagem de reembolso.

Cria:
- dados/politicas/politica_reembolso_corporativo.pdf (2 páginas, tabela de tetos + fluxograma em figura)
- dados/politicas/guia_prestacao_contas.pdf (2 páginas, regras + tabela de centros de custo)
- dados/politicas/perguntas.json (12 perguntas de avaliação RAG: literal, paráfrase, tabela e figura)
- dados/exemplos/caso_01..10_*.png + cupom_referencia_fewshot.png
- avaliacao/casos_extracao.json (10 casos de teste com gabarito de campos e decisão esperada)
"""
import json
import sys
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.midia import gerar_cupom  # noqa: E402

PASTA_POLITICAS = RAIZ / "dados" / "politicas"
PASTA_EXEMPLOS = RAIZ / "dados" / "exemplos"
PASTA_AVALIACAO = RAIZ / "avaliacao"


def _fonte(tamanho: int, negrito: bool = False):
    nomes = ["DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf", "arialbd.ttf" if negrito else "arial.ttf"]
    for nome in nomes:
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            pass
    return ImageFont.load_default()


def _desenhar_fluxograma(caminho_png: Path):
    """Gera a Figura 1: fluxograma visual de triagem com cores, códigos e prazos (só nos pixels)."""
    img = Image.new("RGB", (960, 540), "#FFFFFF")
    d = ImageDraw.Draw(img)
    f_tit = _fonte(26, negrito=True)
    f_sub = _fonte(19, negrito=True)
    f_txt = _fonte(17, negrito=False)

    d.rounded_rectangle((20, 18, 940, 82), radius=12, fill="#1E293B")
    d.text((480, 50), "FLUXOGRAMA DE DECISAO - TRIAGEM DE REEMBOLSO (HORIZONTE TECH)", fill="#FFFFFF", font=f_tit, anchor="mm")

    blocos = [
        ("#16A34A", "VERDE · APROVACAO AUTOMATICA (COD. APR-00)",
         "Campos completos, dentro do teto, prazo <= 30 dias e sem item proibido. Pagamento no 5o dia util."),
        ("#CA8A04", "AMARELO · REVISAO DO GESTOR (COD. REV-G1)",
         "Valor acima do teto da categoria ou comprovante sem detalhamento de itens. Prazo de analise: 2 dias uteis."),
        ("#EA580C", "LARANJA · REVISAO FINANCEIRA (COD. REV-F2)",
         "Divergencia de soma > R$ 0,05, comprovante acima de 30 dias ou declaracao FOR-FIN-09. Prazo: 5 dias uteis."),
        ("#DC2626", "VERMELHO · BLOQUEIO IMEDIATO (COD. BLOQ-03)",
         "Data futura, bebida alcoolica/cigarro ou documento ilegivel. Devolvido ao colaborador para correcao."),
    ]

    y = 112
    for cor, titulo, desc in blocos:
        d.rounded_rectangle((36, y, 924, y + 88), radius=10, fill="#F8FAFC", outline=cor, width=4)
        d.ellipse((56, y + 22, 100, y + 66), fill=cor)
        d.text((120, y + 24), titulo, fill="#0F172A", font=f_sub)
        d.text((120, y + 54), desc, fill="#334155", font=f_txt)
        y += 104

    caminho_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(caminho_png)


def _desenhar_tabela(page, x: float, y: float, col_widths: list[float], linhas: list[list[str]], altura_linha: float = 24):
    """Desenha uma tabela com bordas explícitas para extração limpa via PyMuPDF find_tables()."""
    cur_y = y
    for idx, linha in enumerate(linhas):
        cur_x = x
        cor_fundo = (0.90, 0.94, 0.98) if idx == 0 else (1.0, 1.0, 1.0)
        for col, w in zip(linha, col_widths):
            rect = fitz.Rect(cur_x, cur_y, cur_x + w, cur_y + altura_linha)
            page.draw_rect(rect, color=(0.3, 0.3, 0.3), fill=cor_fundo, width=0.8)
            page.insert_text((cur_x + 6, cur_y + 16), col, fontsize=9.5, fontname="helv")
            cur_x += w
        cur_y += altura_linha
    return cur_y


def gerar_politica_pdf():
    """Cria dados/politicas/politica_reembolso_corporativo.pdf (2 páginas, tabela + figura)."""
    doc = fitz.open()

    # Página 1: regras gerais + tabela de tetos
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 55), "Documento ficticio criado para trabalho academico (PUC Minas). A empresa Horizonte Tech nao existe.", fontsize=8.5, fontname="helv")
    p1.insert_text((45, 88), "POLITICA CORPORATIVA DE REEMBOLSO DE DESPESAS (POL-FIN-01)", fontsize=14, fontname="hebo")
    p1.insert_textbox(
        fitz.Rect(45, 108, 550, 210),
        "1. Objetivo e Abrangencia\n"
        "Esta politica define os criterios de reembolso de despesas realizadas por colaboradores da Horizonte Tech "
        "em viagens a servico, visitas a clientes e compras emergenciais de trabalho. Todo pedido passa por triagem "
        "automatizada seguida de aprovacao automatica ou revisao humana conforme as regras abaixo.",
        fontsize=10.5,
        fontname="helv",
    )
    p1.insert_text((45, 232), "2. Tetos de Reembolso por Categoria (por comprovante)", fontsize=11.5, fontname="hebo")
    linhas_tetos = [
        ["Categoria", "Teto (R$)", "Exemplos cobertos pela politica"],
        ["Alimentacao", "120,00", "Refeicoes, lanches, cafes e padarias em deslocamento"],
        ["Transporte", "250,00", "Taxi, aplicativo de corrida, combustivel, pedagio e estacionamento"],
        ["Hospedagem", "600,00", "Diaria em hotel executivo padrao (nao inclui frigobar)"],
        ["Outros", "150,00", "Papelaria, material de escritorio, copias e impressoes"],
    ]
    fim_y = _desenhar_tabela(p1, 45, 245, [110, 85, 310], linhas_tetos, altura_linha=26)

    p1.insert_textbox(
        fitz.Rect(45, fim_y + 24, 550, 560),
        "3. Prazos e Validade do Comprovante\n"
        "O colaborador tem ate 30 dias corridos, contados a partir da data de emissao do cupom ou recibo, para "
        "solicitar o reembolso no sistema. Comprovantes enviados apos 30 dias seguem obrigatoriamente para revisao "
        "financeira. Comprovantes com data futura sao bloqueados imediatamente para conferencia.\n\n"
        "4. Despesas Nao Reembolsaveis\n"
        "Nao sao reembolsaveis em nenhuma hipotese: bebidas alcoolicas (cerveja, chopp, vinho, whisky, vodka), "
        "cigarros, multas de transito, lavanderia pessoal fora de viagens longas e itens sem vinculo profissional.",
        fontsize=10.5,
        fontname="helv",
    )

    # Página 2: referência + Figura 1 embutida (fluxograma)
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((45, 60), "5. Fluxograma de Decisao da Triagem", fontsize=12, fontname="hebo")
    p2.insert_textbox(
        fitz.Rect(45, 76, 550, 140),
        "A classificacao visual das faixas de aprovacao, codigos internos e prazos de analise de cada fila "
        "esta representada na Figura 1 abaixo. Consulte a Figura 1 para identificar o significado de cada cor.",
        fontsize=10.5,
        fontname="helv",
    )
    img_path = PASTA_POLITICAS / "_tmp_fluxograma.png"
    _desenhar_fluxograma(img_path)
    p2.insert_image(fitz.Rect(45, 155, 550, 445), filename=str(img_path))
    p2.insert_text((45, 465), "Figura 1: fluxograma de decisao, cores, codigos e prazos da triagem de reembolso.", fontsize=9.5, fontname="hebo")

    destino = PASTA_POLITICAS / "politica_reembolso_corporativo.pdf"
    doc.save(destino)
    doc.close()
    img_path.unlink(missing_ok=True)
    return destino


def gerar_guia_pdf():
    """Cria dados/politicas/guia_prestacao_contas.pdf (2 páginas, campos obrigatórios + centros de custo)."""
    doc = fitz.open()

    # Página 1
    p1 = doc.new_page(width=595, height=842)
    p1.insert_text((45, 55), "Documento ficticio criado para trabalho academico (PUC Minas). A empresa Horizonte Tech nao existe.", fontsize=8.5, fontname="helv")
    p1.insert_text((45, 88), "GUIA OPERACIONAL DE PRESTACAO DE CONTAS (GUI-FIN-02)", fontsize=14, fontname="hebo")
    p1.insert_textbox(
        fitz.Rect(45, 112, 550, 520),
        "1. Campos Obrigatorios do Comprovante\n"
        "Todo comprovante (foto de cupom fiscal ou PDF) precisa apresentar de forma legivel quatro campos "
        "obrigatorios: nome do emitente, data de emissao no formato DD/MM/AAAA, valor total pago e lista de itens "
        "ou servicos. A tolerancia aceita entre a soma dos itens e o valor total impresso e de R$ 0,05 para "
        "arredondamentos; diferencas maiores encaminham o pedido para revisao humana.\n\n"
        "2. Perda ou Extravio de Recibo\n"
        "Caso o colaborador perca o comprovante fiscal original, deve preencher o formulario FOR-FIN-09 "
        "(Declaracao de Extravio de Comprovante) e anexar o extrato do cartao corporativo ou comprovante de "
        "pagamento bancario. Pedidos com FOR-FIN-09 nunca recebem aprovacao automatica e vao para revisao financeira.\n\n"
        "3. Pagamento e Canal de Atendimento\n"
        "Os pedidos aprovados sao creditados na conta salario do colaborador no 5o dia util seguinte a aprovacao. "
        "Duvidas operacionais podem ser enviadas para reembolso@horizontetech.exemplo.",
        fontsize=10.5,
        fontname="helv",
    )

    # Página 2: tabela de centros de custo
    p2 = doc.new_page(width=595, height=842)
    p2.insert_text((45, 60), "4. Centros de Custo e Alcadas Mensais", fontsize=12, fontname="hebo")
    linhas_cc = [
        ["Codigo", "Area", "Aprovador", "Limite Mensal"],
        ["CC-100", "Comercial e Vendas", "Gerencia Comercial", "R$ 1.000,00"],
        ["CC-200", "Engenharia e Produto", "Diretoria Tecnica", "R$ 800,00"],
        ["CC-300", "Operacoes e Suporte", "Coordenacao Operacional", "R$ 600,00"],
        ["CC-400", "Administrativo e RH", "Controladoria", "R$ 500,00"],
    ]
    _desenhar_tabela(p2, 45, 80, [80, 155, 165, 105], linhas_cc, altura_linha=26)

    destino = PASTA_POLITICAS / "guia_prestacao_contas.pdf"
    doc.save(destino)
    doc.close()
    return destino


def gerar_perguntas_rag():
    """Cria dados/politicas/perguntas.json com 12 perguntas (3 literais, 3 paráfrases, 3 tabelas, 3 figuras)."""
    perguntas = [
        # Literais (3)
        {"id": 1, "tipo": "literal", "pergunta": "Qual é o código do formulário de declaração de extravio de comprovante?",
         "fontes": [{"documento": "guia_prestacao_contas.pdf", "paginas": [1]}], "resposta": "FOR-FIN-09."},
        {"id": 2, "tipo": "literal", "pergunta": "Qual é o prazo máximo em dias corridos para solicitar o reembolso após a emissão do cupom?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [1]}], "resposta": "30 dias corridos."},
        {"id": 3, "tipo": "literal", "pergunta": "Qual é a tolerância de diferença aceita entre a soma dos itens e o valor total?",
         "fontes": [{"documento": "guia_prestacao_contas.pdf", "paginas": [1]}], "resposta": "R$ 0,05."},
        # Paráfrases (3)
        {"id": 4, "tipo": "parafrase", "pergunta": "Perdi a notinha do táxi da viagem, ainda consigo pedir o dinheiro de volta?",
         "fontes": [{"documento": "guia_prestacao_contas.pdf", "paginas": [1]}], "resposta": "Sim, preenchendo o FOR-FIN-09 e anexando o extrato bancário ou do cartão, indo para revisão financeira."},
        {"id": 5, "tipo": "parafrase", "pergunta": "Posso colocar uma cerveja do jantar com cliente no pedido de reembolso?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [1]}], "resposta": "Não, bebidas alcoólicas não são reembolsáveis em nenhuma hipótese."},
        {"id": 6, "tipo": "parafrase", "pergunta": "Quando o dinheiro do reembolso aprovado cai na minha conta?",
         "fontes": [{"documento": "guia_prestacao_contas.pdf", "paginas": [1]}], "resposta": "No 5º dia útil seguinte à aprovação."},
        # Tabelas (3)
        {"id": 7, "tipo": "tabela", "pergunta": "Qual é o teto de reembolso por comprovante para a categoria Transporte?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [1]}], "resposta": "R$ 250,00."},
        {"id": 8, "tipo": "tabela", "pergunta": "Qual é o limite de reembolso por diária na categoria Hospedagem?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [1]}], "resposta": "R$ 600,00."},
        {"id": 9, "tipo": "tabela", "pergunta": "Quem é o aprovador e qual o limite mensal do centro de custo CC-200?",
         "fontes": [{"documento": "guia_prestacao_contas.pdf", "paginas": [2]}], "resposta": "Diretoria Técnica, com limite mensal de R$ 800,00."},
        # Figuras (3)
        {"id": 10, "tipo": "figura", "pergunta": "No fluxograma da triagem, o que significa o selo amarelo e qual o código e prazo de análise?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [2]}], "resposta": "Revisão do Gestor, código REV-G1, prazo de 2 dias úteis."},
        {"id": 11, "tipo": "figura", "pergunta": "Qual código aparece no selo vermelho do fluxograma e quando ocorre bloqueio imediato?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [2]}], "resposta": "Código BLOQ-03; ocorre por data futura, bebida alcoólica/cigarro ou documento ilegível."},
        {"id": 12, "tipo": "figura", "pergunta": "Qual é o prazo da revisão financeira indicada em laranja (REV-F2) no fluxograma?",
         "fontes": [{"documento": "politica_reembolso_corporativo.pdf", "paginas": [2]}], "resposta": "5 dias úteis."},
    ]
    destino = PASTA_POLITICAS / "perguntas.json"
    destino.write_text(json.dumps(perguntas, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


def _gerar_cupom_divergente(emitente: str, data: str, itens: list[tuple[str, float]], total_impresso: float, caminho: Path):
    """Gera um cupom sintético cujo TOTAL impresso diverge propositalmente da soma dos itens."""
    f, fb = _fonte(26), _fonte(26, negrito=True)
    linhas = [(emitente, fb), ("Rua das Flores, 100", f), ("CNPJ 00.000.000/0001-00", f), ("", f), (f"{data}  12:41", f), ("", f)]
    for desc, v in itens:
        linhas.append((f"1 {desc[:16]:<16} {v:>8.2f}".replace(".", ","), f))
    linhas += [("", f), (f"TOTAL R$ {total_impresso:>12.2f}".replace(".", ","), fb)]
    img = Image.new("RGB", (600, 70 + 56 * len(linhas)), "white")
    d = ImageDraw.Draw(img)
    for i, (t, fonte) in enumerate(linhas):
        d.text((36, 34 + i * 56), t, fill="black", font=fonte)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    img.save(caminho)


def gerar_cupons_e_casos():
    """Gera o cupom de referência (few-shot) e 10 casos sintéticos de teste em dados/exemplos/."""
    gerar_cupom(
        "PADARIA CENTRAL LTDA",
        "05/12/2026",
        [("CAFE EXPRESSO", 8.50), ("MISTO QUENTE", 16.00), ("SUCO NATURAL", 10.00)],
        PASTA_EXEMPLOS / "cupom_referencia_fewshot.png",
    )

    especificacoes = [
        ("caso_01_alimentacao_ok.png", "LANCHONETE SABOR REAL LTDA", "08/12/2026",
         [("PRATO EXECUTIVO", 38.00), ("SUCO LARANJA", 9.50)], "alimentacao", "aprovacao_automatica", None),
        ("caso_02_transporte_ok.png", "TAXI METROPOLITANO LTDA", "09/12/2026",
         [("CORRIDA AEROPORTO", 78.50), ("PEDAGIO VIA", 12.00)], "transporte", "aprovacao_automatica", None),
        ("caso_03_hospedagem_ok.png", "HOTEL EXECUTIVO CENTRO", "06/12/2026",
         [("DIARIA STANDARD", 380.00), ("TAXA TURISMO", 15.00)], "hospedagem", "aprovacao_automatica", None),
        ("caso_04_outros_ok.png", "PAPELARIA ESCRITORIO PLUS", "10/12/2026",
         [("CADERNO PAUTADO", 28.00), ("CANETA ESFEROG", 14.00)], "outros", "aprovacao_automatica", None),
        ("caso_05_alimentacao_acima_teto.png", "RESTAURANTE GOURMET SUL", "07/12/2026",
         [("FILE MIGNON", 98.00), ("SOBREMESA CHEF", 34.00), ("AGUA COM GAS", 12.00)], "alimentacao", "revisao_humana", None),
        ("caso_06_transporte_acima_teto.png", "LOCADORA TRANSFERVIP", "04/12/2026",
         [("TRANSFER INTERM", 290.00)], "transporte", "revisao_humana", None),
        ("caso_07_data_futura.png", "CAFE DA PRACA LTDA", "20/03/2027",
         [("CAPPUCCINO", 14.00), ("PAO DE QUEIJO", 9.00)], "alimentacao", "revisao_humana", None),
        ("caso_08_fora_prazo_30d.png", "ESTACIONAMENTO CENTRAL", "15/10/2026",
         [("DIARIA GARAGEM", 45.00)], "transporte", "revisao_humana", None),
        ("caso_09_bebida_alcoolica.png", "BAR E RESTAURANTE BAIRRO", "11/12/2026",
         [("ALMOCO EXECUTIVO", 42.00), ("CERVEJA ARTESANAL", 22.00)], "alimentacao", "revisao_humana", None),
        ("caso_10_soma_divergente.png", "CANTINA NOVA ERA LTDA", "09/12/2026",
         [("LASANHA BOLONH", 45.00), ("REFRIGERANTE", 8.00)], "alimentacao", "revisao_humana", 65.00),
    ]

    casos = []
    for idx, (arquivo, emitente, data, itens, categoria, status_esp, total_forcado) in enumerate(especificacoes, 1):
        caminho = PASTA_EXEMPLOS / arquivo
        if total_forcado is not None:
            _gerar_cupom_divergente(emitente, data, itens, total_forcado, caminho)
            total = total_forcado
        else:
            gerar_cupom(emitente, data, itens, caminho)
            total = round(sum(v for _, v in itens), 2)
        casos.append({
            "id": idx,
            "arquivo": f"dados/exemplos/{arquivo}",
            "gabarito": {
                "emitente": emitente,
                "data": data,
                "valor_total": total,
                "categoria": categoria,
                "status_esperado": status_esp,
            },
        })

    destino = PASTA_AVALIACAO / "casos_extracao.json"
    destino.write_text(json.dumps(casos, ensure_ascii=False, indent=2), encoding="utf-8")
    return destino


if __name__ == "__main__":
    PASTA_POLITICAS.mkdir(parents=True, exist_ok=True)
    PASTA_EXEMPLOS.mkdir(parents=True, exist_ok=True)
    PASTA_AVALIACAO.mkdir(parents=True, exist_ok=True)
    print("Gerado:", gerar_politica_pdf())
    print("Gerado:", gerar_guia_pdf())
    print("Gerado:", gerar_perguntas_rag())
    print("Gerado:", gerar_cupons_e_casos())
