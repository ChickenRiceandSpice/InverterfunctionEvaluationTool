from pathlib import Path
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
import subprocess, webbrowser, socket, threading, time

papsize = A3

start_time = time.perf_counter()


class MDFDatei:
    def __init__(self, pfad: str):
        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad)
        self.ChannelList = [*self.MDFDatei.channels_db.keys()]

    def DateiSchließen(self):
        self.MDFDatei.close()


mdfObjekte = []
EndZeiten = []
ergebnisse = []
Fehler = ['Keine Fehler gefunden']
ersterLauf = True
Prozesse = {'Auswertung': None, 'GraphAuswertung': None}
channelList = reactive.value([])

SollMomentCAN = reactive.value([])
SollMomentIntern = reactive.value([])

EDCFAktivCAN = reactive.value([])
EDCFAktivIntern = reactive.value([])
AktivProzent = reactive.value([])

EDCFOffsetCAN = reactive.value([])
EDCFOffsetIntern = reactive.value([])

MotorDrehzahlCAN = reactive.value([])
MotorDrehzahlIntern = reactive.value([])

# Liest die ausgewählten Eingaben
with open('Eingabe.json') as f:
            Datei = json.load(f)

            FilePfad = Datei['CheckedFiles']
            Inverter = Datei['Inverter']
            CAN = Datei['CAN']
            Intern = Datei['Intern']

[mdfObjekte.append(MDFDatei(pfad)) for pfad in FilePfad]



def Merger(Base : pd.DataFrame, ToMerge : pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(Base.sort_values('Time'), ToMerge, on = 'Time', direction = 'nearest')

# App UI
app_ui = ui.page_fixed(
    ui.output_text_verbatim('VariablenZeigen'),
    ui.output_text_verbatim('FehlerMeldung'),
    ui.layout_columns(
        ui.input_checkbox('CAN', 'CAN', value = True),
        ui.input_checkbox('Intern', 'Intern', value = False),
        ui.input_action_button('speichern', 'Als PDF Speichern'),
        ui.input_action_button('schwingung', 'EMAJ Schwingung Auswertung'),
        ui.input_action_button('plotten', 'EMAJ Plots Auswertung'),
        col_widths=[2,2,2,3,3]
    ),
    ui.output_ui('DiagrammKarte'),
    ui.tags.style("""
            .shiny-notification {
                background-color: #000000 !important;
                color: #FFFFFF !important;
                border-radius: 10px !important;
                width: 300px !important;
                height: 100px !important;
            }
            """),
    theme = theme.sandstone,
    width = '1600px',
)

# Server Funktionen
def server(input, output, session):

    def open_when_ready(port):
        for _ in range(60):
            try:
                s = socket.create_connection(("localhost", port), timeout=1)
                s.close()
                break
            except OSError:
                time.sleep(0.5)
        webbrowser.open("http://localhost:" + str(port))

    @reactive.effect
    def ToggleVisibilityCAN():
        if input['CAN']() == True:
            ui.update_checkbox('Intern', value = False)
    
    @reactive.effect
    def ToggleVisibilityIntern():
        if input['Intern']() == True:
            ui.update_checkbox('CAN', value = False)

# Hauptfunktion, im Bezug auf Datei Verarbeitung
    def EMAJCAN(mdfObj):
         # Datei Verarbeitung, um zu plotten
        PlotDateiCANMax = pd.DataFrame()
        PlotDateiCANMin = pd.DataFrame()
        PlotDateiInternMax = pd.DataFrame()
        PlotDateiInternMin = pd.DataFrame()


        print(f" direkt vor HauptFunction: {time.perf_counter() - start_time:.3f} seconds")
        mdfObjDatei = mdfObj.MDFDatei
        sh.QuelleAnsetzen(Inverter)
        channels = mdfObj.ChannelList

        # Signale Lesen
        if Inverter == 'INV1':
            Signale = ['PT4_INV1Ctrl_RPM_ST3', 'EDCF_n_SpdMechFilt_Ve', 'PT4_INV1Ctrl_AJ_Actv_ST3', 
                                            'EDCF_b_Actv_IeB', 
                                            'PT4_INV1Ctrl_TrqComf_ST3', 'EDCF_M_TrqComf_Ie', 'EDBL_bf_BattLimActvInt_VeUC',
                                            'EDIN_e_DcuGbxOpenStat_IeUC']
                    
            [motorDrehzahlCAN, motorDrehzahlIntern, 
            edcfAktivCAN, edcfAktivIntern, 
            edcfOffsetCAN, edcfOffsetIntern, EdblBatLim, DCUStatusIntern] = map(partial(sh.SignalPrüfen, channels), Signale)

        if Inverter == 'INV2':

            Signale = ['PT4_INV2Ctrl_RPM_ST3', 'EDCF_n_SpdMechFilt_Ve', 'PT4_INV2Ctrl_AJ_Actv_ST3', 
                                                        'EDCF_b_Actv_IeB', 
                                                        'PT4_INV2Ctrl_TrqComf_ST3', 'EDCF_M_TrqComf_Ie']
                                
            [
            motorDrehzahlCAN, motorDrehzahlIntern, 
            edcfAktivCAN, edcfAktivIntern, 
            edcfOffsetCAN, edcfOffsetIntern] = map(partial(sh.SignalPrüfen, channels), Signale)

        print(f" direkt vor Signallese: {time.perf_counter() - start_time:.3f} seconds")

        signalname = [motorDrehzahlCAN, motorDrehzahlIntern, edcfAktivCAN, edcfAktivIntern, edcfOffsetCAN, edcfOffsetIntern] 
        colname = ['MotorDrehzahlCAN', 'MotorDrehzahlIntern', 'EDCFAktiv', 'EDCFAktiv', 'EDCFOffset', 'EDCFOffset'] 

        try:
            with ThreadPoolExecutor(max_workers = len(signalname)) as pool:
                Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalname[i], colname[i]) for i in range(len(signalname))]
                SignalData = [res.result() for res in Signalresults]

        except:
            global Fehler
            Fehler.append('Keine Signale gefunden')
            return Fehler

        [MotorDrehzahlCANDatei, MotorDrehzahlInternDatei, EDCFAktivCANDatei, EDCFAktivInternDatei, EDCFOffsetCANDatei, EDCFOffsetInternDatei]  = [signame for signame in SignalData]

        print(f" direkt nach Signallese: {time.perf_counter() - start_time:.3f} seconds")

        EDCFAktivCANDatei['EDCFAktiv'] = EDCFAktivCANDatei['EDCFAktiv'].replace({b'TRUE': 1 , b'FALSE' : 0})

        # Aktivprozent Berechnung
        AktivProzentCAN = round(100 * EDCFAktivCANDatei['EDCFAktiv'].eq(1).mean(),3)

        if Inverter == 'INV1':  
            DCUStatusInternDatei =  sh.getSignal(mdfObjDatei, DCUStatusIntern, 'DCUStatusIntern')
            EDCFAktivInternDatei = pd.merge_asof(EDCFAktivInternDatei.sort_values('Time'), DCUStatusInternDatei, on = 'Time', direction= 'nearest')
            AktivProzentIN = round(100 * (EDCFAktivInternDatei['EDCFAktiv'].eq(1) & EDCFAktivInternDatei['DCUStatusIntern'].eq(b'CLSD')).mean(),3)
            
        if Inverter == 'INV2':  
            AktivProzentIN = round(100 * EDCFAktivInternDatei['EDCFAktiv'].eq(1).mean(),3)

        AktivProzent.set(AktivProzentIN)

        AnZuZeitTupleCAN = sh.AktivZeit(EDCFAktivInternDatei)
        AnZuZeitTupleIntern = sh.AktivZeit(EDCFAktivInternDatei)

        (PlotDateiCANMax['MaxWerten'], PlotDateiCANMin['MinWerten'],
        PlotDateiCANMax['Zeit'], PlotDateiCANMin['Zeit']) = sh.MaxMinWerten(EDCFOffsetCANDatei, AnZuZeitTupleCAN)

        (PlotDateiInternMax['MaxWerten'], PlotDateiInternMin['MinWerten'],
        PlotDateiInternMax['Zeit'], PlotDateiInternMin['Zeit']) = sh.MaxMinWerten(EDCFOffsetInternDatei, AnZuZeitTupleIntern)
        
        PlotDateiCANMax['MotorDrehzahl'] = Merger(PlotDateiCANMax[['Zeit']].rename(columns={'Zeit': 'Time'}), MotorDrehzahlCANDatei)['MotorDrehzahlCAN']
        PlotDateiCANMin['MotorDrehzahl'] = Merger(PlotDateiCANMin[['Zeit']].rename(columns={'Zeit': 'Time'}), MotorDrehzahlCANDatei)['MotorDrehzahlCAN']

        PlotDateiInternMax['MotorDrehzahl'] = Merger(PlotDateiInternMax[['Zeit']].rename(columns={'Zeit': 'Time'}), MotorDrehzahlInternDatei)['MotorDrehzahlIntern']
        PlotDateiInternMin['MotorDrehzahl'] = Merger(PlotDateiInternMin[['Zeit']].rename(columns={'Zeit': 'Time'}), MotorDrehzahlInternDatei)['MotorDrehzahlIntern']

        print(f" direkt nach HauptFunction: {time.perf_counter() - start_time:.3f} seconds")

        return (sa.PlotEMAJ(PlotDateiCANMax, PlotDateiCANMin, PlotDateiInternMax, PlotDateiInternMin), AktivProzentCAN, AktivProzentIN)
        

    @reactive.effect
    @reactive.event(input.schwingung)
    def SchwingungAuswertung():
        ui.notification_show('EMAJ Schwingung Auswertung ladet sich', duration = 5)
        if Prozesse['Auswertung'] is not None:
            Prozesse['Auswertung'].terminate()
            Prozesse['Auswertung'].wait()

        Prozesse['Auswertung'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'EMAJSkripte/EmajSchwingungAuswertung.py'),
                "--port",
                "8029"
            ])

        threading.Thread(target=open_when_ready, args=(8029,), daemon=True).start()


    @reactive.effect
    @reactive.event(input.plotten)
    def EMAJGraphAuswertung():
        ui.notification_show('EMAJ Graph Auswertung ladet sich im Kürze', duration = 5)
        if Prozesse['GraphAuswertung'] is not None:
            Prozesse['GraphAuswertung'].terminate()
            Prozesse['GraphAuswertung'].wait()

        Prozesse['GraphAuswertung'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'EMAJSkripte/EMAJZusätzlicheGraphs.py'),
                "--port",
                "8026"
            ])
        Prozesse['GraphAuswertung']

        threading.Thread(target=open_when_ready, args=(8026,), daemon=True).start()


    @render.text
    def VariablenZeigen():
        with open('Eingabe.json') as f:
            Datei = json.load(f)
            inv = {'Inverter': Datei['Inverter']}
            checkedfiles = [file.split('/')[-1] for file in Datei['CheckedFiles']]
            Signale = {'CAN': Datei['CAN'], 'Intern' : Datei['Intern']}

            return inv, checkedfiles, Signale


    @reactive.effect
    @reactive.event(input.speichern, ignore_init= True)
    def GraphsSpeichern():
        pdf = canvas.Canvas('C:/Users/YAARANE/emajreport.pdf', pagesize= landscape(papsize))
        width, height = landscape(papsize)
        pdf.setFont("Times-Bold", 35)
        pdf.setFillColorRGB(0, 0, 0)
        pdf.drawString(20, 1150, 'EMAJ - ')
        for i, (emajfig, aktivcan, aktivintern) in enumerate(ergebnisse):
            pdf.setFont("Times-Bold", 25)
            pdf.drawString(500, 1150, f'Filename - {mdfObjekte[i].Pfad.split('/')[-1]}')
            
            try:
                emajfigBytes = emajfig.to_image(format = 'png')
            except:
                emajfigBytes = go.Figure().to_image(format = 'png')

            EMAJImageDraw(pdf, emajfigBytes, aktivcan, aktivintern)
            pdf.showPage()

        pdf.save()

        ui.notification_show('Fertig')



    # Hauptfunktion, im Bezug auf die Plotten zeichnen
    @render.ui
    def DiagrammKarte():
        cards = []
        global ergebnisse, ersterLauf
        EndZeiten.clear()
        if ersterLauf:
            for mdfObj in mdfObjekte:
                AktivProzent.set([])
                ergebnisse.append(EMAJCAN(mdfObj))

        try:
            for (i, ergebnis) in enumerate(ergebnisse):
                if input['CAN']():
                    ergebnis[0].data[0].visible = True
                    ergebnis[0].data[1].visible = True
                    ergebnis[0].data[2].visible = False
                    ergebnis[0].data[3].visible = False

                if input['Intern']():
                    ergebnis[0].data[0].visible = False
                    ergebnis[0].data[1].visible = False
                    ergebnis[0].data[2].visible = True
                    ergebnis[0].data[3].visible = True

                html = ergebnis[0].to_html(full_html=True, include_plotlyjs='cdn')
                cards.append(
                ui.card(
                    ui.layout_columns(
                    ui.h5(f"EMAJ — {FilePfad[i].split('/')[-1]}"),
                    ui.tags.span(f'Aktiv Prozent CAN: {ergebnis[1]} %', style='font-size: 17px;'),
                    ui.tags.span(f'Aktiv Prozent Intern: {ergebnis[2]} %', style='font-size: 17px;'),       
                    col_widths= [6,3,3]),
                    ui.tags.iframe(srcdoc=html, style="width:100%; height:500px; border:none;"),
                    style = 
                    '''
                    --bs-card-border-width: 2px;
                    --bs-card-border-color: #b8cbe3;
                    box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);

                    '''
                    )
                )

            ersterLauf = False
            print(f"end: {time.perf_counter() - start_time:.3f} seconds")
            return ui.TagList(*cards)

        except:
            cards.append(
                        ui.card(
                            ui.h5('Graphs kann nicht geplottet werden'),
                            style = 
                            '''
                            --bs-card-border-width: 2px;
                            --bs-card-border-color: #b8cbe3;
                            box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
        
                            '''
                            )
                        )
            return ui.TagList(*cards)


    @render.text
    def FehlerMeldung():
        global Fehler
        if len(Fehler) != 1:
            Fehler.pop(0)
            return Fehler
        else:
            return Fehler[0]

        
app = App(app_ui, server)

if __name__ == "__main__":
    app.run(launch_browser=True, port = 8005)



