from shiny import App, reactive, render, ui
from shinyswatch import theme
from functools import partial
from asammdf import MDF
import pandas as pd
import SignalVerarbeitung.SignalAufzeichnen as sa
import SignalVerarbeitung.SignalHerbeischaffen as sh
import json
import time
from concurrent.futures import ThreadPoolExecutor
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3, landscape
from Image2Pdf import EMAJImageDraw
import plotly.graph_objs as go
import numpy as np

start_time = time.perf_counter()

mdfObjekte = []

class MDFDatei:
    def __init__(self, pfad: str):
        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad)
        self.ChannelList = [*self.MDFDatei.channels_db.keys()]

    def DateiSchließen(self):
        self.MDFDatei.close()

with open('Eingabe.json') as f:
    Datei = json.load(f)

    FilePfad = Datei['CheckedFiles']
    Inverter = Datei['Inverter']
    CAN = Datei['CAN']
    Intern = Datei['Intern']

[mdfObjekte.append(MDFDatei(pfad)) for pfad in FilePfad]

def Merger(Base : pd.DataFrame, ToMerge : pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(Base.sort_values('Time'), ToMerge, on = 'Time', direction = 'nearest')


app_ui = ui.page_fluid(
    ui.output_text_verbatim('Infobox'),
    ui.output_ui('DiagrammKarte'),
    ui.tags.style(
    """
        .card {
            --bs-card-border-width: 2px;
            --bs-card-border-color: #b8cbe3;
            box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
        }
    """),
    theme = theme.sandstone,
    width = '1600px'
    )

def Server(input, output, session):

    @render.text
    def Infobox():
        hinweis = '''
Der KuchenDiagramm zeigt, wie viel Prozent der ganzen Zeit, war EMAJ Aktiv
Der BarDiagramm zeigt, die Dauer der jeder EMAJ Aktiv Signal
Der Heatmap zeigt, wo die TorqComf Werten ligen, wenn sie im verschiedenen Gruppen getrennt sind'''
        return hinweis

    def AnZuEntscheider(AktivFunktion: pd.DataFrame) -> pd.DataFrame:
    
        anzuarray = np.insert(np.diff(AktivFunktion['EDCFAktiv']), 0, 0)
        anindex = np.where(anzuarray == 1)[0]
        zuindex = np.where(anzuarray == 255)[0]

        if len(anindex) != len(zuindex):
            minlen = min(len(anindex), len(zuindex))
            anindex = anindex[:minlen]
            zuindex = zuindex[:minlen]

        zeitdf = pd.DataFrame({
            'AnZeit': AktivFunktion['Time'][anindex].to_numpy(),
            'ZuZeit': AktivFunktion['Time'][zuindex].to_numpy()
        })

        return zeitdf

    def Verarbeitung(mdfObj):

        print(f"Anfang von Verarbeitung Funktion: {time.perf_counter() - start_time:.3f} seconds")
        mdfObjDatei = mdfObj.MDFDatei
        sh.QuelleAnsetzen(Inverter)
        channels = mdfObj.ChannelList
        Signale = ['EDCF_b_Actv_IeB', 'EDCF_M_TrqComf_Ie']
        [EDCFAktiv, EDCFOffset] = map(partial(sh.SignalPrüfen, channels), Signale)

        signalname = [EDCFAktiv, EDCFOffset]
        colname = ['EDCFAktiv', 'EDCFOffset']
        print(f"Direkt vor Signallese: {time.perf_counter() - start_time:.3f} seconds")

        with ThreadPoolExecutor(max_workers = len(signalname)) as pool:
            Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalname[i], colname[i]) for i in range(len(signalname))]
            SignalDatei = [res.result() for res in Signalresults]

        [EDCFAktivDatei, EDCFOffsetDatei] = [sig for sig in SignalDatei]

        print(f"Direkt nach Signallese: {time.perf_counter() - start_time:.3f} seconds")

        DiagrammDatei = Merger(EDCFAktivDatei, EDCFOffsetDatei)
        Diagramme = sa.EMAJZusätzlicheDiagramme(DiagrammDatei)
        print(f"Direkt vor Diagramme Plotten: {time.perf_counter() - start_time:.3f} seconds")
        kuchen = Diagramme.Kuchendiagramm()
        bar = Diagramme.Bardiagramm(AnZuEntscheider(DiagrammDatei))
        heat = Diagramme.Heatmap()

        print(f"Direkt nach Diagramme Plotten: {time.perf_counter() - start_time:.3f} seconds")

        return kuchen, bar, heat



    @render.ui
    def DiagrammKarte():
        cards = []
        kuchenfig, barfig, heatfig = [], [], []

        print(f"Direkt vor Loop im DiagrammKarte: {time.perf_counter() - start_time:.3f} seconds")
        for mdfObj in mdfObjekte:
            kuchen, bar, heat = Verarbeitung(mdfObj)
            kuchenfig.append(kuchen)
            barfig.append(bar)
            heatfig.append(heat)

        print(f"Direkt nach Loop im DiagrammKarte: {time.perf_counter() - start_time:.3f} seconds")

        for i, (kuchen, bar, heat) in enumerate(zip(kuchenfig, barfig, heatfig)):
            kuchenhtml = kuchen.to_html(full_html=True, include_plotlyjs='cdn')
            barhtml = bar.to_html(full_html=True, include_plotlyjs='cdn')
            heathtml = heat.to_html(full_html=True, include_plotlyjs='cdn')
            cards.append(
            ui.card(
                ui.h5(f"EMAJ — {mdfObjekte[i].Pfad.split('/')[-1]}"),
                ui.layout_columns(
                    ui.card(ui.h6('EMAJ Aktivzahl'), ui.tags.iframe(srcdoc=kuchenhtml, style="width:100%; height:500px; border:none;")),
                    ui.card(ui.h6('EMAJ jeder Dauer'), ui.tags.iframe(srcdoc=barhtml, style="width:100%; height:500px; border:none;")),
                    ui.card(ui.h6('EMAJ Heatmap'), ui.tags.iframe(srcdoc=heathtml, style="width:100%; height:500px; border:none;")),
                    col_widths= [4,4,4]),
                style = 
                '''
                --bs-card-border-width: 2px;
                --bs-card-border-color: #b8cbe3;
                box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                '''
                )
            )

        return ui.TagList(*cards)







app = App(app_ui, Server)

if __name__ == "__main__":
    app.run(launch_browser=True, port = 8029)

