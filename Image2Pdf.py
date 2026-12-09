import io
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Table, TableStyle

def Imagedraw(pdf, Stromfig, Stromhist, Spannungsfig, Spannungshist):

    StromFig, StromHist, SpannungsFig, SpannungsHist = io.BytesIO(Stromfig), io.BytesIO(Stromhist), io.BytesIO(Spannungsfig), io.BytesIO(Spannungshist)
    Stromfigimg = ImageReader(StromFig)
    Stromhistimg = ImageReader(StromHist)
    Spannungsfigimg = ImageReader(SpannungsFig)
    Spannungshistimg = ImageReader(SpannungsHist)

    pdf.drawImage(Stromfigimg, 20, 570, width = 800, height = 530)
    pdf.rect(x = 20, y = 570, width = 800, height = 500)

    pdf.drawImage(Stromhistimg, 870,570, width = 800, height = 530)
    pdf.rect(x = 870, y = 570, width = 800, height = 500)

    pdf.drawImage(Spannungsfigimg, 20,10, width = 800, height = 530)
    pdf.rect(x = 20, y = 10, width = 800, height = 500)

    pdf.drawImage(Spannungshistimg, 870,10, width = 800, height = 530)
    pdf.rect(x = 870, y = 10, width = 800, height = 500)


def EMAJImageDraw(pdf, emajfig, aktivcan, aktivintern):
    emajfig = io.BytesIO(emajfig)
    emajfigimg = ImageReader(emajfig)

    pdf.drawImage(emajfigimg, 10, 400, width = 800, height = 450)
    pdf.rect(x = 10, y = 400, width = 800, height = 450)

    data = [
        ['Aktiv Prozent', 'Wert'],
        ['Aktiv Prozent Can', aktivcan],
        ['Aktiv Prozent Intern', aktivintern]
    ]

    table = Table(
        data,
        colWidths=[220, 120],
        rowHeights=[45, 45, 45],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 25),
                ('BACKGROUND', (0, 0), (-1, 0), '#D9E2F3'),
                ('BACKGROUND', (0, 1), (-1, -1), '#F6F8FC'),
                ('GRID', (0, 0), (-1, -1), 1.0, '#000000'),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('ALIGN', (1, 1), (1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ]
        )
    )

    table.wrapOn(pdf, 800, 400)
    table.drawOn(pdf, 800, 360)




