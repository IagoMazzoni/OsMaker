from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

def gerar_pdf(ordem):
    nome_arquivo = f"OrdemServico_{ordem['id']}.pdf"
    c = canvas.Canvas(nome_arquivo, pagesize=A4)

    c.setFont("Helvetica-Bold", 18)
    c.drawString(200, 800, "Ordem de Serviço")

    c.setFont("Helvetica", 12)
    c.drawString(50, 750, f"ID: {ordem['id']}")
    c.drawString(50, 730, f"Cliente: {ordem['cliente']}")
    c.drawString(50, 710, f"Descrição: {ordem['descricao']}")
    c.drawString(50, 690, f"Valor: R$ {ordem['valor']:.2f}")
    c.drawString(50, 670, f"Data: {ordem['data']}")

    c.line(45, 660, 550, 660)
    c.drawString(50, 640, "Assinatura do Técnico: _______________________")
    c.drawString(50, 620, "Assinatura do Cliente: _______________________")

    c.save()
    return nome_arquivo
