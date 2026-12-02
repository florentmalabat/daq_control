"""
DAQCOntrol 3000
GUI to plot in real time the data acquired by a NI acquisition card
authors : fmalabat/mcolombanososa
march 2024
version 3
"""


import numpy as np
import pyqtgraph as pg
import time
from PyQt5.QtWidgets import QApplication, QLayout, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QGroupBox, QTabWidget, QLineEdit, QComboBox
from PyQt5.QtCore import QTimer, QObject, pyqtSignal
from qtpy.QtGui import QPalette, QColor, QFont
import threading
import pickle
from queue import Queue
import os
from datetime import datetime
import nidaqmx
from nidaqmx.stream_readers import AnalogSingleChannelReader



title = "DAQControl 3003 (March 2024)"

## default values
sampling_rate = 100
buffer_size = 1000


def save_in_dict(name_of_variable, variable_to_save, file_name):
    allvalue = dict()
    for i in range(len(variable_to_save)):
        allvalue[name_of_variable[i]] = variable_to_save[i]

    now = datetime.now()
    folder_name = "./data/" + now.strftime('%Y-%m-%d') + "/"
    try :
        os.mkdir("./data")
    except FileExistsError:
        pass
    
    try :
        os.mkdir("./data/"+now.strftime('%Y-%m-%d'))
    except FileExistsError:
        pass

    name_temp = file_name;
    j =  1;
    while os.path.exists(os.path.join(folder_name, name_temp + '.dico')):
        name_temp = file_name + "-" + str(j)
        j = j+1
    print(name_temp)
    with open(folder_name+name_temp +".dico", 'wb') as fp:
        pickle.dump(allvalue, fp)
        print('\nDictionary saved successfully to file')


def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def save_data(name, data, name_data):
    #name : name of the file (no need for .txt)
    #data : data to save
    #name_data : name of the data to save (it will appear at the beginning of the list)
    
    now = datetime.now()
    folder_name = "./data/" + now.strftime('%Y-%m-%d')
    try :
        os.mkdir("./data")
    except FileExistsError:
        pass
    try :    
        os.mkdir(folder_name)
    except FileExistsError:
        pass
    name_temp = name;
    i =  1;
    while os.path.exists(os.path.join(folder_name, name_temp + '.txt')):
        name_temp = name + "-" + str(i)
        i = i+1

    with open(os.path.join(folder_name, name_temp + '.txt'), 'w') as f:
        for i in range(len(name_data)):
            # Écrit le nom de la liste en première ligne
            f.write(name_data[i] + ";")
        f.write("\n")

        for j in range(len(data[1])):
            for i in range(len(data)):
                f.write(str(data[i][j]) + ";")
            f.write("\n")
    print("Create text file at " + os.path.join(folder_name, name_temp + '.txt'))


class DAQ(threading.Thread):
    def __init__(self, ai_channel):
        self.ai_channel = ai_channel  # Nom de la voie d'entrée analogique
        self.ai_range = 10           # Plage de mesure de la voie d'entrée analogique
        self.refresh_time = 0.1 #secondes
        self.ai_sample_rate = 2000  # Fréquence d'échantillonnage
        self.stop_flag = threading.Event()
        self.number_sample = int(self.ai_sample_rate*self.refresh_time)
        #self.task = nidaqmx.Task()
        #self.init_nidaqmx()
        
    def init_nidaqmx(self):
        self.task = nidaqmx.Task()
        self.task.ai_channels.add_ai_voltage_chan(self.ai_channel, max_val=self.ai_range)
        
        #self.data_buffer = np.zeros(self.buffer_size)
        self.data_buffer = []
        self.buffer = np.zeros(self.number_sample)
        self.is_acquiring = False
        self.reader = AnalogSingleChannelReader(self.task.in_stream)
        self.task.timing.cfg_samp_clk_timing(self.ai_sample_rate)
        self.task.in_stream.read_all_avail_samp = True
        
    def change_channel(self, new_channel):
        if new_channel != self.ai_channel:
            self.close()
            self.ai_channel = new_channel
            print("Acquisition channel set to : " + self.ai_channel)
            self.init_nidaqmx()
            
    def change_rate_acquisition(self, rate):
        self.close()
        self.ai_sample_rate = rate;
        #self.buffer_size = int(self.ai_sample_rate*self.ai_time)         # Taille du buffer d'acquisition
        self.number_sample = int(self.ai_sample_rate*self.refresh_time)
        #print(self.number_sample)
        #self.task.ai_channels.add_ai_voltage_chan(self.ai_channel, max_val=self.ai_range)
        self.buffer = np.zeros(self.number_sample)
        try:
            self.task.timing.cfg_samp_clk_timing(self.ai_sample_rate)
        except nidaqmx.errors.DaqError:
            pass
        
        self.init_nidaqmx()
            
    def recharge(self):
        self.close()
        
        self.init_nidaqmx()
        
    def acquire_data(self, q_time, q_voltage):
        self.time_ref = time.perf_counter_ns()
        self.time_when_the_buffer_is_empty = 0.95*self.refresh_time*1e9
        self.time_start = 0
        self.time_stop = 0
        #remove all the data acquire when the daq was stopped
        i = 0
        #data = self.reader.read_many_sample(self.buffer, number_of_samples_per_channel=nidaqmx.constants.READ_ALL_AVAILABLE, timeout=10.0)
        #print(self.task.in_stream.readall())
        #self.init_nidaqmx()  
        #print(a)
##        while self.time_stop - self.time_start < self.time_when_the_buffer_is_empty:
##            self.time_start = time.perf_counter_ns()- self.time_ref
##            data = self.reader.read_many_sample(self.buffer, number_of_samples_per_channel=self.number_sample, timeout=10.0)
##            self.time_stop = time.perf_counter_ns()- self.time_ref
##            i = i + 1
##        print(i)
        self.time_ref = time.perf_counter_ns()
        b = 0.0
        while self.stop_flag.is_set() == False:
            self.time_start = time.perf_counter_ns()- self.time_ref
            data = self.reader.read_many_sample(self.buffer, number_of_samples_per_channel=self.number_sample, timeout=10.0)    
            self.time_stop = time.perf_counter_ns()- self.time_ref
            q_time.put(self.time_start)
            q_voltage.put(self.buffer)

                
        self.stop_flag.clear()

        

    def close(self):
        self.task.close()
    def stop(self):
        self.stop_flag.set()

class SignalCommunicate(QObject):
    # https://stackoverflow.com/a/45620056
    request_graph_update = pyqtSignal()

class PlotWidget(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
    
        self.timeStart = time.time()
        self.timeStop = self.timeStart
        self.timeStamp = []
        self.time_when_it_stops = 0
        pg.setConfigOption('background', 'w')
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setRange(xRange=[0, parent.daq.ai_range], yRange=[0, 0.2])
        self.plot_widget.setLabel('bottom', "Temps (s)")
        self.plot_widget.setLabel('left', "Tension (V)")
        self.plot_item = self.plot_widget.plot(pen=pg.mkPen(color=hex_to_rgb('#414F8A'), width=1))

        self.font= QFont()
        self.font.setPixelSize(20)
        self.plot_widget.getAxis("bottom").setTickFont(self.font)
        self.plot_widget.getAxis("left").setTickFont(self.font)

        self.time_range = 10

        self.n = 0
        self.event = threading.Event()
        self.autoscale_state = True
        self.is_acquiring = False
        self.autoscale_state = True
        self.plot_widget.enableAutoRange(axis='y')
        self.plot_widget.enableAutoRange(y=True)
        self.autoscale_state = True
        self.refresh_time = 0.1

        #acquisition variable
        self.q_time = Queue()
        self.q_voltage = Queue()            
        self.time = []
        self.voltage = []
        
        layout = QVBoxLayout()
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)
        self.time_when_it_stops = 0
        self.max_buffer = buffer_size
        self.stop_listener_flag = threading.Event()
        self.get_data = threading.Event()
        self.init_animation(parent)
        
        self.signalComm = SignalCommunicate()
        self.signalComm.request_graph_update.connect(self.update_plot)

        
    def init_animation(self, parent):
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_plot)
        #self.timer.setInterval(int(parent.daq.refresh_time))
        time_ref = time.time()
        
  
    def listener_stop(self):
        self.stop_listener_flag.set()
        
    def listener(self, parent):
        if len(self.time) > 0:  
                self.time_when_it_stops = self.time[-1]

        #get the data from the DAQ and save it in memory
        while self.stop_listener_flag.is_set() == False:

            volt_get = self.q_voltage.get()
            start_time_get = self.q_time.get()

            start_time = start_time_get*1e-9+self.time_when_it_stops
            stop_time = start_time + parent.daq.number_sample/parent.daq.ai_sample_rate
            time_stamp = np.linspace(start_time,stop_time, parent.daq.number_sample)

            self.voltage = np.append(self.voltage, volt_get)
            self.time = np.append(self.time, time_stamp)

            if len(self.voltage)>self.max_buffer:
                self.voltage = self.voltage[-1-self.max_buffer:-1]
                self.time =self.time[-1-self.max_buffer:-1]

        time.sleep(parent.daq.refresh_time)
        while self.q_voltage.empty() == False:
            self.q_voltage.get()
            self.q_time.get()
            time.sleep(parent.daq.refresh_time)

        self.stop_listener_flag.clear()
        

        
    def toggle_acquisition(self, parent):
        #start or stop the acquisition
        if not self.is_acquiring:
            #launching all the thread for data acquisition
            #parent.daq.init_nidaqmx()
            parent.daq.recharge()
            self.listener_thread = threading.Thread(target=self.listener, args = [parent])
            self.listener_thread.start()
            self.acquisition_thread = threading.Thread(target=parent.daq.acquire_data, args = [self.q_time, self.q_voltage])
            self.acquisition_thread.start()
            self.show_thread = threading.Thread(target=self.update_plot_loop)
            self.show_thread.start()
            
            #self.timer.start()
            self.is_acquiring = True
            time_ref = time.time()
            self.timeStart = time.time()
            
        else:
            self.is_acquiring = False
            self.get_data.clear()
            parent.daq.stop()
            self.listener_stop()
            #self.timer.stop()
            #self.acquisition_thread.join()
            #self.listener_thread.join()


    def clear_data(self):
        self.time_when_it_stops = 0
        self.time = []
        self.voltage = []
        self.update_plot()
        self.plot_item.setData(self.time,self.voltage)
        
    def update_plot_loop(self):
        while self.stop_listener_flag.is_set() == False:
            #self.update_plot()
            time.sleep(self.refresh_time)
            self.signalComm.request_graph_update.emit()     

    def update_plot(self):
        if len(self.time) == len(self.voltage) and len(self.time)>0:
            self.plot_item.setData(self.time,self.voltage)
            self.plot_widget.setRange(xRange=[self.time[-1] - self.time_range,  self.time[-1]])
            
    def change_time_range(self, time_range):
        self.time_range = time_range
        try :
            self.plot_widget.setRange(xRange=[self.time[-1] - self.time_range,  self.time[-1]])
        except IndexError : pass;
        
    def autoscale(self):
        self.plot_widget.enableAutoRange(axis='y')
        self.plot_widget.setAutoVisible(y=True)

    def close(self):
        self.timer.stop()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle(title)
        self.daq = DAQ("Dev1/ai0");
        self.daq.init_nidaqmx()
        button_layout = QVBoxLayout()


## DAQ GroupBox ##
        daq_groupbox = QGroupBox("DAQ", self)
    
        daq_layout = QVBoxLayout()
        button_layout.setSizeConstraint(QLayout.SetFixedSize)
        button_layout.maximumSize = 1
        daq_layout.setSizeConstraint(QLayout.SetFixedSize)
        daq_layout.maximumSize = 1        

        button_layout.addStretch()
        ##line 01 : Select the channel
        self.list_channel = []
        for i in range(0, 15):
            a = "Dev1/ai" + str(i)
            self.list_channel.append(a)
        daq_layout_line01 = QHBoxLayout()
        self.channel_line = QLabel("Channel : \t", self)
        self.channel_box = QComboBox(self)
        self.channel_box.addItems(self.list_channel)
        daq_layout_line01.addWidget(self.channel_line)
        daq_layout_line01.addWidget(self.channel_box)
        daq_layout.addLayout(daq_layout_line01)
        
        ##line 0 : time range
        daq_layout_line0 = QHBoxLayout()
        self.start_button = QPushButton("Start", self)
        self.autoscale_button = QPushButton("Autoscale", self)
        self.clear_button = QPushButton("Clear Data", self)
        daq_layout_line0.addWidget(self.start_button)
        daq_layout_line0.addWidget(self.autoscale_button)
        daq_layout_line0.addWidget(self.clear_button)
        daq_layout.addLayout(daq_layout_line0)
        
        ##line 1 : time range
        daq_layout_line1 = QHBoxLayout()
        self.time_label = QLabel(self)
        self.time_label.setText("Time range (s) : \t\t")
        daq_layout_line1.addWidget(self.time_label)
        self.time_range = QLineEdit(self)
        self.time_range.setText("5")
        daq_layout_line1.addWidget(self.time_range)
        daq_layout.addLayout(daq_layout_line1)

        ##line 2 : acquisition rate
        daq_layout_line2 = QHBoxLayout()
        self.rate_label = QLabel(self)
        self.rate_label.setText("Rate acquisition (Hz) : \t")
        daq_layout_line2.addWidget(self.rate_label)
        self.rate_line = QLineEdit(self)
        self.rate_line.setText(str(sampling_rate))
        daq_layout_line2.addWidget(self.rate_line)
        daq_layout.addLayout(daq_layout_line2)

        ##line 2.1 : acquisition rate
        daq_layout_line21 = QHBoxLayout()
        self.buffer_label = QLabel(self)
        self.buffer_label.setText("Buffer size : \t\t")
        daq_layout_line21.addWidget(self.buffer_label)
        self.buffer_line = QLineEdit(self)
        self.buffer_line.setText(str(buffer_size))
        daq_layout_line21.addWidget(self.buffer_line)
        daq_layout.addLayout(daq_layout_line21)

        daq_groupbox.setLayout(daq_layout)

        button_layout.addWidget(daq_groupbox)
        
        daq_layout_line22 = QHBoxLayout()
        self.save_label = QLabel(self)
        self.save_label.setText("Save data in a file in ./data/YYYY-MM-DD/ :")
        daq_layout_line22.addWidget(self.save_label)
        button_layout.addLayout(daq_layout_line22)


        ##line 3 : save button
        daq_layout_line3 = QHBoxLayout()
        self.dataname_line = QLineEdit(self)
        self.dataname_line.setText("data")
        self.save_button = QPushButton("Save", self)
        daq_layout_line3.addWidget(self.dataname_line)
        daq_layout_line3.addWidget(self.save_button)

        button_layout.addLayout(daq_layout_line3)

        daq_layout_line22.setSizeConstraint(QLayout.SetMaximumSize)
        button_layout.setSizeConstraint(QLayout.SetMaximumSize)
        self.save_button.setMaximumSize(100,200)
        self.dataname_line.setMaximumSize(200,200)
        
        ##
        self.plot_widget = PlotWidget(self)
        

        self.label = QLabel('')
        palette = QPalette()
        palette.setColor(QPalette.WindowText, QColor('green'))
        self.label.setPalette(palette)
        self.statusBar().addWidget(self.label)

        main_layout = QHBoxLayout()
        main_layout.addLayout(button_layout)
        main_layout.addWidget(self.plot_widget)


        central_widget = QWidget(self)
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        #function connection
        self.start_button.clicked.connect(self.click_start_button)
        self.time_range.editingFinished.connect(self.edit_time_range)
        self.rate_line.editingFinished.connect(self.edit_rate_acquisition)
        self.autoscale_button.clicked.connect(self.click_autoscale_button)
        self.save_button.clicked.connect(self.save_data)
        self.buffer_line.editingFinished.connect(self.edit_max_buffer)
        self.channel_box.activated.connect(self.change_channel)
        self.clear_button.clicked.connect(self.plot_widget.clear_data)
        self.edit_time_range()
        self.edit_rate_acquisition()

        self.event = threading.Event()

        self.is_acquiring = False

    def change_channel(self):
        self.daq.change_channel(self.channel_box.currentText())

    def save_data(self):
        save_in_dict(["time_s", "voltage_v"], [self.plot_widget.time, self.plot_widget.voltage], self.dataname_line.text())
                  
    def click_start_button(self):
        QTimer.singleShot(1, lambda: self.toggle_button())
        self.plot_widget.toggle_acquisition(self)
        
        #set a tiny pause for avoiding crashing when the user is clicking a lot on the interface
        QTimer.singleShot(100, lambda: self.enable_button())

        
    def toggle_button(self):
        self.start_button.setEnabled(False)
        if self.is_acquiring == False:
            self.start_button.setText("Stop")
            self.label.setText('Acquisition...')
            self.is_acquiring = True
            self.rate_line.setEnabled(False)
            self.channel_box.setEnabled(False)
            self.clear_button.setEnabled(False)
        else:
            self.start_button.setText("Start")
            self.is_acquiring = False
            self.label.setText('')
            self.rate_line.setEnabled(True)
            self.channel_box.setEnabled(True)
            self.clear_button.setEnabled(True)
        
    def enable_button(self):
        self.start_button.setEnabled(True)
    
    def click_autoscale_button(self):
        self.plot_widget.autoscale()
        
    def edit_time_range(self):
        self.plot_widget.change_time_range(float(self.time_range.text()))

    def edit_rate_acquisition(self):
        self.daq.change_rate_acquisition(float(self.rate_line.text()))

    def edit_max_buffer(self):
        self.plot_widget.max_buffer = int(self.buffer_line.text())

    def closeEvent(self, event):
        self.plot_widget.close()
        self.daq.close()
        self.deleteLater()    
        
if __name__ == '__main__':
    app = QApplication([])
    window = MainWindow()
    window.resize(1200,700);
    window.show()


    app.exec_()
