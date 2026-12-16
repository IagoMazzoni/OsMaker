"""
Geração do PDF da Ordem de Serviço (reportlab, sem rede).
"""

import re
import unicodedata
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)
from xml.sax.saxutils import escape


def moeda(v):
    """1234.5 -> 'R$ 1.234,50'"""
    s = f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def numero_br(v):
    v = float(v or 0)
    if v == int(v):
        return str(int(v))
    return f"{v:.2f}".replace(".", ",")


def data_br(iso):
    if not iso:
        return ""
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso


def nome_arquivo_seguro(texto):
    nfkd = unicodedata.normalize("NFKD", texto or "")
    s = nfkd.encode("ASCII", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9_\-]+", "_", s).strip("_")[:40]


def nome_pdf(ordem):
    cli = (ordem.get("snapshot", {}).get("cliente") or ordem.get("cliente") or {}).get("nome", "")
    return f"OS_{nome_arquivo_seguro(ordem['numero'])}_{nome_arquivo_seguro(cli) or 'cliente'}.pdf"


def gerar_pdf(ordem: dict, config: dict, caminho_saida):
    """
    ordem: resultado de Database.obter_ordem()
    config: Database.get_config()
    """
    caminho_saida = Path(caminho_saida)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)

    # usa os dados gravados no momento da OS; se não houver, os atuais
    snap = ordem.get("snapshot") or {}
    cli = snap.get("cliente") or ordem.get("cliente") or {}
    vei = snap.get("veiculo") or ordem.get("veiculo") or {}

    ss = getSampleStyleSheet()
    st_n = ParagraphStyle("n", parent=ss["Normal"], fontName="Helvetica", fontSize=9, leading=11)
    st_b = ParagraphStyle("b", parent=st_n, fontName="Helvetica-Bold")
    st_tit = ParagraphStyle("t", parent=st_n, fontName="Helvetica-Bold", fontSize=15, leading=18)
    st_sec = ParagraphStyle("s", parent=st_n, fontName="Helvetica-Bold", fontSize=10,
                            textColor=colors.white)
    st_r = ParagraphStyle("r", parent=st_n, alignment=TA_RIGHT)
    st_c = ParagraphStyle("c", parent=st_n, alignment=TA_CENTER)
    st_peq = ParagraphStyle("p", parent=st_n, fontSize=7.5, leading=9, textColor=colors.HexColor("#444444"))

    def P(txt, st=st_n):
        return Paragraph(escape(str(txt or "")).replace("\n", "<br/>"), st)

    def LV(label, valor):
        return Paragraph(f"<b>{escape(label)}</b> {escape(str(valor or ''))}", st_n)

    largura = A4[0] - 30 * mm
    cor = colors.HexColor("#1f3b57")
    elementos = []

    # ---------------- Cabeçalho
    linhas_oficina = [config.get("oficina_endereco"), config.get("oficina_cidade"),
                      " · ".join(x for x in [config.get("oficina_telefone"), config.get("oficina_email")] if x),
                      f"CNPJ: {config['oficina_cnpj']}" if config.get("oficina_cnpj") else ""]
    bloco_oficina = [Paragraph(escape(config.get("oficina_nome") or "Oficina"), st_tit)]
    bloco_oficina += [P(l) for l in linhas_oficina if l]

    bloco_os = Table([
        [Paragraph("ORDEM DE SERVIÇO", ParagraphStyle("x", parent=st_b, alignment=TA_CENTER, fontSize=11))],
        [Paragraph(f"Nº {escape(ordem['numero'])}", ParagraphStyle("y", parent=st_tit, alignment=TA_CENTER))],
        [P(f"Abertura: {data_br(ordem.get('data_abertura'))}", st_c)],
        [P(f"Conclusão: {data_br(ordem.get('data_conclusao'))}" if ordem.get("data_conclusao") else "", st_c)],
        [P(f"Status: {ordem.get('status', '')}", st_c)],
    ], colWidths=[55 * mm])
    bloco_os.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, cor),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef4")),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    cab = Table([[bloco_oficina, bloco_os]], colWidths=[largura - 55 * mm, 55 * mm])
    cab.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    elementos += [cab, Spacer(1, 4 * mm)]

    def secao(titulo, linhas, col_widths):
        t = Table([[Paragraph(titulo, st_sec)] + [""] * (len(col_widths) - 1)] + linhas, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), cor),
            ("BOX", (0, 0), (-1, -1), 0.6, cor),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return t

    # ---------------- Cliente
    end = ", ".join(x for x in [cli.get("endereco"), cli.get("cidade"), cli.get("uf")] if x)
    w3 = [largura * 0.45, largura * 0.30, largura * 0.25]
    elementos.append(secao("DADOS DO CLIENTE", [
        [LV("Nome:", cli.get("nome")), LV("CPF/CNPJ:", cli.get("cpf_cnpj")), LV("RG:", cli.get("rg"))],
        [LV("Endereço:", end), LV("CEP:", cli.get("cep")), LV("Nasc.:", data_br(cli.get("nascimento")))],
        [LV("E-mail:", cli.get("email")), LV("Telefone:", cli.get("telefone")), LV("Celular:", cli.get("celular"))],
    ], w3))
    elementos.append(Spacer(1, 3 * mm))

    # ---------------- Veículo
    if vei:
        w4 = [largura * 0.25] * 4
        elementos.append(secao("DADOS DO VEÍCULO", [
            [LV("Placa:", vei.get("placa")), LV("Marca:", vei.get("marca")), LV("Modelo:", vei.get("modelo")),
             LV("Ano:", vei.get("ano"))],
            [LV("Tipo:", vei.get("tipo")), LV("Cor:", vei.get("cor")), LV("KM:", ordem.get("km")),
             LV("Motor:", vei.get("motor"))],
            [LV("Chassi:", vei.get("chassi")), "", "", ""],
        ], w4))
        elementos.append(Spacer(1, 3 * mm))

    if ordem.get("defeito_relatado"):
        elementos.append(secao("DEFEITO RELATADO / SOLICITAÇÃO", [[P(ordem["defeito_relatado"])]], [largura]))
        elementos.append(Spacer(1, 3 * mm))

    # ---------------- Itens
    def tabela_itens(titulo, itens):
        cw = [14 * mm, 22 * mm, largura - 14 * mm - 22 * mm - 26 * mm - 28 * mm, 26 * mm, 28 * mm]
        cab = [P("QTD", st_b), P("CÓDIGO", st_b), P("DESCRIÇÃO", st_b), P("VL. UNIT.", st_b), P("TOTAL", st_b)]
        linhas = [[P(numero_br(i["quantidade"]), st_c), P(i.get("codigo")), P(i["descricao"]),
                   P(moeda(i["valor_unitario"]), st_r), P(moeda(i["valor_total"]), st_r)] for i in itens]
        if not linhas:
            linhas = [["", "", P("—", st_c), "", ""]]
        t = Table([[Paragraph(titulo, st_sec), "", "", "", ""], cab] + linhas, colWidths=cw, repeatRows=2)
        t.setStyle(TableStyle([
            ("SPAN", (0, 0), (-1, 0)),
            ("BACKGROUND", (0, 0), (-1, 0), cor),
            ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#e8eef4")),
            ("BOX", (0, 0), (-1, -1), 0.6, cor),
            ("INNERGRID", (0, 1), (-1, -1), 0.25, colors.HexColor("#9aa8b5")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 2), (-1, -1), [colors.white, colors.HexColor("#f6f8fa")]),
        ]))
        return t

    itens = ordem.get("itens") or []
    elementos.append(tabela_itens("SERVIÇOS EXECUTADOS", [i for i in itens if i["tipo"] == "servico"]))
    elementos.append(Spacer(1, 3 * mm))
    elementos.append(tabela_itens("PEÇAS / PRODUTOS UTILIZADOS", [i for i in itens if i["tipo"] == "produto"]))
    elementos.append(Spacer(1, 3 * mm))

    # ---------------- Totais
    linhas_tot = [[P("Total de serviços:", st_r), P(moeda(ordem.get("total_servicos")), st_r)],
                  [P("Total de peças/produtos:", st_r), P(moeda(ordem.get("total_produtos")), st_r)]]
    if float(ordem.get("desconto") or 0):
        linhas_tot.append([P("Desconto:", st_r), P("- " + moeda(ordem["desconto"]), st_r)])
    linhas_tot.append([Paragraph("TOTAL GERAL:", ParagraphStyle("tg", parent=st_b, alignment=TA_RIGHT, fontSize=11)),
                       Paragraph(moeda(ordem.get("total_geral")),
                                 ParagraphStyle("tv", parent=st_b, alignment=TA_RIGHT, fontSize=11))])
    tot = Table(linhas_tot, colWidths=[largura - 40 * mm, 40 * mm])
    tot.setStyle(TableStyle([("LINEABOVE", (0, -1), (-1, -1), 0.8, cor),
                             ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    elementos.append(tot)

    if ordem.get("observacoes"):
        elementos.append(Spacer(1, 3 * mm))
        elementos.append(secao("OBSERVAÇÕES", [[P(ordem["observacoes"])]], [largura]))

    # ---------------- Assinaturas
    gap = 20 * mm
    ass = Table([
        ["", "", ""],
        [P(config.get("assinatura_oficina") or "RESPONSÁVEL PELA OFICINA", st_c), "",
         P(config.get("assinatura_cliente") or "DE ACORDO / PROPRIETÁRIO", st_c)],
    ], colWidths=[(largura - gap) / 2, gap, (largura - gap) / 2], rowHeights=[18 * mm, None])
    ass.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (0, 0), 0.6, colors.black),
        ("LINEBELOW", (2, 0), (2, 0), 0.6, colors.black),
    ]))
    bloco_final = [Spacer(1, 6 * mm), ass]
    if config.get("pdf_texto_rodape"):
        bloco_final += [Spacer(1, 4 * mm), P(config["pdf_texto_rodape"], st_peq)]
    elementos.append(KeepTogether(bloco_final))

    def rodape(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 8 * mm, f"OS Nº {ordem['numero']} — gerado em "
                                           f"{datetime.now().strftime('%d/%m/%Y %H:%M')}")
        canvas.drawRightString(A4[0] - 15 * mm, 8 * mm, f"Página {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(caminho_saida), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=12 * mm, bottomMargin=15 * mm,
                            title=f"Ordem de Serviço {ordem['numero']}",
                            author=config.get("oficina_nome") or "")
    doc.build(elementos, onFirstPage=rodape, onLaterPages=rodape)
    return str(caminho_saida)
