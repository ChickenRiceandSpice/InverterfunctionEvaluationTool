from shiny import App, reactive, render, ui
from shinyswatch import theme
from shinywidgets import output_widget, render_widget
from functools import partial, reduce
#from tkinter.filedialog import askopenfilename
from asammdf import MDF
import pandas as pd
import SignalVerarbeitung.SignalAufzeichnen as sa
import SignalVerarbeitung.SignalHerbeischaffen as sh
import json
import numpy as np
import plotly.express as px
import time
from concurrent.futures import ThreadPoolExecutor

start_time = time.perf_counter()

EDSCPlots = []
ErsterLauf = True

# Class, um die wichtige MDF Funktionen für jede Objekt effizienter zusammenzufbinden
class MDFDatei:
    def __init__(self, pfad: str):
        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad)
        self.ChannelList = [*self.MDFDatei.channels_db.keys()]

    def DateiSchließen(self):
        self.MDFDatei.close()

# Liest die Eingabe, die der Benutzer ausgewählt hat
with open('Eingabe.json') as f:
    Datei = json.load(f)

    FilePfad = Datei['CheckedFiles']
    Inverter = Datei['Inverter']
    CAN = Datei['CAN']
    Intern = Datei['Intern']
    Namengebung = Datei['Namengebung']



def Merger(Base : pd.DataFrame, ToMerge : pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(Base.sort_values('Time'),
                         ToMerge.sort_values('Time'),
                         on = 'Time',
                         direction = 'nearest'
                         )


# Fügt alle Fehlernachrichtungen zusammen
def FehlerAussage(MergedSignals : pd.DataFrame, indices: np.array, filename: str):
    Zeiten = MergedSignals['Time'].to_numpy(copy = False)
    for i in indices:
        FehlerTyp.append(f'{filename} - Datei um {Zeiten[i]:.3f} kann nicht geplottet werden')


mdfObjekte = []
FehlerTyp = ['Keine Fehler in den geplottenen Dateien gefunden \n']
SchaltModeDict = {0: 'FAST', 1: 'NORM', 2: 'SILENT'}
DCUCtrlDict = {b'DCUM_EM_CtrlStOff': 0, b'DCUM_EM_PCtrl' : 1, b'DCUM_EM_XCtrl': 2, b'DCUM_EM_NCtrl': 3, b'DCUM_EM_ICtrl': 4}

[mdfObjekte.append(MDFDatei(pfad)) for pfad in FilePfad]


# UI Anteil des Tools
app_ui = ui.page_fluid(
    #ui.output_text_verbatim('VariablenZeigen'),
    ui.tags.label('Fehler Meldung',style = 'font-size:20px;'),
    ui.output_text_verbatim('FehlerMeldung'),
    ui.output_text_verbatim('InfoBox'),
    ui.output_ui('DiagrammKarte'),
    ui.tags.style("""
                #FehlerMeldung {height: 250px; overflow-y: auto;}
                #InfoBox {width: 800px; overflow-x: auto; font-family: fangsong;}
                """
                  ),
    theme = theme.sandstone,
    width = '1600px'
)



# Berechnet die Schlißzeit und gibt None aus, wenn eine Diskrepanz im Signal besteht
def PlotDateiVerarbeitung(MergedSignalsAn: pd.DataFrame, MergedSignalsZu: pd.DataFrame):

    print(f"direkt am Anfang des Verarbeitungsfunktion: {time.perf_counter() - start_time:.3f} seconds")

    if len(MergedSignalsAn) == len(MergedSignalsZu):
        SchließZeit = MergedSignalsZu['Time'].to_numpy() - MergedSignalsAn['Time'].to_numpy()

        PlotDatei = pd.DataFrame({
            'Time': MergedSignalsZu['Time'].reset_index(drop=True),
            'SchließZeit': SchließZeit,
            'SollDrehzahl': MergedSignalsZu['SollDrehzahl'].reset_index(drop=True),
            'SpdError': MergedSignalsZu['SpdError'].reset_index(drop = True),
            'SchaltMode': MergedSignalsZu['SchaltMode'].reset_index(drop=True),
            'FeedFwdTerm' : MergedSignalsZu['FeedFwdTerm'].reset_index(drop=True),
            'Pterm' : MergedSignalsZu['Pterm'].reset_index(drop=True),
            'Iterm' : MergedSignalsZu['Iterm'].reset_index(drop=True),
            'IstMoment' : MergedSignalsZu['IstMoment'].reset_index(drop=True),
            'SummeMoment' : MergedSignalsZu['SummeMoment'].reset_index(drop=True)
        })

        #PlotDatei = PlotDatei[PlotDatei['SchließZeit'] < 2].reset_index(drop = True)
        return PlotDatei
    
    elif len(MergedSignalsAn) != len(MergedSignalsZu):
        return None


# Hauptfunktion
def EDSCPlotten(mdfObj, name):

    print(f"direkt am Anfang des Hauptfunktions: {time.perf_counter() - start_time:.3f} seconds")

    mdfObjDatei = mdfObj.MDFDatei
    sh.QuelleAnsetzen(Inverter)
    channels = mdfObj.ChannelList

    print(f"direkt vor Signallese: {time.perf_counter() - start_time:.3f} seconds")
    if Inverter == 'INV1':
        try:
            Signale = ['EDSC_n_SpdCmdAftLimFlt_Ve','EDSC_n_SpdMechFiltLimHybHys_Ve','EDSC_n_SpdErr_Ve',
                    'EDS_e_DcuGbxOpenRq_IeUC','EDIN_e_SpdCtrlDynMdRq_IeUC','EDSC_b_EnblRamp_VeB','EDSC_b_SpdCtrlEnblActv_VeB', 'DcuCtrlr_st_BLDCModeReq',
                    'EDSC_M_FeedFwdTermLp_Ve','EDSC_M_PtermRampFctr_Ve','EDSC_M_ItermRampFctr_Ve','EDS_M_TrqEstValFilt','EDSC_M_TrqCmd_Ie']

            [SollDrehzahl, IstDrehzahl, SpdError, GetriebeStatus, 
            SchaltMode, RampSignal, EDSCAktiv, DCUCtrl, FeedFwdTerm,
            Pterm, Iterm, IstMoment, SummeMoment]          = map(partial(sh.SignalPrüfen, channels), Signale)


            signalname = [SollDrehzahl, IstDrehzahl, SpdError, GetriebeStatus, SchaltMode, RampSignal, EDSCAktiv, DCUCtrl, FeedFwdTerm, Pterm, Iterm, IstMoment, SummeMoment] 
            colname = ['SollDrehzahl', 'IstDrehzahl', 'SpdError', 'GetriebeStatus', 'SchaltMode', 'RampSignal', 'EDSCAktiv', 'DCUCtrl', 'FeedFwdTerm', 'Pterm', 'Iterm', 'IstMoment', 'SummeMoment']

            with ThreadPoolExecutor(max_workers = len(Signale)) as pool:
                Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalname[i], colname[i]) for i in range(len(signalname))]
                SignalData = [res.result() for res in Signalresults]

        except Exception as e:
            FehlerTyp[0] = f'Ein oder mehrere Signale fehlen. Bitte Prüfen Sie, ob das File {name} richtige Signale haben '
            return FehlerTyp[0]


    print(f"direkt nach Signallese: {time.perf_counter() - start_time:.3f} seconds")

    [SollDrehzahlDatei, IstDrehzahlDatei, SpdErrorDatei, GetriebeStatusDatei, 
    SchaltDatei, RampSignalDatei, EDSCAktivDatei, DCUCtrlDatei,
    FeedFwdTermDatei, PtermDatei, ItermDatei, IstMomentDatei, SummeMomentDatei]  = [sigdatei for sigdatei in SignalData]

    SchaltDatei = (SchaltDatei).replace(SchaltModeDict)
    DCUCtrlDatei = (DCUCtrlDatei).replace(DCUCtrlDict)

    SignaleDateien = [SollDrehzahlDatei, IstDrehzahlDatei, SpdErrorDatei, GetriebeStatusDatei, SchaltDatei, RampSignalDatei, EDSCAktivDatei, DCUCtrlDatei, FeedFwdTermDatei, PtermDatei, ItermDatei, IstMomentDatei, SummeMomentDatei]

    MergedSignals = reduce(lambda SollDrehzahlDatei, x: pd.merge(SollDrehzahlDatei, x, on= 'Time', how = 'left'), SignaleDateien)

    BeginnBedingung = (MergedSignals['RampSignal'] == 1) & ((MergedSignals['GetriebeStatus'] == b'CLS_PROP') | (MergedSignals['GetriebeStatus'] == b'CLS_RECUP'))
    EndBedingung = np.where(((np.diff(MergedSignals['DCUCtrl']) > 0)) & ((MergedSignals['GetriebeStatus'] == b'CLS_PROP') | (MergedSignals['GetriebeStatus'] == b'CLS_RECUP'))[:-1])[0]+1

    MergedSignalsAn = MergedSignals[BeginnBedingung]
    MergedSignalsZu = MergedSignals.loc[EndBedingung]

    if len(MergedSignalsAn) > len(MergedSignalsZu):
        indices = np.where(np.diff(MergedSignalsAn['Time']) < 1)
        FehlerAussage(MergedSignalsAn, indices[0]+1, name)
        MergedSignalsAn = MergedSignalsAn.drop(MergedSignalsAn.index[indices[0]+1])

    if len(MergedSignalsAn) < len(MergedSignalsZu):
        indices = np.where(np.diff(MergedSignalsZu['Time']) < 1)
        FehlerAussage(MergedSignalsZu, indices[0], name)
        MergedSignalsZu = MergedSignalsZu.drop(MergedSignalsZu.index[indices[0]])

    print(f"am Ende des Hauptfunktions: {time.perf_counter() - start_time:.3f} seconds")
        
    return sa.EDSCPlot(PlotDateiVerarbeitung(MergedSignalsAn, MergedSignalsZu), name)



# Server Anteil des Tools
def Server(input, output, session):
    
    # @render.text
    # def VariablenZeigen():
    #     inv = {'Inverter': Datei['Inverter']}
    #     checkedfiles = [file.split('/')[-1] for file in Datei['CheckedFiles']]
    #     Signale = {'CAN': Datei['CAN'], 'Intern' : Datei['Intern']}

    #     return inv, checkedfiles, Signale
       
    @render.ui
    def DiagrammKarte():
        print(f"direkt am Anfang des Diagrammkarte: {time.perf_counter() - start_time:.3f} seconds")
        cards = []
        global ErsterLauf, EDSCPlots, FehlerTyp
        if len(mdfObjekte) == 0:
            FehlerTyp = ['Kein File ausgewählt']
            return ui.TagList(cards)

        EDSCPlots.clear()
        # Erstellt alle Figuren als tuple von jeden File
        for mdfObj in mdfObjekte:
            EDSCPlots.append(EDSCPlotten(mdfObj, name = mdfObj.Pfad.split('/')[-1]))

        # Sammelt die gesamte jeweilige Figure
        schließfig, spderrfig, fehler = sa.EDSCPlotSammeln(EDSCPlots)

        FehlerTyp += fehler
        htmlschließ = schließfig.to_html(full_html=True, include_plotlyjs='cdn')
        htmlspderror = spderrfig.to_html(full_html=True, include_plotlyjs='cdn')
        cards.append(
                ui.card(
                    ui.layout_columns(
                        ui.card(
                        ui.tags.iframe(srcdoc=htmlschließ, style="width:100%; height:500px; border:none;")),
                        ui.card(
                        ui.tags.iframe(srcdoc=htmlspderror, style="width:100%; height:500px; border:none;")),
                        col_widths = [6,6]
                    ),
                        style =
                            '''
                            --bs-card-border-width: 1px;
                            --bs-card-border-color: #b8cbe3;
                            box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                            '''
                    )
            )

        print(f"am Ende des Diagrammkarte: {time.perf_counter() - start_time:.3f} seconds")
        return ui.TagList(cards)


    @render.text
    def FehlerMeldung():
        return "\n".join(list(dict.fromkeys(FehlerTyp)))

    @render.text
    def InfoBox():
        xSignal = 'EDSC_n_SpdCmdAftLimFlt_Ve'
        infostring = (f'Signal auf x-Achse: {xSignal} in rpm \nSignal auf y-Achse: Schließzeit in Sekunde \nberechnet zwischen die An und Zu Zeitpunkte im {xSignal}\n'
                      + f"An Bedingung : EDSC_b_EnblRamp_VeB == 1 und EDS_e_DcuGbxOpenRq_IeUC = CLS_PROP oder CLS_RECUP\n"
                      + f"Zu Bedingung : DcuCtrlr_st_BLDCModeReq > 0 und EDS_e_DcuGbxOpenRq_IeUC = CLS_PROP oder CLS_RECUP")
        return infostring



app = App(app_ui, Server)
if __name__ == '__main__':
    app.run(launch_browser = True, port = 8052)
