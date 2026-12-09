import numpy as np
import pandas as pd
from pathlib import Path
from asammdf import MDF

  
Quelle = []

def QuelleAnsetzen(inverter: str):
    Quelle.clear()
    Quelle.append(inverter)


def GroupIndex(mdfFile, signalName, quelle):
    location = mdfFile.channels_db.get(signalName)

    for group, index in location:
        acqname = mdfFile.groups[group].channel_group.acq_name
        acqpath = mdfFile.groups[group].channel_group.acq_source.path
        if (quelle in signalName or quelle in acqname or 'C_56705404_30' in acqname) and len(location) == 1:
            #print(signalName, group, index, 'first if')
            return group, index    
        elif quelle in signalName and quelle in acqname:
            #print(signalName, group, index, 'second if')
            return group, index       
        elif quelle in acqpath or 'INV_Container1' in acqname or 'INV_Container2' in acqname :
                #print(signalName, group, index, 'else')
                return group, index
            
    else:
        group = 'Inverter nicht besteht'
        index = 'Wählen Sie die andere Inverter'
        return group, index


# Erstellt eine ChannelList, die alle gemessene Signale enthält
def SignaleLaden(filepfad: Path) -> list:
    MdfFile = MDF(filepfad, process_bus_logging=False)
    channels = MdfFile.channels_db
    ChannelList = [*channels.keys()]
    MdfFile.close()
    return ChannelList

# Prüft, ob die ausgewählte Signale gemessene wurden
def SignalPrüfen(ChannelList: list, target: str) -> str:
    targetChannels = []
    if target in ChannelList:
        targetChannels.append(target)
        
    else: 
        return ''

    return targetChannels[0]
    

def getSignal(mdfFile, signalName: str, column_name : str, group=None, index=None) -> pd.DataFrame:
    group, index = GroupIndex(mdfFile, signalName, Quelle[0])
    sig = mdfFile.get(signalName, group, index)
    timestamps = sig.timestamps
    value = sig.samples.astype(sig.samples.dtype.newbyteorder('='))
    dataframe = pd.DataFrame({'Time': timestamps, column_name: value})
    return dataframe
 

# Algorithmus um Min und Max Werten zu fangen
def AktivZeit(EDCFAktivDatei: pd.DataFrame):
    aktiv = EDCFAktivDatei['EDCFAktiv'].to_numpy()
    zeit  = EDCFAktivDatei['Time'].to_numpy()
    Ton  = zeit[1:][(aktiv[1:] == 1) & (aktiv[:-1] == 0)]
    Toff = zeit[1:][(aktiv[1:] == 0) & (aktiv[:-1] == 1)]
    return zip(Ton, Toff)

def MaxMinWerten(EDCFDatei : pd.DataFrame, ZeitTuple):
    maxval, minval = [], []
    Tmax, Tmin = [], []
    col = EDCFDatei['EDCFOffset'].to_numpy()
    for (an, zu) in ZeitTuple:
        idx_on  = EDCFDatei['Time'].to_numpy().searchsorted(an)
        idx_off = EDCFDatei['Time'].to_numpy().searchsorted(zu) + 1
        signale = col[idx_on:idx_off]

        if len(signale):
            maxval.append(float(signale.max()))
            minval.append(float(signale.min()))
            Tmax.append(EDCFDatei['Time'][idx_on + signale.argmax()])
            Tmin.append(EDCFDatei['Time'][idx_on + signale.argmin()])

    return maxval, minval, Tmax, Tmin


def BremseAktivZeit(BremseDatei: pd.DataFrame):
    aktiv = BremseDatei['BremseSignal'].to_numpy()
    zeit = BremseDatei['Time'].to_numpy()

    Ton = zeit[1:]