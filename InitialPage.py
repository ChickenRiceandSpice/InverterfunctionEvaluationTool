import time

start_time = time.perf_counter()

from asammdf import MDF
import SignalVerarbeitung.SignalHerbeischaffen as sh
from shiny import App, reactive, render, ui
import tkinter as tk
from tkinter.filedialog import askopenfilename
import subprocess, webbrowser, socket, threading, time
import json
from pathlib import Path


root = tk.Tk()
root.withdraw()
root.call('wm', 'attributes', '.', '-topmost', True)



# Class Definition
class UIEntities:
    def __init__(self, name: str, path : str = ''):
        self.name = name
        self.path = path
    
    def CheckboxErstellen(self):
        return ui.tags.div(
        ui.input_checkbox(self.name, self.name),
        )
    

class MDFDatei:
    def __init__(self, pfad: str):
        print(f"Vor Ladung der MDF Datei: {time.perf_counter() - start_time:.3f} seconds")

        self.Pfad = pfad
        self.MDFDatei = MDF(self.Pfad, process_bus_logging=False)
        print(f"Nach Ladung der MDF Datei: {time.perf_counter() - start_time:.3f} seconds")

    def InvPrüfen(self):
        print(f"Vor InvPrüfen: {time.perf_counter() - start_time:.3f} seconds")

        if flagNamengebung:
            group, index = sh.GroupIndex(self.MDFDatei, 'EDS_BL_bf_BattLimActv', InvAuswahl.get())
        else:
            group, index = sh.GroupIndex(self.MDFDatei, 'EDSL_M_TrqCmd_Ie', InvAuswahl.get())

        print(f"Nach InvPrüfen: {time.perf_counter() - start_time:.3f} seconds")
        return group, index


    def DateiSchließen(self):
        self.MDFDatei.close()


# Function Definition

# Reactive Variablen
AusgewählteFiles = reactive.value([])
mdfFile = reactive.value([])
InvAuswahl = reactive.value([])
Signale = reactive.value([])
mdfObjekte = []
checkedFiles = reactive.value([])
Fehler = reactive.value('Noch keine Fehler')

CAN = UIEntities('CAN')
Intern = UIEntities('Intern')
DCU = UIEntities('DCU')
EMAJ = UIEntities('EMAJ')
BL = ui.input_checkbox('BatterieLimitierung', 'Batterie Limitierung Strom/Spannung')
EDSC = UIEntities('EDSC')
EDSL = UIEntities('EDSL')

Alle = ui.input_checkbox('Alle', 'Alle Auswählen')
Namengebung = ui.input_checkbox('Alte', 'Alte Namengebung')

Prozesse = {'EMAJ': None, 'BL': None, 'DCU': None, 'EDSC': None, 'EDSL': None}
flagNamengebung = False

# UI Anteil
app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.tags.span('Verfügbare Signale: ', style='font-size: 20px'),
        ui.input_action_button('NächsteSchritt', 'Weiter', disabled=True, style = ''' position: fixed; bottom: 10px; right: 5px; '''),
        ui.input_select('InverterAuswahl', 'Inverter Auswählen', choices = ['INV1', 'INV2']),
        ui.tags.span('Wählen Sie Ihre gewünschte SignalQuelle', style='font-size: 20px'),
        ui.tags.div(
            CAN.CheckboxErstellen(),
            Intern.CheckboxErstellen()
        ),
        ui.tags.span('Wählen Sie die durchführenden Messungen:', style='font-size: 20px'),
        ui.tags.div(
            DCU.CheckboxErstellen(),
            EMAJ.CheckboxErstellen(),
            BL,
            EDSC.CheckboxErstellen(),
            EDSL.CheckboxErstellen()
        ),
        position='right',
        width=400
    ),
    ui.input_dark_mode(),
    ui.tags.div(style = 'height:50px;'),
    ui.input_action_button('Auswählen', 'Datei Laden'),
    ui.tags.br(),
    ui.tags.small('(Maximale 100 Files)'),
    ui.tags.div(style = 'height:50px;'),   
    ui.layout_columns(
    ui.h5('Ausgewählte Files: '),
    ui.tags.div(
        ui.output_text_verbatim('FehlerMeldung', 'Fehler Meldung'),
        style='justify-content:right; position: relative; width:400px; height: 100px; margin-left: 800px; overflow-y: auto;'
    ),
    col_widths= [2,10]
    ),
    ui.tags.div(Alle, style = "display: flex; justify-content: flex-end; position: relative; top: 10px; z-index: 10; left: 100px;"),
    ui.output_text_verbatim('Filezeigen'),
    ui.tags.div(style = 'height:50px;'),
    ui.tags.div(Namengebung, style = "display: flex; justify-content: flex-end; position: relative; top: 10px; z-index: 10; left: 100px;"),
    ui.h5('Checken Sie die benötigten Files: '),
    ui.tags.div(style = 'height:50px;'),
    ui.output_ui('FilesHinzufügen')
)

# Server Anteil
def server(input, output, session):
    print(f"Port Verbindung Versuch: {time.perf_counter() - start_time:.3f} seconds")
    def open_when_ready(port):
            print(f"Direkt Vor Verbindung: {time.perf_counter() - start_time:.3f} seconds")
            for _ in range(60):
                try:
                    s = socket.create_connection(("localhost", port), timeout=1)
                    s.close()
                    break
                except OSError:
                    time.sleep(0.5)
            webbrowser.open("http://localhost:" + str(port))
            print(f"Port Verbunden: {time.perf_counter() - start_time:.3f} seconds")

    def DumpJson():
        VariablenDict = {
            'CheckedFiles' : checkedFiles.get(),
            'Inverter' : InvAuswahl.get(),
            'CAN' : input[CAN.name](),
            'Intern' : input[Intern.name](),
            'DCU': input[DCU.name](),
            'EMAJ' : input[EMAJ.name](),
            'EDSC' : input[EDSC.name](),
            'EDSL' : input[EDSL.name](),
            'BatterieLimitierung' : input['BatterieLimitierung'](),
            'Namengebung' : input['Alte']()
        }

        with open('Eingabe.json', 'w') as f:
            json.dump(VariablenDict, f)

    @reactive.effect
    @reactive.event(input.Auswählen)
    def Auswahl():
        FileName = []
        ausgewählteFiles = askopenfilename(
            title = 'gewünschtes File auswählen (Maximale 100)',
            filetypes= [('MDF Files', '*.mf4 *.MF4')],
            multiple = True
        )
        AusgewählteFiles.set(list(ausgewählteFiles))
        mdfFile.set([UIEntities(files.split('/')[-1].replace('-', '_').replace('.','_').replace('+','_'), files) for files in AusgewählteFiles.get()])
        if len(ausgewählteFiles) > 100:
            ui.notification_show(str(len(ausgewählteFiles)) + ' Files gewählt. Wählen Sie maximal 100 Files', duration = 5)
            return None


        else:
            for i in range(len(ausgewählteFiles)):
                FileName.append(ausgewählteFiles[i].split('/')[-1])
            @render.text
            def Filezeigen():
                ui.update_action_button('NächsteSchritt', disabled = False)
                return "\n".join(FileName)

    @render.ui
    def FilesHinzufügen():
        if len(AusgewählteFiles.get()) > 100:
            return None
        return ui.TagList(*[ cb.CheckboxErstellen() for cb in mdfFile.get()])

    @reactive.effect
    @reactive.event(input['Alle'])
    def SelectAll():
        for file in mdfFile.get():
            ui.update_checkbox(file.name, value=input['Alle']())     
    
    @reactive.effect
    @reactive.event(input.InverterAuswahl)
    def InverterWählen():
        InvAuswahl.set(input.InverterAuswahl())
        print(InvAuswahl.get())

    @render.text
    def FehlerMeldung():
        global Fehler
        return Fehler.get()



    @reactive.effect
    @reactive.event(input.NächsteSchritt, ignore_init= True)
    def WeiterFunction():
        global flagNamengebung, Fehler
        if input[EMAJ.name]() == True:
            flagNamengebung = input['Alte']()
            angehakteFiles = []
            angehakteFilePath = []
            [angehakteFiles.append(file.name) for file in mdfFile.get() if input[file.name]() == True]
            [angehakteFilePath.append(file.path) for file in mdfFile.get() if input[file.name]() == True]
    
            checkedFiles.set(angehakteFilePath)

            for path in checkedFiles.get():
                datei = MDFDatei(path)
                try:
                    group, _ = datei.InvPrüfen()
                    Fehler.set('')
                except Exception as e:
                    Fehler.set('Falsche Namengebung ausgewählt')
                    return Fehler
                datei.DateiSchließen()
                if group == 'Inverter nicht besteht':
                    ui.notification_show(group + '. Wählen Sie die andere Inverter für '
                                         + path.split('/')[-1], duration = 20)
                    return None

                
            DumpJson()
            if Prozesse['EMAJ'] is not None:
                Prozesse['EMAJ'].terminate()
                Prozesse['EMAJ'].wait()

            Prozesse['EMAJ'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'EMAJSkripte/EMAJAuswertung.py'),
                "--port",
                "8005"
            ])

            threading.Thread(target=open_when_ready, args=(8005,), daemon=True).start()


        if input['BatterieLimitierung']() == True:
            print(f"Vor BL nach Weiter: {time.perf_counter() - start_time:.3f} seconds")
            flagNamengebung = input['Alte']() is True
            angehakteFiles = []
            angehakteFilePath = []
            [angehakteFiles.append(file.name) for file in mdfFile.get() if input[file.name]() == True]
            [angehakteFilePath.append(file.path) for file in mdfFile.get() if input[file.name]() == True]
         
            checkedFiles.set(angehakteFilePath)

            for path in checkedFiles.get():
                datei = MDFDatei(path)
                try:
                    group, _ = datei.InvPrüfen()
                    Fehler.set('')
                except Exception as e:
                    Fehler.set('Falsche Namengebung ausgewählt')
                    return Fehler
                datei.DateiSchließen()
                if group == 'Inverter nicht besteht':
                    ui.notification_show(group + '. Wählen Sie die andere Inverter für '
                                         + path.split('/')[-1], duration = 20)
                    return None
                
        
            DumpJson()
            if Prozesse['BL'] is not None:
                Prozesse['BL'].terminate()
                Prozesse['BL'].wait()

            Prozesse['BL'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'BLSkripte/BLAuswertung.py'),
                "--port",
                "8002"
            ])
            print(f"Nach BL: {time.perf_counter() - start_time:.3f} seconds")
            threading.Thread(target=open_when_ready, args=(8002,), daemon=True).start()

        if input[EDSC.name]() == True:
            flagNamengebung = input['Alte']()
            angehakteFiles = []
            angehakteFilePath = []
            [angehakteFiles.append(file.name) for file in mdfFile.get() if input[file.name]() == True]
            [angehakteFilePath.append(file.path) for file in mdfFile.get() if input[file.name]() == True]

            checkedFiles.set(angehakteFilePath)

            for path in checkedFiles.get():
                datei = MDFDatei(path)
                try:
                    group, _ = datei.InvPrüfen()
                    Fehler.set('')
                except Exception as e:
                    Fehler.set('Falsche Namengebung ausgewählt')
                    return Fehler
                datei.DateiSchließen()
                if group == 'Inverter nicht besteht':
                    ui.notification_show(group + '. Wählen Sie die andere Inverter für '
                                            + path.split('/')[-1], duration = 20)
                    return None


            DumpJson()
            if Prozesse['EDSC'] is not None:
                Prozesse['EDSC'].terminate()
                Prozesse['EDSC'].wait()

            Prozesse['EDSC'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'EDSCSkripte/EDSC.py'),
                "--port",
                "8050"
            ])

            threading.Thread(target=open_when_ready, args=(8050,), daemon=True).start()

        if input[EDSL.name]() == True:
            flagNamengebung = input['Alte']()
            angehakteFiles = []
            angehakteFilePath = []
            [angehakteFiles.append(file.name) for file in mdfFile.get() if input[file.name]() == True]
            [angehakteFilePath.append(file.path) for file in mdfFile.get() if input[file.name]() == True]
    
            checkedFiles.set(angehakteFilePath)

            for path in checkedFiles.get():
                datei = MDFDatei(path)
                try:
                    group, _ = datei.InvPrüfen()
                    Fehler.set('')
                except Exception as e:
                    Fehler.set('Falsche Namengebung ausgewählt')
                    return Fehler
                datei.DateiSchließen()
                if group == 'Inverter nicht besteht':
                    ui.notification_show(group + '. Wählen Sie die andere Inverter für '
                                            + path.split('/')[-1], duration = 20)
                    return None

                
            DumpJson()
            if Prozesse['EDSL'] is not None:
                Prozesse['EDSL'].terminate()
                Prozesse['EDSL'].wait()

            Prozesse['EDSL'] = subprocess.Popen([
                "shiny",
                "run",
                str(Path.cwd() / 'EDSLSkripte/EDSL.py'),
                "--port",
                "8034"
            ])
            threading.Thread(target=open_when_ready, args=(8034,), daemon=True).start()



        if input[DCU.name]() == True:
            flagNamengebung = input['Alte']()
            if InvAuswahl.get() == 'INV2':
                ui.notification_show('DCU Messung besteht nicht für INV2', duration = 5)
                return None
                 
            if InvAuswahl.get() == 'INV1':
                angehakteFiles = []
                angehakteFilePath = []
                [angehakteFiles.append(file.name) for file in mdfFile.get() if input[file.name]() == True]
                [angehakteFilePath.append(file.path) for file in mdfFile.get() if input[file.name]() == True]
    
                checkedFiles.set(angehakteFilePath)
    
                for path in checkedFiles.get():
                    datei = MDFDatei(path)
                    try:
                        group, _ = datei.InvPrüfen()
                        Fehler.set('')
                    except Exception as e:
                        Fehler.set('Falsche Namengebung ausgewählt')
                        return Fehler
                    datei.DateiSchließen()
                    if group == 'Inverter nicht besteht':
                        ui.notification_show(group + '. Wählen Sie die andere Inverter für '
                                                + path.split('/')[-1], duration = 20)
                        return None

                DumpJson()
                if Prozesse['DCU'] is not None:
                    Prozesse['DCU'].terminate()
                    Prozesse['DCU'].wait()

                Prozesse['DCU'] = subprocess.Popen([
                    "shiny",
                    "run",
                    str(Path.cwd() / 'DCUSkripte' / 'DCU_dashboard_app.py'),
                    "--port",
                    "8070"
                ])
                threading.Thread(target=open_when_ready, args=(8070,), daemon=True).start()            


# App
app = App(app_ui, server)

if __name__ == "__main__":
    app.run(launch_browser=True, port = 7990)
