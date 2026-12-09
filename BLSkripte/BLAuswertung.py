from shiny import App, reactive, render, ui
from asammdf import MDF
from shinyswatch import theme
import SignalVerarbeitung.SignalHerbeischaffen as sh
import SignalVerarbeitung.SignalAufzeichnen as sa
from functools import partial
import json
import pandas as pd
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A2, landscape
from Image2Pdf import Imagedraw
import plotly.graph_objs as go
import Filebutchering as fb
import time
import numpy as np

'''
Lauf des Skrtipts:

Variablen erstellen
Eingabe lesen
Funktionen erstellen -> Hauptfunktion - StromDiagramm und Spannung Diagramm
App UI definieren  ---> Aussehen von Skript in Localhost
Server definieren  ---> Funktionen von Skript und die Objekte wie Checkbox und Tasten in App UI
Applikation Erstellen --> Zusammenbindung von App UI und den Server

Localhost port number can be changed anytime. Just be sure of making the corresponding changes in the Initial page as well,
just so that the Initial page calls for the connection to the specific port where this script is supposed to run

In Hauptfunktion:
Signale richtig lesen und verschiedenen Pandas Dataframe speichern. Danach sind diese Datenframe zusammengebindet
Die benötigte Punkte sind dann davon ausgewählt und sind zu SignalAufzeichnen.py übertragen


render.ui decorator ist genutzt, um die Karte zu gestalten. In diesem decorator sind die Hauptfunktionen und viele andere funktionen gerufen

'''

start_time = time.perf_counter()

StromFig = []
SpannungsFig= []
StromErrors = []
SpannungsErrors = []
FehlerTyp = ['Keine Fehler gefunden']

# Ladung der Eingabe, die im Initial Page ausgewählt waren
with open('Eingabe.json') as f:
    Datei = json.load(f)

    FilePfad = Datei['CheckedFiles']
    Inverter = Datei['Inverter']
    CAN = Datei['CAN']
    Intern = Datei['Intern']
    Namengebung = Datei['Namengebung']


# Zusammenbindung der Dateien verschiedenen Signale in einem Dataframe
def Merger(Base : pd.DataFrame, ToMerge : pd.DataFrame) -> pd.DataFrame:
    return pd.merge_asof(Base.sort_values('Time'),
            ToMerge.sort_values('Time'),
            on = 'Time',
            direction = 'nearest'
        )

# Stromhauptfunktion, um die Auswertung von BL wegen Stroms

def StromDiagramm(pfad):
    global FehlerTyp
    print(f"direkt am Anfang des Strom Hauptfunktion: {time.perf_counter() - start_time:.3f} seconds")
    PlotDateiDictStrom = {}
    mdfObj = MDFDatei(pfad)
    mdfObjDatei = mdfObj.MDFDatei

    # Inverter Auswählen
    sh.QuelleAnsetzen(Inverter)
    channels = mdfObj.ChannelList

    # Signale lesen und die Dateien in Datenframe speichern
    # Die Signale für INV1 hat 2 verschiedene Namengebung, abhängig von benutzten Messdateien

    print(f"direkt vor Signallese: {time.perf_counter() - start_time:.3f} seconds")
    if Inverter == 'INV1':

        if Namengebung:
            Signale = ['PT4_VEPM_INV1_Curr_Max_ST3', 'PT4_VEPM_INV1_Curr_Min_ST3', 'PT4_INV1Ctrl_DC_Curr_ST3', 'EDS_In_I_CuMax', 
                       'EDS_In_I_CuMin', 'EDS_I_DCCurEstFilt', 'PT4_INV1Ctrl_RPM_ST3' ,'EDS_n_SpdMech', 'PT4_INV1Ctrl_TrqRdc_Stat_ST3', 'EDS_BL_bf_BattLimActvIntrn']

        else:
            Signale = ['PT4_VEPM_INV1_Curr_Max_ST3', 'PT4_VEPM_INV1_Curr_Min_ST3', 'PT4_INV1Ctrl_DC_Curr_ST3', 'EDIN_I_CurMax_Ie', 
                       'EDIN_I_CurMin_Ie', 'EDBL_I_DcCurPrcssd_Ve', 'PT4_INV1Ctrl_RPM_ST3','EDIN_n_SpdMech_Ie', 'PT4_INV1Ctrl_TrqRdc_Stat_ST3', 'EDBL_bf_BattLimActvInt_VeUC']
        [MaxStromCAN, MinStromCAN, DCStromCAN, MaxStromIntern, 
         MinStromIntern, DCStromIntern, MotorDrehzahlCAN, MotorDrehzahlIntern, MotorZustand,EdblBatLim] = map(partial(sh.SignalPrüfen, channels), Signale)

    if Inverter == 'INV2':

        Signale = ['PT4_VEPM_INV2_Curr_Max_ST3', 'PT4_VEPM_INV2_Curr_Min_ST3', 'PT4_INV2Ctrl_DC_Curr_ST3', 'EDIN_I_CurMax_Ie', 
                   'EDIN_I_CurMin_Ie', 'EDBL_I_DcCurPrcssd_Ve', 'PT4_INV2Ctrl_RPM_ST3', 'EDIN_n_SpdMech_Ie', 'PT4_INV2Ctrl_TrqRdc_Stat_ST3', 'EDBL_bf_BattLimActvInt_VeUC']
        [MaxStromCAN, MinStromCAN, DCStromCAN, MaxStromIntern, MinStromIntern, DCStromIntern, MotorDrehzahlCAN, MotorDrehzahlIntern, MotorZustand ,EdblBatLim] = map(partial(sh.SignalPrüfen, channels), Signale)

    signalename = [MaxStromCAN, MinStromCAN, DCStromCAN,  MotorDrehzahlCAN,  MotorZustand, MaxStromIntern, MinStromIntern, DCStromIntern, MotorDrehzahlIntern, EdblBatLim]
    colname = ['MaxStromCAN', 'MinStromCAN', 'DCStromCAN',  'MotorDrehzahlCAN', 'MotorZustandCAN', 'MaxStromIntern', 'MinStromIntern', 'DCStromIntern', 'MotorDrehzahlIntern','MotorZustandIntern']

    # Multiprocessing Schritt. Mehrere Threads sind hier erstellt, um die Signale parallel zu lesen
    try:

        with ThreadPoolExecutor(max_workers=len(Signale)) as pool:
            Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalename[i], colname[i]) for i in range(len(signalename))]

            SignaleDateien = [res.result() for res in Signalresults]

        [MaxStromCANDatei, MinStromCANDatei, DCStromCANDatei, MotorDrehzahlCANDatei, MotorZustandDatei] = [SignaleDateien[i] for i in range(0,5)]
        CANSignaleListe = [MaxStromCANDatei, MinStromCANDatei, DCStromCANDatei, MotorDrehzahlCANDatei, MotorZustandDatei]

        [MaxStromInternDatei, MinStromInternDatei, DCStromInternDatei, MotorDrehzahlInternDatei, EdblBatLimDatei] = [SignaleDateien[i] for i in range(5,10)]
        InternSignaleListe = [MaxStromInternDatei, MinStromInternDatei, DCStromInternDatei, MotorDrehzahlInternDatei, EdblBatLimDatei]

    except Exception as e:
        FehlerTyp[0] = f'Ein oder mehrere Strom Signale für {mdfObj.Pfad.split('/')[-1]} nicht verfügbar. Bitte prüfen Sie, ob das File die benötigte Signale haben'
        return None, None, {}, FehlerTyp

    print(f"direkt nach Signallese: {time.perf_counter() - start_time:.3f} seconds")
    for i, (cansig,intsig) in enumerate(zip(CANSignaleListe, InternSignaleListe)):
        if cansig.empty:
            CANVorhanden[0] = False

            if FehlerTyp[0] != 'Keine Fehler gefunden':
                FehlerTyp.append(f'CAN Signal {cansig.columns[1]} (im Bezug auf Strom) nicht Verfügbar')

            else: 
                FehlerTyp[0] = f'CAN Signal {cansig.columns[1]} (im Bezug auf Strom) nicht Verfügbar'

        if intsig.empty:
            InternVorhanden[0] = False
            
            if FehlerTyp[0] != 'Keine Fehler gefunden':
                FehlerTyp.append(f'Interne Signal {intsig.columns[1]} (im Bezug auf Strom) nicht Verfügbar')
            else: 
                FehlerTyp[0] = f'Interne Signal {intsig.columns[1]} (im Bezug auf Strom) nicht Verfügbar'

        
    # Bearbeitung des Signales, um mit einander einzupassen
    ZustandBL = MotorZustandDatei.groupby(by = MotorZustandDatei.index // 2).max()
    MotorDrehzahlCANDatei = MotorDrehzahlCANDatei.groupby(by = MotorDrehzahlCANDatei.index // 2).max()

    DCStromCANDatei = Merger(DCStromCANDatei, MinStromCANDatei)
    DCStromCANDatei = Merger(DCStromCANDatei, MaxStromCANDatei)

    deltaCurrMotCAN = pd.DataFrame({
        'Time': DCStromCANDatei['Time'],
        'AbweichungMot':  DCStromCANDatei['MaxStromCAN'].to_numpy() - DCStromCANDatei['DCStromCAN'].to_numpy()
    })

    deltaCurrGenCAN = pd.DataFrame({
        'Time': DCStromCANDatei['Time'],
        'AbweichungGen': DCStromCANDatei['DCStromCAN'].to_numpy() - DCStromCANDatei['MinStromCAN'].to_numpy()
    })

    for i in [deltaCurrMotCAN, deltaCurrGenCAN, ZustandBL]:
        DCStromCANDatei = Merger(DCStromCANDatei, i)
            
    DCStromInternDatei = Merger(DCStromInternDatei, MinStromInternDatei)
    DCStromInternDatei = Merger(DCStromInternDatei, MaxStromInternDatei)

    deltaCurrMotEdbl = pd.DataFrame({
        'Time': DCStromInternDatei['Time'],
        'AbweichungMot': np.nan_to_num((DCStromInternDatei['MaxStromIntern'].to_numpy() - DCStromInternDatei['DCStromIntern'].to_numpy()),np.nan)
    })

    deltaCurrGenEdbl = pd.DataFrame({
        'Time': DCStromInternDatei['Time'],
        'AbweichungGen': np.nan_to_num((DCStromInternDatei['DCStromIntern'].to_numpy() - DCStromInternDatei['MinStromIntern'].to_numpy()), np.nan)
    })

    for i in [deltaCurrMotEdbl, deltaCurrGenEdbl, EdblBatLimDatei]:
        DCStromInternDatei = Merger(DCStromInternDatei, i)

    BLWerten = DCStromCANDatei['MotorZustandCAN'].unique()

    emptydf = pd.DataFrame(columns=['Time', 'Abweichung', 'MotorDrehzahlCAN', 'MotorDrehzahlIntern'])
    PlotDateiCANGen = PlotDateiEDBLGen = PlotDateiCANMot = PlotDateiEDBLMot = emptydf

    if b'DERA_ACTV_BATT_DCCUR_LIMIT_GEN' in BLWerten:
        DCStromCANGen = DCStromCANDatei[DCStromCANDatei['MotorZustandCAN'].eq(b'DERA_ACTV_BATT_DCCUR_LIMIT_GEN')]

        DCStromCANGen = DCStromCANGen.rename(columns = {'AbweichungGen' : 'Abweichung'})

        DCStromInternGen = DCStromInternDatei[DCStromInternDatei['MotorZustandIntern'].eq(2)]
        DCStromInternGen = DCStromInternGen.rename(columns = {'AbweichungGen' : 'Abweichung'})

        print(f"Vor Max Abweichungsammler: {time.perf_counter() - start_time:.3f} seconds")
        MaxWertenCANGen = sa.MaxAbweichungSammler(DCStromCANGen)
        MaxWertenEDBLGen = sa.MaxAbweichungSammler(DCStromInternGen)
        print(f"nach Max Abweichungsammler: {time.perf_counter() - start_time:.3f} seconds")

        # Plot Dateien die im SignalAufzeichnen.py übertragen werden
        PlotDateiCANGen = Merger(MaxWertenCANGen, MotorDrehzahlCANDatei)
        PlotDateiEDBLGen = Merger(MaxWertenEDBLGen, MotorDrehzahlInternDatei)

        PlotDateiDictStrom[mdfObj.Pfad + '_Strom' + '_Gen'] = PlotDateiEDBLGen

    if b'DERA_ACTV_BATT_DCCUR_LIMIT_MOT'in BLWerten:
        # Plot Dateien die im SignalAufzeichnen.py übertragen werden
        DCStromCANMot = DCStromCANDatei[DCStromCANDatei['MotorZustandCAN'].eq(b'DERA_ACTV_BATT_DCCUR_LIMIT_MOT')]
        DCStromCANMot = DCStromCANMot.rename(columns = {'AbweichungMot' : 'Abweichung'})

        DCStromInternMot = DCStromInternDatei[DCStromInternDatei['MotorZustandIntern'].eq(1)]
        DCStromInternMot = DCStromInternMot.rename(columns = {'AbweichungMot' : 'Abweichung'})


        MaxWertenCANMot =  sa.MaxAbweichungSammler(DCStromCANMot)
        MaxWertenEDBLMot = sa.MaxAbweichungSammler(DCStromInternMot)


        try:
            # Plot Dateien die im SignalAufzeichnen.py übertragen werden
            PlotDateiCANMot =  Merger(MaxWertenCANMot, MotorDrehzahlCANDatei)
            PlotDateiCANMot['Abweichung'] = PlotDateiCANMot['Abweichung'].mul(-1)

            PlotDateiEDBLMot = Merger(MaxWertenEDBLMot, MotorDrehzahlInternDatei)
            PlotDateiEDBLMot['Abweichung'] = PlotDateiEDBLMot['Abweichung'].mul(-1)

            PlotDateiDictStrom[mdfObj.Pfad + '_Strom' + '_Mot'] = PlotDateiEDBLMot

        except Exception as e:
            FehlerTyp = [f'Ist-Strom überall unter Max-Strom für {mdfObj.Pfad.split('/')[-1]}']            
            return None, None, {}, FehlerTyp

        mdfObj.DateiSchließen()

    print(f"direkt am Ende des Strom Hauptfunktion: {time.perf_counter() - start_time:.3f} seconds")

    try:
        return sa.PlotDCStrom(PlotDateiCANGen, PlotDateiEDBLGen, PlotDateiCANMot, PlotDateiEDBLMot), sa.HistogramPlot(PlotDateiCANGen, PlotDateiEDBLGen, PlotDateiCANMot, PlotDateiEDBLMot), PlotDateiDictStrom, []

    except Exception as e:
        FehlerTyp = ['Fehler während Plotten']      
        return None, None, {}, FehlerTyp


# Spannunghauptfunktion, um die Auswertung von BL wegen Spannungs

def SpannungDiagramm(pfad):
    global FehlerTyp
    print(f"direkt am Anfang des Spannung Hauptfunktion: {time.perf_counter() - start_time:.3f} seconds")
    PlotDateiDictSpannung = {}
    mdfObj = MDFDatei(pfad)
    mdfObjDatei = mdfObj.MDFDatei
    sh.QuelleAnsetzen(Inverter)
    channels = mdfObj.ChannelList

    print(f"direkt vor Signallesespannung: {time.perf_counter() - start_time:.3f} seconds")
    if Inverter == 'INV1':
        if Namengebung:
            Signale = ['PT4_VEPM_INV1_ChrgVolt_Max_ST3', 'PT4_VEPM_INV1_DschrgVolt_Min_ST3', 'PT4_INV1Ctrl_DC_Volt_ST3', 'EDS_In_V_ChrgVoltMax', 'EDS_In_V_DchrgVoltMin', 'EDS_In_V_VoltWithOffsFilt', 'PT4_INV1Ctrl_TrqRdc_Stat_ST3', 'EDS_BL_bf_BattLimActv', 'PT4_INV1Ctrl_RPM_ST3', 'EDS_n_SpdMech']
        else:
            Signale = ['PT4_VEPM_INV1_ChrgVolt_Max_ST3', 'PT4_VEPM_INV1_DschrgVolt_Min_ST3', 'PT4_INV1Ctrl_DC_Volt_ST3', 'EDIN_V_ChrgVoltMax_Ie', 'EDIN_V_DchrgVoltMin_Ie', 'EDBL_V_DcVoltPrcssd_Ve','PT4_INV1Ctrl_TrqRdc_Stat_ST3', 'EDBL_bf_BattLimActvInt_VeUC', 'PT4_INV1Ctrl_RPM_ST3', 'EDIN_n_SpdMech_Ie']   
        
        [MaxSpannungCAN, MinSpannungCAN, IstSpannungCAN, MaxSpannungIntern, MinSpannungIntern, IstSpannungIntern, MotorZustand, EdblBatLim ,MotorDrehzahlCAN, MotorDrehzahlIntern] = map(partial(sh.SignalPrüfen, channels), Signale) 

    if Inverter == 'INV2':
        Signale = ['PT4_VEPM_INV2_ChrgVolt_Max_ST3', 'PT4_VEPM_INV2_DschrgVolt_Min_ST3', 'PT4_INV2Ctrl_DC_Volt_ST3', 'EDIN_V_ChrgVoltMax_Ie', 'EDIN_V_DchrgVoltMin_Ie', 'EDBL_V_DcVoltPrcssd_Ve', 'PT4_INV2Ctrl_TrqRdc_Stat_ST3', 'EDBL_bf_BattLimActvInt_VeUC', 'PT4_INV2Ctrl_RPM_ST3', 'EDIN_n_SpdMech_Ie']      
        
        [MaxSpannungCAN, MinSpannungCAN, IstSpannungCAN, MaxSpannungIntern, MinSpannungIntern, IstSpannungIntern, MotorZustand, EdblBatLim , MotorDrehzahlCAN, MotorDrehzahlIntern] = map(partial(sh.SignalPrüfen, channels), Signale) 



    signalename = [MaxSpannungCAN, MinSpannungCAN, IstSpannungCAN,  MotorZustand, MotorDrehzahlCAN, MaxSpannungIntern, MinSpannungIntern, IstSpannungIntern, EdblBatLim , MotorDrehzahlIntern]
    colname = ['MaxSpannungCAN', 'MinSpannungCAN', 'IstSpannungCAN', 'MotorZustandCAN', 'MotorDrehzahlCAN', 'MaxSpannungIntern', 'MinSpannungIntern', 'IstSpannungIntern', 'MotorZustandIntern','MotorDrehzahlIntern']


    # Multiprocessing Schritt. Mehrere Threads sind hier erstellt, um die Signale parallel zu lesen
    try: 
        with ThreadPoolExecutor(max_workers=len(Signale)) as pool:
            Signalresults = [pool.submit(sh.getSignal, mdfObjDatei, signalename[i], colname[i]) for i in range(len(signalename))]

            SignaleDateien = [res.result() for res in Signalresults]

        [MaxSpannungCANDatei, MinSpannungCANDatei,IstSpannungCANDatei, MotorZustandDatei, MotorDrehzahlCANDatei] = [SignaleDateien[i] for i in range(0,5)]
        CANSignaleListe = [MaxSpannungCANDatei, MinSpannungCANDatei,IstSpannungCANDatei, MotorZustandDatei, MotorDrehzahlCANDatei]

        [MaxSpannungInternDatei, MinSpannungInternDatei, IstSpannungInternDatei, EdblBatLimDatei, MotorDrehzahlInternDatei] = [SignaleDateien[i] for i in range(5,10)]
        InternSignaleListe = [MaxSpannungInternDatei, MinSpannungInternDatei, IstSpannungInternDatei, EdblBatLimDatei, MotorDrehzahlInternDatei]


    except Exception as e:
        FehlerTyp[0] = f'Ein oder mehrere Spannung Signale für {mdfObj.Pfad.split('/')[-1]} nicht verfügbar. Bitte prüfen Sie, ob das File die benötigte Signale haben'
        return None, None, {}, FehlerTyp


    print(f"direkt nach Signallesespannung: {time.perf_counter() - start_time:.3f} seconds")
    for i, (cansig,intsig) in enumerate(zip(CANSignaleListe, InternSignaleListe)):
        if cansig.empty:
            CANVorhanden[0] = False
            print(f'CAN Signal {cansig} (im Bezug auf Spannung) nicht Verfügbar')

        if intsig.empty:
            InternVorhanden[0] = False
            print(f'Interne Signal {intsig} (im Bezug auf Spannung) nicht Verfügbar') 


    emptydf = pd.DataFrame(columns=['Time', 'Abweichung', 'MotorDrehzahlCAN', 'MotorDrehzahlIntern'])
    PlotDateiCANGen = PlotDateiEDBLGen = PlotDateiCANMot = PlotDateiEDBLMot = emptydf

    if CANVorhanden:

        # Bearbeitung des Signales, um mit einander einzupassen
        MotorZustandDatei = MotorZustandDatei.groupby(by = MotorZustandDatei.index // 2).max()
        MotorDrehzahlCANDatei = MotorDrehzahlCANDatei.groupby(by = MotorDrehzahlCANDatei.index // 2).mean()

        DCSpannungCANDatei = Merger(IstSpannungCANDatei, MinSpannungCANDatei)
        DCSpannungCANDatei = Merger(DCSpannungCANDatei, MaxSpannungCANDatei)
        DCSpannungCANDatei = Merger(DCSpannungCANDatei, MotorDrehzahlCANDatei).fillna(0)

        SpannungsDifferenzCANGen = pd.DataFrame({'Time': DCSpannungCANDatei['Time'],'AbweichungGen': DCSpannungCANDatei['IstSpannungCAN'].to_numpy() - DCSpannungCANDatei['MaxSpannungCAN'].to_numpy()}).fillna(0)
        SpannungsDifferenzCANMot = pd.DataFrame({'Time': DCSpannungCANDatei['Time'],'AbweichungMot': DCSpannungCANDatei['IstSpannungCAN'].to_numpy() - DCSpannungCANDatei['MinSpannungCAN'].to_numpy()}).fillna(0)

        for i in [SpannungsDifferenzCANGen, SpannungsDifferenzCANMot, MotorZustandDatei]:
            DCSpannungCANDatei = Merger(DCSpannungCANDatei, i)

        BLWerten = DCSpannungCANDatei['MotorZustandCAN'].unique()

        if b'DERA_ACTV_BATT_DCVOLT_LIMIT_GEN' in BLWerten:

            # Plot Dateien die im SignalAufzeichnen.py übertragen werden
            PlotDateiCANGen = DCSpannungCANDatei[DCSpannungCANDatei['MotorZustandCAN'].eq(b'DERA_ACTV_BATT_DCVOLT_LIMIT_GEN')]
            PlotDateiCANGen = PlotDateiCANGen.groupby(by = PlotDateiCANGen.index//2).max()
            PlotDateiCANGen = PlotDateiCANGen.rename(columns = {'AbweichungGen' : 'Abweichung'})


        if b'DERA_ACTV_BATT_DCVOLT_LIMIT_MOT' in BLWerten:

            # Plot Dateien die im SignalAufzeichnen.py übertragen werden
            PlotDateiCANMot = DCSpannungCANDatei[DCSpannungCANDatei['MotorZustandCAN'].eq(b'DERA_ACTV_BATT_DCVOLT_LIMIT_MOT')]
            PlotDateiCANMot = PlotDateiCANMot.groupby(by = PlotDateiCANMot.index//2).max()
            PlotDateiCANMot = PlotDateiCANMot.rename(columns = {'AbweichungMot' : 'Abweichung'})



    if InternVorhanden:

        # Plot Dateien die im SignalAufzeichnen.py übertragen werden
        DCSpannungInternDatei = Merger(IstSpannungInternDatei, MinSpannungInternDatei)
        DCSpannungInternDatei = Merger(DCSpannungInternDatei, MaxSpannungInternDatei) 
        DCSpannungInternDatei = Merger(DCSpannungInternDatei, MotorDrehzahlInternDatei).fillna(0)

        SpannungsDifferenzEDBLGen = pd.DataFrame({'Time': DCSpannungInternDatei['Time'], 'AbweichungGen': DCSpannungInternDatei['IstSpannungIntern'].to_numpy() - DCSpannungInternDatei['MaxSpannungIntern'].to_numpy()}).fillna(0)
        SpannungsDifferenzEDBLMot = pd.DataFrame({'Time': DCSpannungInternDatei['Time'], 'AbweichungMot': DCSpannungInternDatei['IstSpannungIntern'].to_numpy() - DCSpannungInternDatei['MinSpannungIntern'].to_numpy()}).fillna(0)

        for i in [SpannungsDifferenzEDBLMot, SpannungsDifferenzEDBLGen, EdblBatLimDatei]:
            DCSpannungInternDatei = Merger(DCSpannungInternDatei, i)

        InternWerten = EdblBatLimDatei['MotorZustandIntern'].unique()

        if 4 in InternWerten:
            # Plot Dateien die im SignalAufzeichnen.py übertragen werden
            PlotDateiEDBLGen = DCSpannungInternDatei[DCSpannungInternDatei['MotorZustandIntern'].eq(4)]
            PlotDateiEDBLGen = PlotDateiEDBLGen.groupby(by = PlotDateiEDBLGen.index//4).max()
            PlotDateiEDBLGen = PlotDateiEDBLGen.rename(columns = {'AbweichungGen' : 'Abweichung'})
            PlotDateiDictSpannung[mdfObj.Pfad + '_Spann' + '_Gen'] = PlotDateiEDBLGen


        if 8 in InternWerten:
            # Plot Dateien die im SignalAufzeichnen.py übertragen werden
            PlotDateiEDBLMot = DCSpannungInternDatei[DCSpannungInternDatei['MotorZustandIntern'].eq(8)]
            PlotDateiEDBLMot = PlotDateiEDBLMot.groupby(by = PlotDateiEDBLMot.index//10).max()
            PlotDateiEDBLMot = PlotDateiEDBLMot.rename(columns = {'AbweichungMot' : 'Abweichung'})
            PlotDateiDictSpannung[mdfObj.Pfad + '_Spann' + '_Mot'] = PlotDateiEDBLMot

    

    print(f"direkt am Ende des Spannung Hauptfunktion: {time.perf_counter() - start_time:.3f} seconds")
    try:
        return sa.PlotDCSpannung(PlotDateiCANGen, PlotDateiEDBLGen, PlotDateiCANMot, PlotDateiEDBLMot), sa.HistogramPlot(PlotDateiCANGen, PlotDateiEDBLGen, PlotDateiCANMot, PlotDateiEDBLMot), PlotDateiDictSpannung, []

    except Exception as e:
        FehlerTyp = ['Fehler während Plotten']

        return None, None, {}, FehlerTyp


# Class für besseren Behandlung von MDFDateien und die zugehörigenen Eigenschaften
class MDFDatei:
    def __init__(self, pfad: str):
        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad, process_bus_logging=False)
        self.ChannelList = [*self.MDFDatei.channels_db.keys()]

    def DateiSchließen(self):
        self.MDFDatei.close()


# Variablen
mdfObjekte = []
PlotDateiDict = {}


uplim = reactive.value(5)
lowlim = reactive.value(-5)
ErsterLauf = [True]
CANVorhanden = [True]
InternVorhanden = [True]

[mdfObjekte.append(MDFDatei(pfad)) for pfad in FilePfad]


# App Anteil des Tools. Aussehen von der Webpage kann von hier kontrollieren
app_ui = ui.page_fluid(
    ui.panel_title(title = '', window_title= 'Batterie Limitierung'),
    #ui.output_text_verbatim('VariablenZeigen'),
    ui.layout_columns(
    ui.tags.label('Fehler Meldung',style = 'font-size:20px; position: relative; top:10px;'),
    ui.layout_columns(
    ui.input_action_button('save', 'Save as Pdf', style = 'justify-content:right; position: relative; margin-top: 5px; margin-right: 10px; width:200px'),
    ui.input_action_button('FileSchneiden', 'File Schneiden', style = 'justify-content:right; position: relative; margin-top: 5px; margin-right: 10px; width:200px'),
    col_widths = [6,6]
    ),
    col_widths= [8,4]
    ),
    ui.output_text_verbatim('FehlerMeldung'),
    ui.tags.style("""
    #UpperLimit {
        background-color: #D1D1D1;
        color: #000000 !important;
    }

    #LowerLimit {
        background-color: #D1D1D1;
        color: #000000 !important;
    }

    .card {
        border: 1px solid #e3b8c6;
        box-shadow: 0 2px 6px rgba(80, 110, 145, 0.18);
    }
    """),
    ui.tags.style("""
                .shiny-notification {
                    background-color: #000000 !important;
                    color: #FFFFFF !important;
                    border-radius: 10px !important;
                    width: 200px !important;
                }
                """),
    ui.layout_columns(
        ui.row(
            ui.tags.label('Obere Grenze'),
            ui.input_text('UpperLimit', '', int(2))
        ),
        ui.row(
            ui.tags.label('Untere Grenze'),
            ui.input_text('LowerLimit', '', int(-2))
        ),
        ui.input_checkbox('CAN', 'CAN', value = True),
        ui.input_checkbox('Intern', 'Intern', value = False),
    col_widths= [3,3,3] 
    ),
        ui.navset_card_pill(
        ui.nav_panel('Strom', ui.output_ui('StromZeigen')),
        ui.nav_panel('Spannung', 'Spannung Diagramm',ui.output_ui('SpannungZeigen'))
    ),
    theme = theme.sandstone

)

# Server Anteil des Tools
def server(input, output, session):

    # Zahlt die Punkte für die Lampe
    def PunkteZähler(PlotDateiDict, upperlim, lowerlim, dateiname):

        # Threshold für die Lampe. Jederzeit veränderbar
        threshold = 0.8
        keys = list(PlotDateiDict.keys())
        totalLength = 0
        withinLimits = 0
        try:
            for i in range(len(keys)):
                if dateiname in keys[i]:
                    datei = PlotDateiDict[list(PlotDateiDict.keys())[i]]
                    totalLength += len(datei)
                    withinLimits += len(datei[(datei['Abweichung'] > lowerlim) & (datei['Abweichung'] < upperlim)])

            if threshold < (withinLimits/totalLength):
                return ['#FFFFFF', '#00FF00']
            else:
                return ['#FF0000', '#FFFFFF']

        except Exception as e:
            return ['#FFFFFF', '#FFFFFF']


    # Grenze ansetzen und im Json File hinzufügen. Der grüne Bereich ist danach im Signalaufzeichnen geplottet.
    def VariablenEingaben():
        with open('Eingabe.json') as f:
            Datei = json.load(f)

        Datei['upper'] = input['UpperLimit']()
        Datei['lower'] = input['LowerLimit']()

        with open('Eingabe.json', 'w') as f:
            json.dump(Datei, f)


    @reactive.effect
    def ToggleVisibilityCAN():
        if input['CAN']() == True:
            ui.update_checkbox('Intern', value = False)

    @reactive.effect
    def ToggleVisibilityIntern():
        if input['Intern']() == True:
            ui.update_checkbox('CAN', value = False)


    # Schneidet die Punkte in verschiedenen CANape MF4 file
    @reactive.effect
    @reactive.event(input.FileSchneiden)
    def Filebutchering():
        #plotdateidict, _, _, _ = fb.DictTrenner(PlotDateiDict)
        fb.ZeitTrenner(PlotDateiDict)
        ui.notification_show('Fertig'),
        ui.tags.style("""
            .shiny-notification {
                background-color: #000000 !important;
                color: #FFFFFF !important;
                border-radius: 10px !important;
                width: 200px !important;
            }
            """)

    
    # @render.text
    # def VariablenZeigen():
    #     with open('Eingabe.json') as f:
    #         Datei = json.load(f)
    #         Inverter = {'Inverter': Datei['Inverter']}
    #         checkedfiles = [file.split('/')[-1] for file in Datei['CheckedFiles']]
    #         Signale = {'CAN': Datei['CAN'], 'Intern' : Datei['Intern']}


    #     return Inverter, checkedfiles, Signale


    # Gestaltet die Karte im Webpage. Hier sind Stromdiagramm und SpannungsDiagramm Funktionen für jeden hochgeladenen File gelaufen
    @reactive.calc
    def KarteGestaltung():
        print(f"direkt am Anfang des Kartegestaltung: {time.perf_counter() - start_time:.3f} seconds")
        global FehlerTyp
        VariablenEingaben()
        hlineplotfig = sa.Plothline()
        StromKarte = []
        SpannungsKarte = []

        if ErsterLauf[0]:

            # Multiprocessing, um die Auswertung von verschiedenen File parallel auszuführen
            with ProcessPoolExecutor(8) as executor:
                StromFutures = [executor.submit(StromDiagramm, pfad) for pfad in FilePfad]
                SpannungsFutures = [executor.submit(SpannungDiagramm, pfad) for pfad in FilePfad]

            print(f"direkt nach ProcessPoolExecutor : {time.perf_counter() - start_time:.3f} seconds")
            global StromFig
            global StromErrors
            global PlotDateiDict
            for f in StromFutures:
                try:
                    fig, hist, plotdatei,error = f.result()
                    # StromFig.append(f.result())
                    # StromErrors.append(None)
                    StromFig.append((fig, hist))
                    PlotDateiDict.update(plotdatei)
                    StromErrors.append(None)
                    if FehlerTyp[0] == 'Keine Fehler gefunden':
                        FehlerTyp[0] = error

                    else: FehlerTyp.append(error)

                except Exception as e:
                    _,_,_, error = f.result()
                    StromFig.append((None, None))
                    StromErrors.append(str(e))
                    if FehlerTyp[0] == 'Keine Fehler gefunden':
                        FehlerTyp[0] = error

                    else: FehlerTyp.append(error)


            global SpannungsFig
            global SpannungsErrors
            for f in SpannungsFutures:
                try:
                    fig, hist, plotdatei, error = f.result()
                    SpannungsFig.append((fig, hist))
                    PlotDateiDict.update(plotdatei)
                    SpannungsErrors.append(None)
                    if FehlerTyp[0] == 'Keine Fehler gefunden':
                        FehlerTyp[0] = error

                    else: FehlerTyp.append(error)

                except Exception as e:
                    _,_,_, error = f.result()
                    SpannungsFig.append((None, None))
                    SpannungsErrors.append(str(e))
                    if FehlerTyp[0] == 'Keine Fehler gefunden':
                        FehlerTyp[0] = error

                    else: FehlerTyp.append(error)

        for i, ((fig, hist), err) in enumerate(zip(StromFig, StromErrors)):
            dateiname = mdfObjekte[i].Pfad.split('/')[-1]
            zahl = PunkteZähler(PlotDateiDict, float(input['UpperLimit']()), float(input['LowerLimit']()), dateiname + '_Strom')
            if err is not None:
                StromKarte.append(
                    ui.card(
                        ui.h5(f"BL — {dateiname}"),
                        ui.tags.p(f"Fehler: {err}", style="color:red;")
                    )
                )
            elif fig is not None:

                # Sichtbarkeit von die Plotten umzuschalten. Wenn CAN -> CAN Punkte sind sichtbar und Intern sind unsichtbar, umgekehrt Logik für Intern
                StromFig[i][0].layout.shapes = hlineplotfig.layout.shapes
                if (len(StromFig[i][0].data) == 4 and input['CAN']()):
                    for p in range(len(StromFig[i])):
                        StromFig[i][p].data[0].visible = True
                        StromFig[i][p].data[1].visible = True
                        StromFig[i][p].data[2].visible = False
                        StromFig[i][p].data[3].visible = False
                        StromFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        StromFig[i][p].layout.yaxis.title.text = 'PT4_INVCtrl_DC_Curr_ST3 <br> - PT4_VEPM_INV_Curr_Max/Min_ST3'

                if (len(StromFig[i][0].data) == 4 and input['Intern']()):
                    for p in range(len(StromFig[i])):
                        StromFig[i][p].data[0].visible = False
                        StromFig[i][p].data[1].visible = False
                        StromFig[i][p].data[2].visible = True
                        StromFig[i][p].data[3].visible = True
                        StromFig[i][p].layout.xaxis.title.text = 'EDIN_n_SpdMech_Ie'
                        StromFig[i][p].layout.yaxis.title.text = 'EDBL_I_DcCurPrcssd_Ve <br> - EDIN_I_CurMin_Ie'                                          

                if (len(StromFig[i][0].data) == 2 and input['CAN']()):
                    for p in range(len(StromFig[i])):
                        StromFig[i][p].data[0].visible = True
                        StromFig[i][p].data[1].visible = False
                        StromFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        StromFig[i][p].layout.yaxis.title.text = 'PT4_INVCtrl_DC_Curr_ST3 <br> - PT4_VEPM_INV_Curr_Max/Min_ST3'

                if (len(StromFig[i][0].data) == 2 and input['Intern']()):
                    for p in range(len(StromFig[i])):
                        StromFig[i][p].data[0].visible = False
                        StromFig[i][p].data[1].visible = True
                        StromFig[i][p].layout.xaxis.title.text = 'EDIN_n_SpdMech_Ie'
                        StromFig[i][p].layout.yaxis.title.text = 'EDBL_I_DcCurPrcssd_Ve <br> - EDIN_I_CurMin_Ie' 

                for m in range(len(StromFig[i][1].data)):
                    StromFig[i][1].data[m].xbins.end = input['UpperLimit']()
                    StromFig[i][1].data[m].xbins.start = input['LowerLimit']()
                    #StromFig[i][1].data[m].xbins.size = str(float(input['UpperLimit']()) * 0.25 + 0.1)
                    StromFig[i][1].data[m].xbins.size = str((float(input['UpperLimit']()) - float(input['LowerLimit']())) / 6)
                Stromhtml = fig.to_html(full_html=True, include_plotlyjs='cdn')
                Stromhisthtml = hist.to_html(full_html=True, include_plotlyjs='cdn')
                
                StromKarte.append(
                ui.card(ui.layout_columns(
                                    ui.h5(f"BL — {dateiname}"),
                                    ui.div(
                                    ui.div(style= f"""width:20px;height:20px;border-radius:50%;border: 1px solid black;background-color:{zahl[0]};"""),
                                    ui.div(style= f"""width:20px;height:20px;border-radius:50%;border: 1px solid black;background-color:{zahl[1]};"""),
                                    style = 'display:flex; gap:8px; align-items:center;'
                                    ),
                                    col_widths= [10,2]
                                    ),
                    ui.layout_columns(
                        ui.card(
                    ui.tags.iframe(srcdoc=Stromhtml, style="width:100%; height:500px; border:none;")),
                    ui.card(
                    ui.tags.iframe(srcdoc = Stromhisthtml, style = "width:100%; height:500px; border:none;")
                    ),
                    col_widths= [7,5]
                    )
                    )
                )
            else:
                StromKarte.append(
                ui.card(
                    ui.h5(f"BL — {dateiname}"),
                    ui.h5('StromDiagramm nicht verfügbar')
                    )               
                )

        for i, ((fig, hist), err) in enumerate(zip(SpannungsFig, SpannungsErrors)):
            dateiname = mdfObjekte[i].Pfad.split('/')[-1]
            zahl = PunkteZähler(PlotDateiDict, float(input['UpperLimit']()), float(input['LowerLimit']()), dateiname + '_Spann')
            if err is not None:
                SpannungsKarte.append(
                    ui.card(
                        ui.h5(f"BL — {dateiname}"),
                        ui.tags.p(f"Fehler: {err}", style="color:red;")
                    )
                )
            elif fig is not None:

                # Sichtbarkeit von die Plotten umzuschalten. Wenn CAN -> CAN Punkte sind sichtbar und Intern sind unsichtbar, umgekehrt Logik für Intern
                SpannungsFig[i][0].layout.shapes = hlineplotfig.layout.shapes
                if (len(SpannungsFig[i][0].data) == 4 and input['CAN']()):
                    for p in range(len(SpannungsFig[i])):
                        SpannungsFig[i][p].data[0].visible = True
                        SpannungsFig[i][p].data[1].visible = True
                        SpannungsFig[i][p].data[2].visible = False
                        SpannungsFig[i][p].data[3].visible = False
                        SpannungsFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        SpannungsFig[i][p].layout.yaxis.title.text = 'PT4_INV2Ctrl_DC_Volt_ST3 <br> - PT4_VEPM_INV2_DschrgVolt_Min_ST3'


                if (len(SpannungsFig[i][0].data) == 4 and input['Intern']()):
                    for p in range(len(SpannungsFig[i])):
                        SpannungsFig[i][p].data[0].visible = False
                        SpannungsFig[i][p].data[1].visible = False
                        SpannungsFig[i][p].data[2].visible = True
                        SpannungsFig[i][p].data[3].visible = True
                        SpannungsFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        SpannungsFig[i][p].layout.yaxis.title.text = 'EDBL_V_DcVoltPrcssd_Ve <br> - EDIN_V_DchrgVoltMin_Ie'


                if (len(SpannungsFig[i][0].data) == 2 and input['CAN']()):
                    for p in range(len(SpannungsFig[i])):
                        SpannungsFig[i][p].data[0].visible = True
                        SpannungsFig[i][p].data[1].visible = False
                        SpannungsFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        SpannungsFig[i][p].layout.yaxis.title.text = 'PT4_INV2Ctrl_DC_Volt_ST3 <br> - PT4_VEPM_INV2_DschrgVolt_Min_ST3'
                    

                if (len(SpannungsFig[i][0].data) == 2 and input['Intern']()):
                    for p in range(len(SpannungsFig[i])):
                        SpannungsFig[i][p].data[0].visible = False
                        SpannungsFig[i][p].data[1].visible = True
                        SpannungsFig[i][p].layout.xaxis.title.text = 'PT4_INVCtrl_RPM_ST3'
                        SpannungsFig[i][p].layout.yaxis.title.text = 'EDBL_V_DcVoltPrcssd_Ve <br> - EDIN_V_DchrgVoltMin_Ie'

                
                for m in range(2):
                    SpannungsFig[i][1].data[m].xbins.end = input['UpperLimit']()
                    SpannungsFig[i][1].data[m].xbins.start = input['LowerLimit']()
                    #SpannungsFig[i][1].data[m].xbins.size = str(float(input['UpperLimit']()) * 0.25 + 0.1)
                    SpannungsFig[i][1].data[m].xbins.size = str((float(input['UpperLimit']()) - float(input['LowerLimit']())) / 6)
                Spannungshtml = fig.to_html(full_html=True, include_plotlyjs='cdn')
                Spannungshisthtml = hist.to_html(full_html=True, include_plotlyjs='cdn')
                
                SpannungsKarte.append(
                ui.card(
                    ui.layout_columns(
                    ui.h5(f"BL — {dateiname}"),
                    ui.div(
                    ui.div(style= f"""width:20px;height:20px;border-radius:50%;border: 1px solid black;background-color:{zahl[0]};"""),
                    ui.div(style= f"""width:20px;height:20px;border-radius:50%;border: 1px solid black;background-color:{zahl[1]};"""),
                    style = 'display:flex; gap:8px; align-items:center;'
                    ),
                    col_widths= [10,2]
                    ),
                    ui.layout_columns(
                        ui.card(
                    ui.tags.iframe(srcdoc=Spannungshtml, style="width:100%; height:500px; border:none;")),
                    ui.card(
                    ui.tags.iframe(srcdoc=Spannungshisthtml, style="width:100%; height:500px; border:none;")),
                    col_widths= [7,5]
                    )
                    )
                  )
            else:
                SpannungsKarte.append(
                ui.card(
                    ui.h5(f"BL — {dateiname}"),
                    ui.h5('SpannungsDiagramm nicht verfügbar')
                    )
                    )
        ErsterLauf[0] = False
        print(f"direkt am Ende des Kartegestaltung: {time.perf_counter() - start_time:.3f} seconds")
        return ui.TagList(*StromKarte), ui.TagList(*SpannungsKarte)


    # Zeigt die Stromkarte im Webpage
    @render.ui
    def StromZeigen():
        VariablenEingaben()
        StromKarte,_ = KarteGestaltung()
        return StromKarte

    # Zeigt die Spannungskarte im Webpage
    @render.ui
    def SpannungZeigen():
        _,SpannungKarte = KarteGestaltung()
        return SpannungKarte

    # Sammelt alle Fehler, die während des Laufs des Codes angetroffen wird
    @render.text
    def FehlerMeldung():
        global FehlerTyp
        FehlerTyp = [emp[0] for emp in FehlerTyp if emp]
        return "\n".join([str(err) for err in FehlerTyp] if FehlerTyp else ['Keine Fehler gefunden'])


    # Funktion um die Plots als Pdf Bericht zu speichern
    @reactive.effect
    @reactive.event(input.save, ignore_init= True)
    def SavePlots():
        global StromFig
        pdf = canvas.Canvas('C:/Users/YAARANE/report.pdf', pagesize= landscape(A2))
        width, height = landscape(A2)
        pdf.setFont("Times-Bold", 35)
        pdf.setFillColorRGB(0, 0, 0)
        pdf.drawString(20, 1150, 'EDBL -ACTV_BAT_')
        for i, (stromfig, spannungsfig) in enumerate(zip(StromFig, SpannungsFig)):
            pdf.setFont("Times-Bold", 25)
            pdf.drawString(500, 1150, f'Filename - {mdfObjekte[i].Pfad.split('/')[-1]}')
            
            try:
                StromFigBytes = stromfig[0].to_image(format = 'png')
                StromHistBytes = stromfig[1].to_image(format = 'png')
            except:
                StromFigBytes = go.Figure().to_image(format = 'png')
                StromHistBytes = go.Figure().to_image(format = 'png')
            try:
                SpannungsFigBytes = spannungsfig[0].to_image(format = 'png')
                SpannungsHistBytes = spannungsfig[1].to_image(format = 'png')
            except:
                SpannungsFigBytes = go.Figure().to_image(format = 'png')
                SpannungsHistBytes = go.Figure().to_image(format = 'png')

            Imagedraw(pdf, StromFigBytes, StromHistBytes, SpannungsFigBytes, SpannungsHistBytes)
            pdf.showPage()

        pdf.save()

        ui.notification_show('Fertig'),
        ui.tags.style("""
            .shiny-notification {
                background-color: #000000 !important;
                color: #FFFFFF !important;
                border-radius: 10px !important;
                width: 200px !important;
            }
            """)

app = App(app_ui, server)

if __name__ == '__main__':
    app.run(launch_browser = True, port = 8002)