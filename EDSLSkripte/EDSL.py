from shiny import App, reactive, render, ui
from shinyswatch import theme
from functools import partial
import numpy as np
import pandas as pd
from asammdf import MDF
import SignalVerarbeitung.SignalAufzeichnen as sa
import SignalVerarbeitung.SignalHerbeischaffen as sh
import json
from concurrent.futures import ThreadPoolExecutor


class MDFDatei:
    def __init__(self, pfad: str):
        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad)
        self.ChannelList = [*self.MDFDatei.channels_db.keys()]

    def DateiSchließen(self):
        self.MDFDatei.close()


def Merger(Base : pd.DataFrame, ToMerge : pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(Base.sort_values('Time'),
                         ToMerge.sort_values('Time'),
                         on = 'Time',
                         direction = 'nearest'
                         )

with open('Eingabe.json') as f:
    Datei = json.load(f)

    FilePfad = Datei['CheckedFiles']
    Inverter = Datei['Inverter']
    CAN = Datei['CAN']
    Intern = Datei['Intern']
    Namengebung = Datei['Namengebung']

Angehakt = reactive.value(['eats1_6v2'])
mdfObjekte = []
ErsterLauf = True
EDSLPlots = []
ASRZeit = []
BSRZeit = []
FehlerTyp = ['Keine Fehler gefunden']
[mdfObjekte.append(MDFDatei(pfad)) for pfad in FilePfad]

ÜbersetzungswertenVorder = {'eats1_6v2' : 9.984, 'eats1_6v4' : 9.237, 'eats1_6v4_1' : 8.0262, 'eats1_6v5_1' : 12.064, 'eats1_6v1_7' : 11.52,
                            'eats1_6v1_7_2' : 14.6}

ÜbersetzungswertenHinter = {'eats2_x1Gang': 11.123, 'eats2_x2Gang': 5.03, 'eats2_xInPhase1Gang' : 10.81445, 'eats2_xInPhase2Gang': 4.90918,
                            'ChEMake': 10.955, 'ChEBuy': 11.67, 'eats1_8': 12.0, 'eats1_8_2': 9.8}


keyslist = list(ÜbersetzungswertenVorder.keys())
_ = keyslist.pop(0)
Übersetzungswerthinter = 11.123
Übersetzungswertvorder = 9.984

app_ui = ui.page_fluid(
    ui.output_text_verbatim('Hinweis'),
    ui.layout_columns(
    ui.div(
        ui.row(
        ui.input_checkbox('vorder', 'Vorderachse'),
                                ui.row(
                                ui.tags.label('Übersetzungswert'),
                                ui.layout_columns(
                                    (
                                ui.input_checkbox('eats1_6v2', 'eATS1.6 V2 : 9,984', value = True),
                                ui.input_checkbox('eats1_6v4', 'eATS1.6 V4 : 9,237'),
                                ui.input_checkbox('eats1_6v4_1', 'eATS1.6 V4.1 : 8,0262'),
                                ),
                                (
                                ui.input_checkbox('eats1_6v5_1', 'eATS1.6 V5.1 : 12,064'),
                                ui.input_checkbox('eats1_6v1_7', 'eATS1.6 V1.7 : 11,52'),
                                ui.input_checkbox('eats1_6v1_7_2', 'eATS1.6 V1.7.2 : 14,6'),
                                ),
                                col_widths= [6,6]
                                )
                                ),
        style = "display:flex; flex-direction:column; gap:8px;"
        ),
        ui.row(
        ui.input_checkbox('hinter', 'Hinterachse', value = 'True'),
                            ui.row(
                            ui.tags.label('Übersetzungswert'),
                            ui.layout_columns(
                            (
                            ui.input_checkbox('eats2_x1Gang', 'eATS2.x1 Gang : 11,123'),
                            ui.input_checkbox('eats2_x2Gang', 'eATS2.x2 Gang : 5,03'),
                            ui.input_checkbox('eats2_xInPhase1Gang', 'eATS2.x InPhase 1 Gang : 	10,81445'),
                            ui.input_checkbox('eats2_xInPhase2Gang', 'eATS2.x InPhase 2 Gang  : 4,90918'),
                            ),
                            (
                            ui.input_checkbox('ChEMake', 'ChEMake : 10,955'),
                            ui.input_checkbox('ChEBuy', 'ChEBuy : 	11,67'),
                            ui.input_checkbox('eats1_8', 'eATS1.8 : 12,0'),
                            ui.input_checkbox('eats1_8_2', 'eATS1.8.2 : 9,8'),
                            ),
                            col_widths= [6,6]
                            )
        ),
        style = "display:flex; flex-direction:column; gap:8px;"
        ),
    style = "display:flex; gap:20px; align-items:flex-start;"
    ),
    ui.input_action_button('Aenderung', 'Ändern'),
    col_widths=[10, 2]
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

def Server(input, output, session):


    @render.text
    def Hinweis():
        hinweis1 = ['Überschreitung == PT4_INV_X_Ctrl_GbOutRPM_ST3 >> EDIN_n_WhlSpdLimMax_X_Ie',
                    'Unterschreitung == PT4_INV_X_Ctrl_GbOutRPM_ST3 << EDIN_n_WhlSpdLimMax_X_Ie']

        return '\n'.join(hinweis1)

    @reactive.effect
    def ToggleVisibilityvorder():
        if input['vorder']() == True:
            ui.update_checkbox('hinter', value = False)

    @reactive.effect
    def ToggleVisibilityhinter():
        if input['hinter']() == True:
            ui.update_checkbox('vorder', value = False)


    def AnZuEntscheider(Datei: pd.DataFrame, colname: str) -> pd.DataFrame: 
        anzuarray = np.insert(np.diff(Datei[colname]), 0, 0)
        anindex = np.where(anzuarray == 1)[0]
        zuindex = np.where(anzuarray == -1)[0]

        zeittuple = list(zip(anindex, zuindex))

        return zeittuple

    def PlotDateiSammler(leererdf: pd.DataFrame, gesamtdf: pd.DataFrame, Zeittuple: tuple, art: str):
        if art == 'max':
            for _, (an,zu) in enumerate(Zeittuple):
                maxindex = gesamtdf['MotorRPM'][an:zu].idxmax()
                leererdf = pd.concat([leererdf, gesamtdf.loc[[maxindex]]], ignore_index= True)

        if art == 'min':
            for _, (an,zu) in enumerate(Zeittuple):
                minindex = gesamtdf['MotorRPM'][an:zu].idxmin()
                leererdf = pd.concat([leererdf, gesamtdf.loc[[minindex]]], ignore_index= True)

        return leererdf
            
    def EDSLPlotten(mdfObj):
        global Übersetzungswert
        MaxWertASR = []
        MinWertASR = []
        MaxWertBSR = []
        MinWertASR = []
        #PlotDateiÜberASR = pd.DataFrame(columns= ['Time', 'ASRCAN', 'BSRCAN', 'MomentCAN', 'GetriebeDrehzahl' ])
        PlotDateiÜberASR = pd.DataFrame()
        PlotDateiUnterASR = pd.DataFrame()
        PlotDateiÜberBSR = pd.DataFrame()
        PlotDateiUnterBSR = pd.DataFrame()

        mdfObjDatei = mdfObj.MDFDatei
        filename = mdfObj.Pfad.split('/')[-1]
        sh.QuelleAnsetzen(Inverter)
        channels = mdfObj.ChannelList

        if input['hinter']():
            whlspd = 'EDIN_n_WhlSpdLimMaxRear_Ie'
            Übersetzungswert = Übersetzungswerthinter

        if input['vorder']():
            whlspd = 'EDIN_n_WhlSpdLimMaxFrnt_Ie'
            Übersetzungswert = Übersetzungswertvorder

        
        if Inverter == 'INV1':
            Signale = ['PT4_INV1Ctrl_SpdLimitBCS_Max_Actv_ST3', 'PT4_INV1Ctrl_SpdLimitBCS_Min_Actv_ST3',
                        'PT4_INV1Ctrl_RPM_ST3', 'PT4_INV1Ctrl_GbOutRPM_ST3', 'EDIN_n_WhlSpdLimMaxRear_Ie', 'EDIN_n_WhlSpdLimMaxFrnt_Ie',
                        'EDSL_b_MonActv_VeB', 'EDSL_b_BsrMonActv_VeB']

        if Inverter == 'INV2':
            Signale = ['PT4_INV2Ctrl_SpdLimitBCS_Max_Actv_ST3', 'PT4_INV2Ctrl_SpdLimitBCS_Min_Actv_ST3',
                        'PT4_INV2Ctrl_RPM_ST3', 'PT4_INV2Ctrl_GbOutRPM_ST3', 'EDIN_n_WhlSpdLimMaxRear_Ie', 'EDIN_n_WhlSpdLimMaxFrnt_Ie',
                        'EDSL_b_MonActv_VeB', 'EDSL_b_BsrMonActv_VeB']
            
        [ASRCAN, BSRCAN, MotorRPM, GetriebeDrehzahl, 
        RadDrehzahlhinter, RadDrehzahlvorder, ASRIntern, BSRIntern]          = map(partial(sh.SignalPrüfen, channels), Signale)

        signalname = [ASRCAN, BSRCAN, MotorRPM, GetriebeDrehzahl,RadDrehzahlhinter, RadDrehzahlvorder, ASRIntern, BSRIntern] 
        colname = ['ASRCAN', 'BSRCAN', 'MotorRPM', 'GetriebeDrehzahl','RadDrehzahlhinter', 'RadDrehzahlvorder', 'ASRIntern', 'BSRIntern']

        try:
            with ThreadPoolExecutor(max_workers = len(Signale)) as pool:
                Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalname[i], colname[i]) for i in range(len(signalname))]
                SignalData = [res.result() for res in Signalresults]


            [ASRCANDatei, BSRCANDatei, MomentCANDatei, GetriebeDrehzahlDatei, 
            RadDrehzahlhinterDatei, RadDrehzahlvorderDatei, ASRInternDatei, BSRInternDatei]  = [sigdatei for sigdatei in SignalData]

        except Exception as e:
            FehlerTyp[0] = f'Ein oder mehrere Signale fehlen. Bitte Prüfen Sie, ob das File {mdfObj.Pfad} richtige Signale haben '
            return FehlerTyp[0]

        ASRCANDatei['ASRCAN'] = ASRCANDatei['ASRCAN'].replace({b'FALSE': 0, b'TRUE': 1})
        BSRCANDatei['BSRCAN'] = BSRCANDatei['BSRCAN'].replace({b'FALSE': 0, b'TRUE': 1})
        # Berechnung von ASR und BSR
        
        ASRZeitTuple = AnZuEntscheider(ASRCANDatei, 'ASRCAN')
        BSRZeitTuple = AnZuEntscheider(BSRCANDatei, 'BSRCAN')

        for _, (an,zu) in enumerate(ASRZeitTuple):
            ASRZeit.append(round(ASRCANDatei['Time'][zu] - ASRCANDatei['Time'][an],3))

        for _, (an,zu) in enumerate(BSRZeitTuple):
            BSRZeit.append(round(BSRCANDatei['Time'][zu] - BSRCANDatei['Time'][an],3))

        # Berechnung von Über- und Unterschwingungen
        MomentCANDatei = MomentCANDatei.groupby(by = MomentCANDatei.index // 2).mean()
        GetriebeDrehzahlDatei = GetriebeDrehzahlDatei.groupby(by = GetriebeDrehzahlDatei.index // 2).mean()
        RadDrehzahlhinterDatei = RadDrehzahlhinterDatei.groupby(by = RadDrehzahlhinterDatei.index // (len(RadDrehzahlhinterDatei) / len(ASRCANDatei))).mean()
        RadDrehzahlvorderDatei = RadDrehzahlvorderDatei.groupby(by = RadDrehzahlvorderDatei.index // (len(RadDrehzahlvorderDatei) / len(ASRCANDatei))).mean()

        GesamteDatei = Merger(ASRCANDatei, BSRCANDatei)
        GesamteDatei = Merger(GesamteDatei, MomentCANDatei)
        GesamteDatei = Merger(GesamteDatei, GetriebeDrehzahlDatei)
        GesamteDatei = Merger(GesamteDatei, RadDrehzahlhinterDatei)
        GesamteDatei = Merger(GesamteDatei, RadDrehzahlvorderDatei)

        GesamteDatei['MinASRhinter'] = np.minimum(GesamteDatei['MotorRPM'] * Übersetzungswert, GesamteDatei['GetriebeDrehzahl'] - GesamteDatei['RadDrehzahlhinter'])
        GesamteDatei['MaxASRhinter'] = np.maximum(GesamteDatei['MotorRPM'] / Übersetzungswert, GesamteDatei['GetriebeDrehzahl'] - GesamteDatei['RadDrehzahlhinter'])
        GesamteDatei['MinASRvorder'] = np.minimum(GesamteDatei['MotorRPM'] * Übersetzungswert, GesamteDatei['GetriebeDrehzahl'] - GesamteDatei['RadDrehzahlvorder'])
        GesamteDatei['MaxASRvorder'] = np.maximum(GesamteDatei['MotorRPM'] / Übersetzungswert, GesamteDatei['GetriebeDrehzahl'] - GesamteDatei['RadDrehzahlvorder'])
                
        GesamteDatei['MinBSRhinter'] = np.maximum(GesamteDatei['RadDrehzahlhinter'] - GesamteDatei['MotorRPM'] * Übersetzungswert, GesamteDatei['GetriebeDrehzahl'])
        GesamteDatei['MaxBSRhinter'] = np.minimum(GesamteDatei['RadDrehzahlhinter'] - GesamteDatei['MotorRPM'] / Übersetzungswert, GesamteDatei['GetriebeDrehzahl'])
        GesamteDatei['MinBSRvorder'] = np.maximum(GesamteDatei['RadDrehzahlvorder'] - GesamteDatei['MotorRPM'] * Übersetzungswert, GesamteDatei['GetriebeDrehzahl'])
        GesamteDatei['MaxBSRvorder'] = np.minimum(GesamteDatei['RadDrehzahlvorder'] - GesamteDatei['MotorRPM'] * Übersetzungswert, GesamteDatei['GetriebeDrehzahl'])

        ZeitDauer(GesamteDatei)
        ÜberschwingungindicesASR = AnZuEntscheider(GesamteDatei, 'ASRCAN')
        UnterschwingungindicesASR = AnZuEntscheider(GesamteDatei, 'ASRCAN')
        ÜberschwingungindicesBSR = AnZuEntscheider(GesamteDatei, 'BSRCAN')
        UnterschwingungindicesBSR = AnZuEntscheider(GesamteDatei, 'BSRCAN')

        PlotDateiÜberASR = PlotDateiSammler(PlotDateiÜberASR, GesamteDatei, ÜberschwingungindicesASR, 'max')
        PlotDateiUnterASR = PlotDateiSammler(PlotDateiUnterASR, GesamteDatei, ÜberschwingungindicesASR, 'min')
        PlotDateiÜberBSR = PlotDateiSammler(PlotDateiÜberBSR, GesamteDatei, ÜberschwingungindicesBSR, 'max')
        PlotDateiUnterBSR = PlotDateiSammler(PlotDateiUnterBSR, GesamteDatei, UnterschwingungindicesBSR, 'min')

        # print(PlotDateiÜberASR)
        # print(PlotDateiUnterASR)
        # print(PlotDateiÜberBSR)
        # print(PlotDateiUnterBSR)
        return sa.EDSLPlot(PlotDateiÜberASR, PlotDateiUnterASR, PlotDateiÜberBSR, PlotDateiUnterBSR, filename)


    def ZeitDauer(GesamteDatei: pd.DataFrame):
        ZeitÜber = GesamteDatei[['Time', 'ASRCAN', 'MaxASRhinter', 'MaxASRvorder']]


    @render.ui
    def DiagrammKarte():
        global EDSLPlots, mdfObjekte, ErsterLauf
        cards = []
        if ErsterLauf:
            for mdfObj in mdfObjekte:
                    EDSLPlots.append(EDSLPlotten(mdfObj))

        EDSLPlotsfig = sa.EDSLPlotsAdd(EDSLPlots)
        if input['vorder']():
            EDSLPlotsfig[0].data[0].visible = False
            EDSLPlotsfig[0].data[1].visible = True

            EDSLPlotsfig[1].data[0].visible = False
            EDSLPlotsfig[1].data[1].visible = True

            EDSLPlotsfig[2].data[0].visible = False
            EDSLPlotsfig[2].data[1].visible = True

            EDSLPlotsfig[3].data[0].visible = False
            EDSLPlotsfig[3].data[1].visible = True

        if input['hinter']():
            EDSLPlotsfig[0].data[0].visible = True
            EDSLPlotsfig[0].data[1].visible = False

            EDSLPlotsfig[1].data[0].visible = True
            EDSLPlotsfig[1].data[1].visible = False

            EDSLPlotsfig[2].data[0].visible = True
            EDSLPlotsfig[2].data[1].visible = False

            EDSLPlotsfig[3].data[0].visible = True
            EDSLPlotsfig[3].data[1].visible = False


        überasrhtml = EDSLPlotsfig[0].to_html(full_html=True, include_plotlyjs='cdn')
        unterasrhtml = EDSLPlotsfig[1].to_html(full_html=True, include_plotlyjs='cdn')
        überbsrhtml = EDSLPlotsfig[2].to_html(full_html=True, include_plotlyjs='cdn')
        unterbsrhtml = EDSLPlotsfig[3].to_html(full_html=True, include_plotlyjs='cdn')


        cards.append(
            ui.row(
                ui.layout_columns(
                        ui.card(    
                                    ui.h6('Überschwingung wegen ASR'),
                                    ui.tags.iframe(srcdoc=überasrhtml, style="width:100%; height:500px; border:none;"),
                                    style = 
                                    '''
                                    --bs-card-border-width: 2px;
                                    --bs-card-border-color: #b8cbe3;
                                    box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                                    '''
                            ),
                            ui.card(     
                                    ui.h6('Unterschwingung wegen ASR'),
                                    ui.tags.iframe(srcdoc=unterasrhtml, style="width:100%; height:500px; border:none;"),
                                    style = 
                                    '''
                                    --bs-card-border-width: 2px;
                                    --bs-card-border-color: #b8cbe3;
                                    box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                                    '''
                                    ),
                                    col_widths= [6,6]
                ),
                ui.layout_columns(
                            ui.card(
                                    ui.h6('Überschwingung wegen BSR'),
                                    ui.tags.iframe(srcdoc=überbsrhtml, style="width:100%; height:500px; border:none;"),
                                    style = 
                                    '''
                                    --bs-card-border-width: 2px;
                                    --bs-card-border-color: #b8cbe3;
                                    box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                                    '''
                                    ),
                            ui.card(
                                    ui.h6('Unterschwingung wegen BSR'),
                                    ui.tags.iframe(srcdoc=unterbsrhtml, style="width:100%; height:500px; border:none;"),
                                    style = 
                                    '''
                                    --bs-card-border-width: 2px;
                                    --bs-card-border-color: #b8cbe3;
                                    box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
                                    '''
                                    ),
                                    col_widths= [6,6]
                )
            )

        )

        ErsterLauf = False
        return ui.TagList(*cards)


app = App(app_ui, Server)

if __name__ == '__main__':
    app.run(launch_browser=True, port = 8034)
