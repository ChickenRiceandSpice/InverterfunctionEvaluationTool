import numpy as np
import pandas as pd
import plotly.graph_objs as go
import plotly.express as px
import json
import time

start_time = time.perf_counter()
# Grenze Variablen

def Grenzesetzen():
    with open('Eingabe.json') as f:
        Datei = json.load(f)
        untergrenze = Datei['lower']
        höchstgrenze = Datei['upper']

    return untergrenze, höchstgrenze

'''
Unterschiedliche Functions, sodass sie später bei Bedarf verändern könnten
'''
def MaxAbweichungSammler(GesamterDatenFrame):
    ZwischenWerten = pd.DataFrame()
    MaxWerten = pd.DataFrame()
    for val in GesamterDatenFrame.index:
        if GesamterDatenFrame['Abweichung'][val] < 0:
            ZwischenWerten = pd.concat([ZwischenWerten, GesamterDatenFrame.loc[[val]]])
        else:
            if not ZwischenWerten.empty:
                min_idx = ZwischenWerten['Abweichung'].idxmin()
                MaxWerten = pd.concat([MaxWerten, GesamterDatenFrame.loc[[min_idx]]])
            
            ZwischenWerten = pd.DataFrame()

    if not ZwischenWerten.empty:
        min_idx = ZwischenWerten['Abweichung'].idxmin()
        MaxWerten = pd.concat([MaxWerten, GesamterDatenFrame.loc[[min_idx]]])
    
    return MaxWerten

def Plothline():
    untergrenze, höchstgrenze = Grenzesetzen()
    fig = go.Figure()
    # fig.add_hline(y = int(untergrenze), line_color = "#FF0000")
    # fig.add_hline(y = int(höchstgrenze), line_color = "#FF0000")

    fig.add_hrect(y0 = untergrenze, y1 = höchstgrenze, fillcolor = "#7CFF70", opacity = 0.2, line = dict(color = '#FFFFFF', width = 1))
    return fig

# Diagramm, das einen Vergleich zwischen maximal erlaubten STROM und dem aktuellen STROM für einen __GENERATOR__ zeigt
def PlotDCStrom(CanDateiGen: pd.DataFrame, InternDateiGen: pd.DataFrame, CanDateiMot: pd.DataFrame, InternDateiMot: pd.DataFrame):
    line = Plothline()
    fig1 = go.Figure()
    fig2 = go.Figure()

    print(f"direkt am Anfang des PlotDCStrom: {time.perf_counter() - start_time:.3f} seconds")
    if not CanDateiGen.empty:
        fig1.add_scatter(x = CanDateiGen['MotorDrehzahlCAN'].to_numpy(), y = CanDateiGen['Abweichung'].to_numpy(), mode = 'markers', marker = dict(color= "#B10000"),
                         customdata= np.column_stack([CanDateiGen['Time'].to_numpy()]),hovertemplate='Motor Drehzahl: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>', name = 'CAN Gen')

        fig2.add_scatter(x = InternDateiGen['MotorDrehzahlIntern'].to_numpy(), y = InternDateiGen['Abweichung'].to_numpy(), mode = 'markers', marker = dict(color= "#B700FF"), visible=False,
                         customdata= np.column_stack([InternDateiGen['Time'].to_numpy()]),hovertemplate='Motor Drehzahl: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>', name = 'Intern Gen')

    if not CanDateiMot.empty:
        fig1.add_scatter(x = CanDateiMot['MotorDrehzahlCAN'].to_numpy(), y = CanDateiMot['Abweichung'].to_numpy(), mode = 'markers', marker = dict(color= "#B15E00"),
                                 customdata= np.column_stack([CanDateiMot['Time'].to_numpy()]),hovertemplate='Motor Drehzahl: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>', name = 'CAN Mot')

        fig2.add_scatter(x = InternDateiMot['MotorDrehzahlIntern'].to_numpy(), y = InternDateiMot['Abweichung'].to_numpy(), mode = 'markers', marker = dict(color= "#FF002B"), visible=False,
                                 customdata= np.column_stack([InternDateiMot['Time'].to_numpy()]),hovertemplate='Motor Drehzahl: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>', name = 'Intern Mot')

    fig = go.Figure(data = fig1.data + fig2.data)
    
    fig.update_xaxes(gridcolor="#081B41", zerolinecolor = '#423903', autorange = True)
    fig.update_yaxes(gridcolor="#081B41", zerolinecolor = '#423903', autorange = True)
    fig.update_traces(showlegend = True)

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#E5ECF6",
        font_color="#000000",
        shapes = line.layout.shapes
    )

    fig.data

    print(f"direkt am Ende des PlotDCStrom: {time.perf_counter() - start_time:.3f} seconds")
    if fig.data == ():
        return None
    else:
        return fig

    
def PlotDCSpannung(PlotDateiCANGen: pd.DataFrame, PlotDateiEDBLGen: pd.DataFrame, PlotDateiCANMot: pd.DataFrame, PlotDateiEDBLMot: pd.DataFrame):
    fig1 = go.Figure()
    fig2 = go.Figure()

    print(f"direkt am Anfang des PlotDCSpannung: {time.perf_counter() - start_time:.3f} seconds")
    if not PlotDateiCANGen.empty:
        fig1.add_scatter(x = PlotDateiCANGen['MotorDrehzahlCAN'].to_numpy(), y = PlotDateiCANGen['Abweichung'].to_numpy(), mode = 'markers', name = 'CAN Gen', marker = dict(color= "#B10000"),
                                customdata= np.column_stack([PlotDateiCANGen['Time'].to_numpy()]),hovertemplate='MotorDrehzahlCAN: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>')

        fig2.add_scatter(x = PlotDateiEDBLGen['MotorDrehzahlIntern'].to_numpy(), y = PlotDateiEDBLGen['Abweichung'].to_numpy(), name = 'Intern Gen', mode = 'markers', marker = dict(color= "#B700FF"), visible=False,
                                        customdata= np.column_stack([PlotDateiEDBLGen['Time'].to_numpy()]),hovertemplate='MotorDrehzahlIntern: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>')

    if not PlotDateiCANMot.empty:
        fig1.add_scatter(x = PlotDateiCANMot['MotorDrehzahlCAN'].to_numpy(), y = PlotDateiCANMot['Abweichung'].to_numpy(),  name = 'CAN Mot', mode = 'markers', marker = dict(color= "#B15E00"),
                                        customdata= np.column_stack([PlotDateiCANMot['Time'].to_numpy()]),hovertemplate='MotorDrehzahlCAN: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>')

        fig2.add_scatter(x = PlotDateiEDBLMot['MotorDrehzahlIntern'].to_numpy(), y = PlotDateiEDBLMot['Abweichung'].to_numpy(), name = 'Intern Mot', mode = 'markers', marker = dict(color= "#FF002B"), visible=False,
                                                customdata= np.column_stack([PlotDateiEDBLMot['Time'].to_numpy()]),hovertemplate='MotorDrehzahlIntern: %{x}<br>''Abweichung: %{y}<br>''Zeit: %{customdata[0]:.3f}s''<extra></extra>')


    fig = go.Figure(data = fig1.data + fig2.data)

    fig.update_xaxes(gridcolor="#081B41", autorange = True)
    fig.update_yaxes(gridcolor="#081B41", zerolinecolor = "#423903", autorange = True)
    fig.update_traces(showlegend = True)

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#E5ECF6",
        font_color="#000000"
    )

    print(f"direkt am Ende des PlotDCSpannung: {time.perf_counter() - start_time:.3f} seconds")
    if fig.data == ():
        return None
    else:
        return fig


def PlotEMAJ(MaxCANDatei: pd.DataFrame, MinCANDatei: pd.DataFrame, MAXInternDatei: pd.DataFrame, MINInternDatei: pd.DataFrame ):
    fig1 = go.Figure()
    fig2 = go.Figure()
    fig1.add_scatter(x = MaxCANDatei['MotorDrehzahl'], y = MaxCANDatei['MaxWerten'], customdata= np.stack([MaxCANDatei['Zeit']], axis = 1), visible = True, mode = 'markers',
                     hovertemplate='MotorDrehzahl: %{x}<br>'
                                   'MaxWerten: %{y}<br>'
                                   'Zeit: %{customdata[0]:.3f}s'
                                   '<extra></extra>', marker = dict(color= "#B10000"))


    fig1.update_traces(name='MaxWerten CAN', showlegend = True)#, marker_color = "#B10000")

    fig1.add_scatter(x = MinCANDatei['MotorDrehzahl'], y = MinCANDatei['MinWerten'], customdata= np.stack([MinCANDatei['Zeit']], axis = 1),
                    mode = 'markers',name = 'MinWerten CAN', visible = True,
                    hovertemplate='MotorDrehzahl: %{x}<br>'
                                  'MinWerten: %{y}<br>'
                                  'Zeit: %{customdata[0]:.3f}s'
                                  '<extra></extra>', marker = dict(color= "#B15E00"))


    fig2.add_scatter(x = MAXInternDatei['MotorDrehzahl'], y = MAXInternDatei['MaxWerten'], customdata= np.stack([MAXInternDatei['Zeit']], axis = 1), visible = False, mode = 'markers',
                    hovertemplate='MotorDrehzahl: %{x}<br>'
                                  'MaxWerten: %{y}<br>'
                                  'Zeit: %{customdata[0]:.3f}s'
                                  '<extra></extra>', marker = dict(color= "#B700FF"))
    fig2.update_traces(name='MaxWerten Intern', showlegend = True)#, marker_color = "#B700FF")

    fig2.add_scatter(x = MINInternDatei['MotorDrehzahl'], y = MINInternDatei['MinWerten'], customdata= np.stack([MINInternDatei['Zeit']], axis = 1),
                    mode = 'markers', name = 'MinWerten Intern', visible = False,
                    hovertemplate='MotorDrehzahl: %{x}<br>'
                                  'MinWerten: %{y}<br>'
                                  'Zeit: %{customdata[0]:.3f}s'
                                  '<extra></extra>', marker = dict(color="#FF002B"))



    fig = go.Figure(data = fig1.data + fig2.data)
    fig.update_xaxes(gridcolor="#081B41", title_text = 'Motor Drehzahl (rpm)', title_font = dict(size = 16), autorange = True)
    fig.update_yaxes(gridcolor="#081B41", title_text = 'TorqComf Wert', title_font = dict(size = 16), zerolinecolor = "#423903", autorange = True)

    fig.update_layout(
        xaxis = dict(range = [0, 10000]),
        yaxis = dict(range = [-20,20]), 
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#E5ECF6",
        font_color="#000000"
    )

    return fig


def HistogramPlot(PlotDateiCANGen: pd.DataFrame, PlotDateiInternGen: pd.DataFrame, PlotDateiCANMot: pd.DataFrame, PlotDateiInternMot: pd.DataFrame):

    fig1 = go.Figure()
    fig2 = go.Figure()
    untergrenze, höchstgrenze = Grenzesetzen()

    print(f"direkt am Anfang des PlotHistogram: {time.perf_counter() - start_time:.3f} seconds")
    if not PlotDateiCANGen.empty:
        fig1.add_trace(
            go.Histogram(
                x = PlotDateiCANGen['Abweichung'].to_numpy(),
                xbins= dict(start = untergrenze, end = höchstgrenze, size = 0.1),
                histnorm = 'percent',
                marker_color = "#C24949",
                name = 'CAN Gen'
            )
        )

    if not PlotDateiInternGen.empty:
        fig2.add_trace(
                go.Histogram(
                    x = PlotDateiInternGen['Abweichung'].to_numpy(),
                    xbins= dict(start = -2, end = 2, size = 0.1),
                    histnorm = 'percent',
                    marker_color = "#945EAA",
                    visible = False,
                    name = 'Intern Gen'
                )
            )
        
    if not PlotDateiCANMot.empty:
        fig1.add_trace(
                go.Histogram(
                    x = PlotDateiCANMot['Abweichung'].to_numpy(),
                    xbins= dict(start = untergrenze, end = höchstgrenze, size = 0.1),
                    histnorm = 'percent',
                    marker_color = "#A87B48",
                    name = 'CAN Mot'
                )
            )

    if not PlotDateiInternMot.empty:
        fig2.add_trace(
                    go.Histogram(
                        x = PlotDateiInternMot['Abweichung'].to_numpy(),
                        xbins= dict(start = -2, end = 2, size = 0.1),
                        histnorm = 'percent',
                        marker_color = "#FF617B",
                        visible = False,
                        name = 'Intern Mot'
                    )
                )


    fig = go.Figure(data = fig1.data + fig2.data)
    fig.update_layout(bargap = 0.1)
    fig.update_xaxes(gridcolor="#081B41", autorange = True)
    fig.update_yaxes(dtick = 10, gridcolor="#081B41", zerolinecolor = "#423903", autorange = True)

    print(f"direkt am Ende des PlotHistogram: {time.perf_counter() - start_time:.3f} seconds")
    if fig.data == ():
        return None
    else:
        return fig
    

def EDSCPlot(PlotDatei, name):
    FehlerAussage = f'Die Datei aus File: {name}  kann nicht geplottet werden'
    if PlotDatei is None:
        return FehlerAussage
    else:
        schließ = EDSCPlots(PlotDatei, name, 'SchließZeit')
        spderr = EDSCPlots(PlotDatei, name, 'SpdError')
        return (schließ.norm(), schließ.silent(), schließ.fast(), spderr.norm(), spderr.silent(), spderr.fast())


def EDSCPlotSammeln(Plots: list):
    schließnorm = []
    schließsilent = []
    schließfast = []

    spderrornorm = []
    spderrorsilent = []
    spderrorfast = []

    nonedata = []

    for plot in Plots:
        if type(plot) != str:
            schließnorm += plot[0].data
            schließsilent += plot[1].data
            schließfast += plot[2].data
        
            spderrornorm += plot[3].data
            spderrorsilent += plot[4].data
            spderrorfast += plot[5].data

        else:
            nonedata.append(plot)


    def combine_traces(traces):
        if not traces:
            return []

        first_trace = traces[0]
        combined_trace = go.Scatter(
            x=np.concatenate([np.asarray(trace.x) for trace in traces]),
            y=np.concatenate([np.asarray(trace.y) for trace in traces]),
            customdata = np.concatenate([np.asarray(trace.customdata) for trace in traces]),
            mode='markers',
            name=first_trace.name,
            marker=first_trace.marker,
            hovertemplate=first_trace.hovertemplate,

        )

        return [combined_trace]


    schließfig = go.Figure(data=(combine_traces(schließnorm) + combine_traces(schließsilent) + combine_traces(schließfast)))
    spderrfig = go.Figure(data=(combine_traces(spderrornorm) + combine_traces(spderrorsilent) + combine_traces(spderrorfast)))

    schließfig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#E5ECF6",
        font_color="#000000"
        )

    schließfig.update_xaxes(title_text = 'Solldrehzahl (rpm)', gridcolor="#081B41", autorange = True)
    schließfig.update_yaxes(title_text = 'Schließzeit (s)', gridcolor="#081B41", autorange = True)

    spderrfig.update_layout(
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#E5ECF6",
            font_color="#000000"
            )
    
    spderrfig.update_xaxes(title_text = 'Solldrehzahl (rpm)', gridcolor="#081B41", autorange = True)
    spderrfig.update_yaxes(title_text = 'Speed Error (rpm)', gridcolor="#081B41", autorange = True)

    return schließfig, spderrfig, nonedata


class EDSCPlots():
    def __init__(self, PlotDatei, Name, Art):
        self.PlotDatei = PlotDatei
        self.filename = Name
        self.Art = Art

    def norm(self):
        fig = go.Figure()
        if self.Art == 'SchließZeit':
            y = self.PlotDatei['SchließZeit']
        elif self.Art == 'SpdError':
            y = self.PlotDatei['SpdError']
        fig.add_scatter(x = self.PlotDatei['SollDrehzahl'][self.PlotDatei['SchaltMode'] == 'NORM'], y = y[self.PlotDatei['SchaltMode'] == 'NORM'], mode = 'markers', visible = True,
            marker = dict(symbol = 'x',color = '#B80000',size = 10),name = 'NORM',
            customdata= np.stack([self.PlotDatei['SchaltMode'][self.PlotDatei['SchaltMode'] == 'NORM'], self.PlotDatei['Time'][self.PlotDatei['SchaltMode'] == 'NORM'],
                self.PlotDatei['FeedFwdTerm'][self.PlotDatei['SchaltMode'] == 'NORM'], self.PlotDatei['Pterm'][self.PlotDatei['SchaltMode'] == 'NORM'], self.PlotDatei['Iterm'][self.PlotDatei['SchaltMode'] == 'NORM'], 
                self.PlotDatei['IstMoment'][self.PlotDatei['SchaltMode'] == 'NORM'], self.PlotDatei['SummeMoment'][self.PlotDatei['SchaltMode'] == 'NORM'], np.full(len(self.PlotDatei[self.PlotDatei['SchaltMode'] == 'NORM']), self.filename)], axis = 1),
                hovertemplate= ("SollDrehzahl: %{x:.0f} rpm<br>"
                                f"{self.Art}: %{{y:.3f}} s<br>"
                                "Mode: %{customdata[0]}<br>"
                                "Zeit:  %{customdata[1]:.3f} s<br>"
                                "FeedFwdTerm:  %{customdata[2]:.3f}<br>"
                                "Pterm:  %{customdata[3]:.3f}<br>"
                                "Iterm:  %{customdata[4]:.3f}<br>"
                                "IstMoment:  %{customdata[5]:.3f}<br>"
                                "SummeMoment:  %{customdata[6]:.3f}<br>"
                                "Name:  %{customdata[7]}<br>"
                                "<extra></extra>"))

        return fig

    def silent(self):
        fig = go.Figure()
        if self.Art == 'SchließZeit':
            y = self.PlotDatei['SchließZeit']
        elif self.Art == 'SpdError':
            y = self.PlotDatei['SpdError']
        fig.add_scatter(x = self.PlotDatei['SollDrehzahl'][self.PlotDatei['SchaltMode'] == 'SILENT'], y = y[self.PlotDatei['SchaltMode'] == 'SILENT'], mode = 'markers', visible = True,
            marker = dict(symbol = 'cross',color = "#3CFF00",size = 10),name = 'SILENT',
            customdata= np.stack([self.PlotDatei['SchaltMode'][self.PlotDatei['SchaltMode'] == 'SILENT'], self.PlotDatei['Time'][self.PlotDatei['SchaltMode'] == 'SILENT'],
                self.PlotDatei['FeedFwdTerm'][self.PlotDatei['SchaltMode'] == 'SILENT'], self.PlotDatei['Pterm'][self.PlotDatei['SchaltMode'] == 'SILENT'], self.PlotDatei['Iterm'][self.PlotDatei['SchaltMode'] == 'SILENT'], 
                self.PlotDatei['IstMoment'][self.PlotDatei['SchaltMode'] == 'SILENT'], self.PlotDatei['SummeMoment'][self.PlotDatei['SchaltMode'] == 'SILENT'], np.full(len(self.PlotDatei[self.PlotDatei['SchaltMode'] == 'SILENT']), self.filename)], axis = 1),
                hovertemplate= ("SollDrehzahl: %{x:.0f} rpm<br>"
                                f"{self.Art}: %{{y:.3f}} s<br>"
                                "Mode: %{customdata[0]}<br>"
                                "Zeit:  %{customdata[1]:.3f} s<br>"
                                "FeedFwdTerm:  %{customdata[2]:.3f}<br>"
                                "Pterm:  %{customdata[3]:.3f}<br>"
                                "Iterm:  %{customdata[4]:.3f}<br>"
                                "IstMoment:  %{customdata[5]:.3f}<br>"
                                "SummeMoment:  %{customdata[6]:.3f}<br>"
                                "Name:  %{customdata[7]}<br>"
                                "<extra></extra>"))

        return fig

    def fast(self):
        fig = go.Figure()
        if self.Art == 'SchließZeit':
            y = self.PlotDatei['SchließZeit']
        elif self.Art == 'SpdError':
            y = self.PlotDatei['SpdError']
        fig.add_scatter(x = self.PlotDatei['SollDrehzahl'][self.PlotDatei['SchaltMode'] == 'FAST'], y = y[self.PlotDatei['SchaltMode'] == 'FAST'], mode = 'markers', visible = True,
            marker = dict(symbol = 'hexagon',color = "#00E4F5",size = 10),name = 'FAST',
            customdata= np.stack([self.PlotDatei['SchaltMode'][self.PlotDatei['SchaltMode'] == 'FAST'], self.PlotDatei['Time'][self.PlotDatei['SchaltMode'] == 'FAST'],
                self.PlotDatei['FeedFwdTerm'][self.PlotDatei['SchaltMode'] == 'FAST'], self.PlotDatei['Pterm'][self.PlotDatei['SchaltMode'] == 'FAST'], self.PlotDatei['Iterm'][self.PlotDatei['SchaltMode'] == 'FAST'], 
                self.PlotDatei['IstMoment'][self.PlotDatei['SchaltMode'] == 'FAST'], self.PlotDatei['SummeMoment'][self.PlotDatei['SchaltMode'] == 'FAST'], np.full(len(self.PlotDatei[self.PlotDatei['SchaltMode'] == 'FAST']), self.filename)], axis = 1),
                hovertemplate= ("SollDrehzahl: %{x:.0f} rpm<br>"
                                f"{self.Art}: %{{y:.3f}} s<br>"
                                "Mode: %{customdata[0]}<br>"
                                "Zeit:  %{customdata[1]:.3f} s<br>"
                                "FeedFwdTerm:  %{customdata[2]:.3f}<br>"
                                "Pterm:  %{customdata[3]:.3f}<br>"
                                "Iterm:  %{customdata[4]:.3f}<br>"
                                "IstMoment:  %{customdata[5]:.3f}<br>"
                                "SummeMoment:  %{customdata[6]:.3f}<br>"
                                "Name:  %{customdata[7]}<br>"
                                "<extra></extra>"))

        return fig


def EmajSchwingungPlot(wertentuple: tuple, filename: str):
    maxwerten = wertentuple[0]
    maxzeiten = wertentuple[1]
    minwerten = wertentuple[2]
    minzeiten = wertentuple[3]


    fig1 = go.Figure()
    fig2 = go.Figure()
    fig1.add_scatter(x = maxzeiten, y = maxwerten, mode = 'markers', marker = dict(color = "#258300"), name = 'MaxWerten', customdata = np.full((len(maxzeiten), 1), filename)
                     , hovertemplate = ('Maxwert: %{y:.3f} Nm <br>'
                                        'Zeit: %{x:.2f} s <br>'
                                        'File: %{customdata[0]} <br>'))
    fig2.add_scatter(x = minzeiten, y = minwerten, mode = 'markers', marker = dict(color = "#830000"), name = 'MinWerten', customdata = np.full((len(maxzeiten), 1), filename),
                     hovertemplate = ('Minwert: %{y:.3f} Nm <br>'
                                      'Zeit: %{x:.2f} s <br>'
                                      'File: %{customdata[0]} <br>'))

    fig = go.Figure(fig1.data + fig2.data)

    fig.update_xaxes(gridcolor="#081B41", zerolinecolor = '#423903', autorange = True, title_text = 'Zeit(s)', title_font = dict(size = 16))
    fig.update_yaxes(gridcolor="#081B41", zerolinecolor = '#423903', autorange = True, title_text = 'Min/Max Moment (Nm)', title_font = dict(size = 16))

    return fig



class EMAJZusätzlicheDiagramme:
    def __init__(self, EMAJDatei : pd.DataFrame):
        self.EMAJDatei = EMAJDatei
        pass
    def Kuchendiagramm(self):
        status = (self.EMAJDatei['EDCFAktiv'].map({0: 'Inaktiv', 1: 'Aktiv'}).value_counts().rename_axis('Status').reset_index(name='Anzahl'))
        fig = px.pie(status, names='Status',values='Anzahl',title='EDCF Aktivität',color='Status', color_discrete_map={'Aktiv': "#3cedf3", 'Inaktiv': "#e6740b"})
        return fig

    def Heatmap(self):
        fig = px.density_heatmap(
            data_frame= self.EMAJDatei,
            x = np.full(len(self.EMAJDatei), 'Frei'),
            y = 'EDCFOffset',
            nbinsy = 2000,
            range_color = [0, 5000],
            labels={'Time': 'Frei', 'EDCFOffset': 'Trq Comf(Nm)', 'Anzahl': 'count'},
            color_continuous_scale = 'thermal'
            )
        fig.update_yaxes(range=[-5, 5])
        return fig

    def Bardiagramm(self, zeitdf: pd.DataFrame):
        zeitdf['Abweichung'] = zeitdf["ZuZeit"] - zeitdf["AnZeit"]
        fig = px.bar(
            zeitdf,
            x=zeitdf.index,
            y='Abweichung',
            custom_data=['AnZeit', 'ZuZeit'],
            labels={'x': 'Zahl der EMAJ Aktiv', 'Abweichung': 'Dauer'},
            color_discrete_sequence=["#FF5858"]
        )

        fig.update_traces(
            hovertemplate=(
                'Anzeit: %{customdata[0]:.2f} s<br>'
                'Zuzeit: %{customdata[1]:.2f} s<br>'
                'Dauer: %{y:.2f} s<extra></extra>'
            )
        )
        
        fig.update_xaxes(title_text = 'Zahl der EMAJ Aktiv', title_font = dict(size = 16))
        fig.update_yaxes(title_text = 'Dauer', title_font = dict(size = 16))

        return fig



def EDSLPlot(PlotDateiÜberASR, PlotDateiUnterASR, PlotDateiÜberBSR, PlotDateiUnterBSR, filename):
    fig1, fig2, fig3, fig4 = go.Figure(), go.Figure(), go.Figure(), go.Figure()

    fig1.add_scatter(x = PlotDateiÜberASR['Time'], y = PlotDateiÜberASR['MaxASRhinter'], customdata= np.stack([PlotDateiÜberASR['ASRCAN'], np.full(len(PlotDateiÜberASR['ASRCAN']),filename)], axis = 1), visible = True)
    fig1.add_scatter(x = PlotDateiÜberASR['Time'], y = PlotDateiÜberASR['MaxASRvorder'], customdata= np.stack([PlotDateiÜberASR['ASRCAN'], np.full(len(PlotDateiÜberASR['ASRCAN']),filename)], axis = 1), visible = False)
    
    fig2.add_scatter(x = PlotDateiUnterASR['Time'], y = PlotDateiUnterASR['MinASRhinter'], customdata= np.stack([PlotDateiUnterASR['ASRCAN'], np.full(len(PlotDateiUnterASR['ASRCAN']),filename)], axis = 1), visible = True)
    fig2.add_scatter(x = PlotDateiUnterASR['Time'], y = PlotDateiUnterASR['MinASRvorder'], customdata= np.stack([PlotDateiUnterASR['ASRCAN'], np.full(len(PlotDateiUnterASR['ASRCAN']),filename)], axis = 1), visible = False)
        
    fig3.add_scatter(x = PlotDateiÜberBSR['Time'], y = PlotDateiÜberBSR['MaxBSRhinter'], customdata= np.stack([PlotDateiÜberBSR['BSRCAN'], np.full(len(PlotDateiÜberBSR['BSRCAN']),filename)], axis = 1), visible = True)
    fig3.add_scatter(x = PlotDateiÜberBSR['Time'], y = PlotDateiÜberBSR['MaxBSRvorder'], customdata= np.stack([PlotDateiÜberBSR['BSRCAN'], np.full(len(PlotDateiÜberBSR['BSRCAN']),filename)], axis = 1), visible = False)
        
    fig4.add_scatter(x = PlotDateiUnterBSR['Time'], y = PlotDateiUnterBSR['MinBSRhinter'], customdata= np.stack([PlotDateiUnterBSR['BSRCAN'], np.full(len(PlotDateiUnterBSR['BSRCAN']),filename)], axis = 1), visible = True)
    fig4.add_scatter(x = PlotDateiUnterBSR['Time'], y = PlotDateiUnterBSR['MinBSRvorder'], customdata= np.stack([PlotDateiUnterBSR['BSRCAN'], np.full(len(PlotDateiUnterBSR['BSRCAN']),filename)], axis = 1), visible = False)
        
    
    fig1.update_traces(mode = 'markers', name = 'Überschwingung ASR', hovertemplate='Zeit: %{x}<br>''MaxWert: %{y}<br>''ASR: %{customdata[0]:.3f}<br>''name: %{customdata[1]}<br>''<extra></extra>', marker = dict(color="#FF002B", symbol = 'cross'))
    fig2.update_traces(mode = 'markers', name = 'Unterschwingung ASR', hovertemplate='Zeit: %{x}<br>''MinWert: %{y}<br>''ASR: %{customdata[0]:.3f}<br>''name: %{customdata[1]}<br>''<extra></extra>', marker = dict(color="#FFAE00", symbol = 'cross-open'))
    fig3.update_traces(mode = 'markers', name = 'Überschwingung BSR', hovertemplate='Zeit: %{x}<br>''MaxWert: %{y}<br>''BSR: %{customdata[0]:.3f}<br>''name: %{customdata[1]}<br>''<extra></extra>', marker = dict(color="#A10030", symbol = 'square'))
    fig4.update_traces(mode = 'markers', name = 'Unterschwingung BSR', hovertemplate='Zeit: %{x}<br>''MinWert: %{y}<br>''BSR: %{customdata[0]:.3f}<br>''name: %{customdata[1]}<br>''<extra></extra>', marker = dict(color="#A19E00", symbol = 'square-open'))


    return (fig1, fig2, fig3, fig4)
    

def EDSLPlotsAdd(EDSLPlots: list):
    überasr, unterasr, überbsr, unterbsr = (),(),(),()
    for plot in EDSLPlots:
        überasr = überasr + plot[0].data
        unterasr = unterasr + plot[1].data
        überbsr = überbsr + plot[2].data
        unterbsr = unterbsr + plot[3].data

    überasrfig = go.Figure(data = überasr)
    unterasrfig = go.Figure(data = unterasr)
    überbsrfig = go.Figure(data = überbsr)
    unterbsrfig = go.Figure(data = unterbsr)

    for fig in [überasrfig, unterasrfig, überbsrfig, unterbsrfig]:
        fig.update_xaxes(title_text = 'Zeit', title_font = dict(size = 16))
        fig.update_yaxes(title_text = 'Überschwingung/ Unterschwingung', title_font = dict(size = 16))

    return (überasrfig, unterasrfig, überbsrfig, unterbsrfig)