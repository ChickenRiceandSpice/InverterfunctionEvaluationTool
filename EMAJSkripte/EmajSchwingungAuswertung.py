from shiny import App, reactive, render, ui
from shinyswatch import theme
from shinywidgets import output_widget, render_widget
import tkinter as tk
from functools import partial
from asammdf import MDF
import pandas as pd
import SignalVerarbeitung.SignalAufzeichnen as sa
import SignalVerarbeitung.SignalHerbeischaffen as sh
import json
import plotly.express as px
from pathlib import Path
import numpy as np
from concurrent.futures import ThreadPoolExecutor


mdfObjekte = []
minwerten = np.array([])
minzeiten = np.array([])
maxwerten = np.array([])
maxzeiten = np.array([])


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


app_ui = ui.page_fixed(
    ui.output_text_verbatim('VariablenZeigen'),
    # ui.input_action_button('Filewählen','File Auswählen'),
    # ui.output_text_verbatim('gelandeneFile', 'Ausgewähte File'),
    #ui.input_action_button('auswerten', 'Auswerten'),
    ui.output_ui('DiagrammKarte'),
    theme = theme.sandstone,
    width = '1600px'
    )

def Server(input, output, Session):

    def AnZuEntscheider(AktivFunktion: pd.DataFrame) -> pd.DataFrame:

        anzuarray = np.insert(np.diff(AktivFunktion['AktivFunction']), 0, 0)
        anindex = np.where(anzuarray == 1)[0]
        zuindex = np.where(anzuarray == 255)[0]

        zeittuple = list(zip(anindex, zuindex))

        return zeittuple


    def Vorbereitung(mdfObj):
        #global maxwerten, minwerten, maxzeiten, minzeiten
        minwerten = np.array([])
        minzeiten = np.array([])
        maxwerten = np.array([])
        maxzeiten = np.array([])
        mdfObjDatei = mdfObj.MDFDatei
        sh.QuelleAnsetzen(Inverter)
        channels = mdfObj.ChannelList

        Signale = ['EDCF_M_TrqComf_Ie', 'EDCF_b_Actv_IeB', 'EDIN_n_SpdMechRaw_Ie']

        [TorqueComfort, AktivFunction, Drehzahl] = map(partial(sh.SignalPrüfen, channels), Signale)
        SignaleName = [TorqueComfort, AktivFunction, Drehzahl]
        colName = ['TorqueComfort', 'AktivFunction', 'Drehzahl']

        with ThreadPoolExecutor(max_workers = len(SignaleName)) as pool:
            Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, SignaleName[i], colName[i]) for i in range(len(SignaleName))]
            SignalData = [res.result() for res in Signalresults]

        [TorqueComfortDatei, AktivFunctionDatei, DrehzahlDatei] = [sig for sig in SignalData]

        zeittuple = AnZuEntscheider(AktivFunctionDatei)
        for i, (an,zu) in enumerate(zeittuple):
            maxwert = np.where(TorqueComfortDatei['TorqueComfort'][an:zu] == max(TorqueComfortDatei['TorqueComfort'][an:zu]))[0]
            minwert = np.where(TorqueComfortDatei['TorqueComfort'][an:zu] == min(TorqueComfortDatei['TorqueComfort'][an:zu]))[0]

            maxwert += an
            minwert += an
            maxwerten = np.append(maxwerten,TorqueComfortDatei['TorqueComfort'][maxwert[0]])
            maxzeiten = np.append(maxzeiten,TorqueComfortDatei['Time'][maxwert[0]])
            minwerten = np.append(minwerten,TorqueComfortDatei['TorqueComfort'][minwert[0]])
            minzeiten = np.append(minzeiten,TorqueComfortDatei['Time'][minwert[0]])


        return (maxwerten, maxzeiten, minwerten, minzeiten)
        

    @render.text
    def VariablenZeigen():
        with open('Eingabe.json') as f:
            Datei = json.load(f)
            inv = {'Inverter': Datei['Inverter']}
            checkedfiles = [file.split('/')[-1] for file in Datei['CheckedFiles']]
            Signale = {'CAN': Datei['CAN'], 'Intern' : Datei['Intern']}

            return inv, checkedfiles, Signale



    @render.ui
    def DiagrammKarte():
        ergebnisse = []
        cards = []

        for mdfObj in mdfObjekte:
            ergebnis = Vorbereitung(mdfObj)
            ergebnisse.append(sa.EmajSchwingungPlot(ergebnis, mdfObj.Pfad.split('/')[-1]))

        for i, fig in enumerate(ergebnisse):
            html = fig.to_html(full_html=True, include_plotlyjs='cdn')
            cards.append(
                ui.card(
                        ui.h5(f"EMAJSchwingung — {mdfObj.Pfad.split('/')[-1]}"),
                        ui.tags.iframe(srcdoc=html, style="width:100%; height:500px; border:none;"),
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