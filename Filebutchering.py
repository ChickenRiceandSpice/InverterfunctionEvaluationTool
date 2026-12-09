from asammdf import MDF
import tkinter as tk
import json
from tkinter import filedialog
import numpy as np


root = tk.Tk()
root.withdraw()
root.call('wm', 'attributes', '.', '-topmost', True)


StromGenDirIntern = f'C:/Users/YAARANE/Documents/Messungen/Bins/BL_Strom_Gen'
StromMotDirIntern = f'C:/Users/YAARANE/Documents/Messungen/Bins/BL_Strom_Mot'
SpannungGenDirIntern = f'C:/Users/YAARANE/Documents/Messungen/Bins/BL_Spannung_Gen'
SpannungMotDirIntern = f'C:/Users/YAARANE/Documents/Messungen/Bins/BL_Spannung_Mot'


def DictTrenner(Plotdatei: dict):


    PlotDateiInternGenStrom = {}
    PlotDateiInternMotStrom = {}
    PlotDateiInternGenSpannung = {}
    PlotDateiInternMotSpannung = {}


    PlotDateikeys = list(Plotdatei.keys())
    for keyname in PlotDateikeys:
        if keyname[-9:-4] == 'Strom':
            if keyname[-3:] == 'Gen':
                PlotDateiInternGenStrom.update({keyname: Plotdatei[keyname]})
            elif keyname[-3:] == 'Mot':
                PlotDateiInternMotStrom.update({keyname: Plotdatei[keyname]})

        elif keyname[-9:-4] == 'Spann':
            if keyname[-3:] == 'Gen':
                PlotDateiInternGenSpannung.update({keyname: Plotdatei[keyname]})
            elif keyname[-3:] == 'Mot':
                PlotDateiInternMotSpannung.update({keyname: Plotdatei[keyname]})

    return PlotDateiInternGenStrom, PlotDateiInternMotStrom, PlotDateiInternGenSpannung, PlotDateiInternMotSpannung


def ZeitTrenner(plotdateidict: dict):
    for keyname in list(plotdateidict.keys()):
        PlotDateiZeit = plotdateidict[keyname]['Time'].to_numpy()
        PlotDateiZeit = np.unique(PlotDateiZeit.astype(int))
        MDFFileVerarbeitung(PlotDateiZeit, keyname)

        

def MDFFileVerarbeitung(time, filedetail):
    mdfFile = MDF(filedetail[:-10], process_bus_logging=False)
    for t in time:
        section = mdfFile.cut(start = int(t)-5, stop = int(t)+5)
        if filedetail[-9:] == 'Strom_Gen':
            section.save(StromGenDirIntern + f'/{t}_{filedetail.split('/')[-1][:-10]}')

        elif filedetail[-9:] == 'Strom_Mot':
            section.save(StromMotDirIntern + f'/{t}_{filedetail.split('/')[-1][:-10]}')

        elif filedetail[-9:] == 'Spann_Gen':
            section.save(SpannungGenDirIntern + f'/{t}_{filedetail.split('/')[-1][:-10]}')

        elif filedetail[-9:] == 'Spann_Mot':
            section.save(SpannungMotDirIntern + f'/{t}_{filedetail.split('/')[-1][:-10]}')


    mdfFile.close()


    
