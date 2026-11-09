#!/home/sallejaune/loaenv/bin/python
# -*- coding: utf-8 -*-
# last modified 08/01/2026
# Transformé pour ZMQ DEALER - Compatible avec serveur ROUTER-DEALER

from PyQt6.QtWidgets import QApplication
from PyQt6.QtWidgets import QWidget
from PyQt6.QtWidgets import QVBoxLayout, QPushButton, QTreeWidget, QTreeWidgetItem
from PyQt6.QtWidgets import QLabel, QSizePolicy, QTreeWidgetItemIterator
from PyQt6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QComboBox, QHBoxLayout,
                             QDialogButtonBox, QGridLayout, QMenu, QMessageBox, QSpinBox,
                             QFileDialog)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt, QTimer
import qdarkstyle
import sys
import ast
import time
import os
import pathlib
# Masque l'avertissement Wayland sans conséquence à la fermeture des dialogues avec champ texte
# (doit être défini avant la création du QApplication)
os.environ.setdefault('QT_LOGGING_RULES', 'qt.qpa.wayland.textinput=false')
from oneMotorGui import ONEMOTORGUI
from PyQt6 import QtCore
import tirSalleJaune as tirSJ
from laserConfigWidget import LaserConfigWidget
import __init__
# Import ZMQ
import zmq
import threading
import json
import pprint
import stat
from datetime import datetime

# Widgets spéciaux (2 et 3 moteurs)
try:
    from TiltGui import TILTMOTORGUI
except ImportError:
    print("⚠️ TiltGui non disponible")
    TILTMOTORGUI = None
try:
    from threeMotorGui import THREEMOTORGUI
except ImportError:
    print("⚠️ threeMotorGui non disponible")
    THREEMOTORGUI = None

# Noms des axes selon le nombre de moteurs du widget
AXES_NAMES = {1: ['Motor'], 2: ['Lat', 'Vert'], 3: ['Lat', 'Vert', 'Foc']}
NB_COLUMNS_CUSTOM = 3  # nombre de colonnes de la grille des boutons ajoutés
MAX_MOTOR_NUMBER = 14  # numéro de moteur max dans le dialogue Add widget
SAVE_AS_MARKER = '# MainTrees-SaveAs'  # marque les .py générés par "Save as"

# Définis par un .py généré par "Save as" avant de créer la fenêtre :
# les boutons viennent alors de ce fichier et y sont réenregistrés
CUSTOM_PY_FILE = None
CUSTOM_BUTTONS = None


class ZMQClient:
    """
    Client ZMQ DEALER pour communiquer avec le serveur ROUTER
    Remplace les sockets TCP
    Doit pourvoir etre remplace par la class zmq_client-RSAI ? 
    """
    
    def __init__(self, server_address="tcp://localhost:5555"):
        self.server_address = server_address
        self.context = zmq.Context()
        self.socket = None
        self.isconnected = False
        self.server_available = False
        self.mut = threading.Lock()
        
        # Configuration reconnexion
        self.reconnect_interval = 5
        self.heartbeat_interval = 15
        self.monitor_enabled = True
        
        # Démarrer la connexion
        self._connect()
        
        # Démarrer le thread de monitoring
        self.monitor_thread = threading.Thread(target=self._monitor_connection, daemon=True)
        self.monitor_thread.start()
    
    def _connect(self):
        """Établit la connexion ZMQ DEALER"""
        try:
            if self.socket:
                self.socket.close()
            
            self.socket = self.context.socket(zmq.DEALER)
            self.socket.setsockopt(zmq.RCVTIMEO, 5000)  # 5s timeout
            self.socket.setsockopt(zmq.SNDTIMEO, 5000)
            self.socket.setsockopt(zmq.LINGER, 1000)
            self.socket.setsockopt(zmq.SNDHWM, 100)
            self.socket.setsockopt(zmq.RCVHWM, 100)
            
            # Identité unique
            identity = f"MAINMOTOR_{time.time()}".encode('utf-8')
            self.socket.setsockopt(zmq.IDENTITY, identity)
            
            self.socket.connect(self.server_address)

                # ⭐ AJOUTEZ CECI : Vider le buffer au démarrage
            self.socket.setsockopt(zmq.LINGER, 0)
            self.socket.setsockopt(zmq.RCVTIMEO, 1000)  # Timeout 1 seconde
    
            # Vider les messages résiduels éventuels
            try:
                while True:
                    self.socket.recv(zmq.NOBLOCK)
                    print("🧹 Message résiduel vidé")
            except zmq.Again:
                print("✅ Buffer vidé, socket prêt")
    
            # Remettre le timeout normal
            self.socket.setsockopt(zmq.RCVTIMEO, 5000)

            self.isconnected = True
            self.server_available = True
            print(f"✅ Client ZMQ connecté à {self.server_address}")
            time.sleep(0.5)  # Attendre un peu
        except Exception as e:
            self.isconnected = False
            self.server_available = False
            print(f"❌ Erreur de connexion ZMQ: {e}")
    
    def _monitor_connection(self):
        """Thread de monitoring avec heartbeat et reconnexion"""
        print("🔍 Thread de monitoring ZMQ démarré")
        
        while self.monitor_enabled:
            try:
                time.sleep(self.heartbeat_interval)
                
                if not self.isconnected or not self.server_available:
                    print("🔄 Tentative de reconnexion ZMQ...")
                    self._connect()
                    time.sleep(self.reconnect_interval)
                    continue
                
                # Envoyer heartbeat
                if self.isconnected:
                    try:
                        with self.mut:
                            self.socket.send_string('', zmq.SNDMORE | zmq.DONTWAIT)
                            self.socket.send_string('ping', zmq.DONTWAIT)
                            
                            if self.socket.poll(1000):
                                self.socket.recv()
                                response = self.socket.recv_string()
                                self.server_available = (response.strip() == 'pong')
                            else:
                                self.server_available = False
                                self.isconnected = False
                    except Exception as e:
                        print(f"❌ Erreur heartbeat: {e}")
                        self.server_available = False
                        self.isconnected = False
                        
            except Exception as e:
                print(f"❌ Erreur monitoring: {e}")
        
        print("🛑 Thread de monitoring arrêté")
    
    def sendMessage(self, message):
        """
        Envoie un message via ZMQ DEALER
        Compatible avec l'ancienne API TCP
        """
        if not self.server_available:
            print("⚠️ Serveur non disponible")
            return "error: server not available"
        
        with self.mut:
            try:
                # DEALER envoie: [frame vide, message]
                self.socket.send(b'', zmq.SNDMORE)
                self.socket.send_string(message)
                
                # Recevoir : frame vide + réponse
                empty = self.socket.recv()
                retour_brut = self.socket.recv_string()
            
                # Nettoyer la réponse
                response = retour_brut.strip()
            
                self.isconnected = True
                self.server_available = True
                return response
                
            except zmq.Again:
                print("⏱️ Timeout communication")
                self.isconnected = False
                self.server_available = False
                return "error: timeout"
                
            except Exception as e:
                print(f"❌ Erreur communication: {e}")
                self.isconnected = False
                self.server_available = False
                return f"error: {e}"
    
    def close(self):
        """Ferme la connexion ZMQ"""
        self.monitor_enabled = False
        time.sleep(0.5)
        
        if self.socket:
            self.socket.close()
        self.context.term()
        self.isconnected = False
        print("🔒 Connexion ZMQ fermée")


class AddWidgetDialog(QDialog):
    """
    Dialogue pour créer un bouton spécial : nom, nombre de moteurs (1, 2 ou 3)
    et choix adresse IP / numéro de moteur pour chaque axe
    """

    def __init__(self, motorsByIp, parent=None, config=None, rackNames=None):
        # motorsByIp : {ip: {numMoteur: nomMoteur}}
        # rackNames : {ip: nomRack} affiché entre parenthèses à côté de l'IP
        # config : {'name', 'motors'} d'un bouton existant pour le modifier
        super().__init__(parent)
        self.setWindowTitle('Edit widget' if config else 'Add widget')
        self.motorsByIp = motorsByIp
        self.rackNames = rackNames or {}
        self.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))

        self.form = QFormLayout()
        self.nameEdit = QLineEdit()
        self.nameEdit.setPlaceholderText('nom du bouton')
        self.form.addRow('Nom :', self.nameEdit)

        self.nbMotBox = QComboBox()
        self.nbMotBox.addItems(['1', '2', '3'])
        self.form.addRow('Nb moteurs :', self.nbMotBox)

        # Une ligne (IP + numéro moteur + nom) par axe, on cache celles non utilisées
        self.axisRows = []
        for axe in AXES_NAMES[3]:
            ipBox = QComboBox()
            ipBox.setEditable(True)  # IP saisissable à la main
            for ip in self.motorsByIp:
                ipBox.addItem(self.ipText(ip), str(ip))
            ipBox.setMinimumWidth(160)
            numBox = QSpinBox()
            numBox.setRange(1, MAX_MOTOR_NUMBER)
            nameLabel = QLabel()
            nameLabel.setMinimumWidth(120)
            ipBox.currentTextChanged.connect(
                lambda _, i=ipBox, n=numBox, l=nameLabel: self.updateName(i, n, l))
            numBox.valueChanged.connect(
                lambda _, i=ipBox, n=numBox, l=nameLabel: self.updateName(i, n, l))
            self.updateName(ipBox, numBox, nameLabel)
            hbox = QHBoxLayout()
            hbox.addWidget(ipBox)
            hbox.addWidget(QLabel('N°'))
            hbox.addWidget(numBox)
            hbox.addWidget(nameLabel)
            label = QLabel(axe + ' :')
            self.form.addRow(label, hbox)
            self.axisRows.append((label, hbox, ipBox, numBox))

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)

        vbox = QVBoxLayout()
        vbox.addLayout(self.form)
        vbox.addWidget(buttons)
        self.setLayout(vbox)

        self.nbMotBox.currentTextChanged.connect(self.updateAxes)
        if config:
            self.setConfig(config)
        self.updateAxes()

    def setConfig(self, config):
        """Pré-remplit le dialogue avec la config d'un bouton existant"""
        self.nameEdit.setText(config['name'])
        self.nbMotBox.setCurrentText(str(len(config['motors'])))
        for (_, _, ipBox, numBox), (ip, num) in zip(self.axisRows, config['motors']):
            index = ipBox.findData(str(ip))
            if index >= 0:
                ipBox.setCurrentIndex(index)
            else:
                ipBox.setEditText(str(ip))
            try:
                numBox.setValue(int(num))
            except (TypeError, ValueError):
                pass

    def ipText(self, ip):
        """Texte affiché : 'ip (nomRack)'"""
        rack = self.rackNames.get(str(ip))
        return f'{ip} ({rack})' if rack else str(ip)

    @staticmethod
    def ipOf(ipBox):
        """IP seule, sans le nom du rack entre parenthèses"""
        return ipBox.currentText().split('(')[0].strip()

    def updateName(self, ipBox, numBox, nameLabel):
        """Affiche le nom du moteur si l'IP / numéro est connu"""
        motors = self.motorsByIp.get(self.ipOf(ipBox))
        if motors is None:
            nameLabel.setText('(IP inconnue)')
        else:
            nameLabel.setText(motors.get(numBox.value(), '(pas de moteur)'))

    def updateAxes(self):
        nb = int(self.nbMotBox.currentText())
        for i, (label, hbox, ipBox, numBox) in enumerate(self.axisRows):
            visible = i < nb
            label.setVisible(visible)
            for j in range(hbox.count()):
                hbox.itemAt(j).widget().setVisible(visible)
            if visible:
                label.setText(AXES_NAMES[nb][i] + ' :')
        self.adjustSize()

    def validate(self):
        if not self.nameEdit.text().strip():
            QMessageBox.warning(self, 'Add widget', 'Donner un nom au bouton')
            return
        nb = int(self.nbMotBox.currentText())
        if any(not self.ipOf(ipBox) for _, _, ipBox, _ in self.axisRows[:nb]):
            QMessageBox.warning(self, 'Add widget', 'Adresse IP manquante')
            return
        self.accept()

    def getConfig(self):
        """Retourne {'name', 'motors': [[ip, numMoteur], ...]}"""
        nb = int(self.nbMotBox.currentText())
        motors = [[self.ipOf(ipBox), numBox.value()]
                  for _, _, ipBox, numBox in self.axisRows[:nb]]
        return {'name': self.nameEdit.text().strip(), 'motors': motors}

class MAINMOTOR(QWidget):
    """
    Widget tree avec IP adress et moteurs
    Version ZMQ - Compatible avec serveur ROUTER-DEALER
    """
    
    def __init__(self, chamber=None, parent=None, racks=None):
        # racks : liste de noms exacts de racks, remplace le filtre par chamber
        super(MAINMOTOR, self).__init__(parent)
        self.isWinOpen = False
        self.parent = parent
        p = pathlib.Path(__file__)
        sepa = os.sep
        self.icon = str(p.parent) + sepa + 'icons' + sepa
        self.isWinOpen = False
        self.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))
        self.setWindowIcon(QIcon(self.icon + 'LOA.png'))
        
        # Lire la configuration du serveur
        p = pathlib.Path(__file__).parent
        sepa = os.sep
        fileconf = str(p) + sepa + "confServer.ini"
        confServer = QtCore.QSettings(fileconf, QtCore.QSettings.Format.IniFormat)
        
        # Configuration ZMQ
        server_host = str(confServer.value('MAIN/server_host', 'localhost'))
        server_port = str(confServer.value('MAIN/serverPort', '5555'))
        self.server_address = f"tcp://{server_host}:{server_port}"
        
        print(f"🔧 Connexion au serveur ZMQ: {self.server_address}")
        
        # Créer le client ZMQ
        self.zmqClient = ZMQClient(self.server_address)
        self.isconnected = self.zmqClient.isconnected
        
        self.chamber = chamber
        self.racks = racks

        # Fichier de sauvegarde des boutons ajoutés par "Add widget"
        self.confCustom = QtCore.QSettings(str(p) + sepa + "confCustomWidgets.ini",
                                           QtCore.QSettings.Format.IniFormat)
        self.customKey = 'custom/' + (str(chamber) if chamber else 'all')
        self.customPyFile = CUSTOM_PY_FILE  # .py "Save as" ouvert, None : confCustomWidgets.ini
        self.customConfigs = []   # liste des configs {'name', 'motors'}
        self.customButtons = []   # QPushButton correspondants
        self.customWidgets = {}   # nom -> widget créé (création au premier clic)
        self.widdgetTir = tirSJ.SalleJauneConnect()
        self.widgetLaser = LaserConfigWidget()

        # Timer pour vérifier la connexion
        self.connectionTimer = QTimer()
        self.connectionTimer.timeout.connect(self.checkConnection)
        self.connectionTimer.start(2000)  # Vérifier toutes les 2s
        
        # Attendre la connexion
        if self.waitForConnection(timeout=10):
            self.aff()
        else:
            print("⚠️ Impossible de se connecter au serveur")
            QLabel("⚠️ Serveur non disponible", self)

    def waitForConnection(self, timeout=10):
        """Attend que la connexion soit établie"""
        start_time = time.time()
        print("⏳ Attente de connexion au serveur ZMQ...")

        while time.time() - start_time < timeout:
            if self.zmqClient.isconnected and self.zmqClient.server_available:
                print("✅ Connexion établie !")
                return True
            time.sleep(0.5)
            QApplication.processEvents()  # Garder l'UI responsive

        print(f"⏱️ Timeout: connexion impossible après {timeout}s")
        return False

    def checkConnection(self):
        """Vérifie périodiquement l'état de la connexion"""
        self.isconnected = self.zmqClient.isconnected and self.zmqClient.server_available

        # Mettre à jour l'UI si nécessaire
        if not self.isconnected:
            title = 'Client RSAI (Déconnecté)'
        elif self.chamber:
            title = f'Client RSAI {self.chamber}'
        else:
            title = 'Client RSAI'
        if getattr(self, 'customPyFile', None):
            title += ' - ' + os.path.basename(self.customPyFile)
        self.setWindowTitle(title)
    
    def sendCommand(self, command):
        """
        Envoie une commande au serveur ZMQ
        Wrapper pour compatibilité avec l'ancien code
        """
        try:
            response = self.zmqClient.sendMessage(command)
            return response
        except Exception as e:
            print(f"❌ Erreur commande: {e}")
            return f"error: {e}"

    def aff(self):
        # Récupérer la liste des racks
        cmdsend = "listRack"
        response = self.sendCommand(cmdsend)
        try:
            self.listRack = ast.literal_eval(response)
        except Exception as e:
            print(f"❌ Erreur parsing listRack: {response, e}")
            self.listRack = []
            return
        #  print(f'list rack{self.listRack}')
        self.motItem = []
        self.rackName = []
        self.motorCreatedId = []
        self.motorCreated = []
        
        # Récupérer les noms des racks
        for IP in self.listRack:
            cmd = 'nomRack'
            cmdsend = f"{IP}, 1, {cmd}"
            response = self.sendCommand(cmdsend)
            nameRack = response if response else "Unknown"  # nom complet : "Dana 1" contient un espace
            self.rackName.append(nameRack)

        #print(f'liste rack name {self.rackName}')
        self.rack = dict(zip(self.rackName, self.listRack))
        self.listMotorName = []
        self.listMotButton = list()
        irack = 0
        self.dic_moteurs = {}
        self.nbMotRack = ast.literal_eval(self.sendCommand('nbMotRack'))
        print(f'nb de moteurs par rack: {self.nbMotRack}')

        # Récupérer les noms des moteurs
        for IP in self.listRack:
            dict_name = "self.dictMotor" + "_" + str(IP)
            num = list(range(1, self.nbMotRack[irack]+1))
            listMot = []

            for i in range(0, self.nbMotRack[irack]):
                cmd = 'name'
                cmdsend = f"{IP}, {i+1}, {cmd}"
                response = self.sendCommand(cmdsend)
                name = response.split()[0] if response else f"Motor_{i+1}"
                self.listMotorName.append(name)
                listMot.append(name)
            irack += 1
            self.dic_moteurs[dict_name] = dict(zip(listMot, num))
            self.dic_moteurs[dict_name]['ip'] = str(IP)

        # Filtrer par chambre si nécessaire
        self.rackNameFilter = []
        self.listMotorNameFilter = []

        if self.chamber is not None:
            for name in self.rackName:
                if self.isRackSelected(name):
                    self.rackNameFilter.append(name)

            self.rackIPFilter = []
            for key in self.rack.keys():
                if self.isRackSelected(key):
                    self.rackIPFilter.append(self.rack[key])

            for IP in self.rackIPFilter:
                for i in range(0, 14): #self.nbMotRack[irack]
                    cmd = 'name'
                    cmdsend = f"{IP}, {i+1}, {cmd}"
                    response = self.sendCommand(cmdsend)
                    name = response.split()[0] if response else f"Motor_{i+1}"
                    self.listMotorNameFilter.append(name)

        self.SETUP()
        #self.EXPAND()

    def isRackSelected(self, name):
        if self.racks is not None:
            return name in self.racks
        return self.chamber in name.lower()

    def SETUP(self):
        vbox1 = QVBoxLayout()

        vbox1.addWidget(self.widdgetTir)
        vbox1.addWidget(self.widgetLaser)

        # Label avec statut de connexion
        self.connectionLabel = QLabel()
        self.updateConnectionLabel()
        vbox1.addWidget(self.connectionLabel)

        chamberName = QLabel()
        chamberName.setText('Motors Control : %s' % self.chamber)
        chamberName.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox1.addWidget(chamberName)

        # Boutons spéciaux ajoutés par l'utilisateur
        self.addWidgetBut = QPushButton('➕ Add widget')
        self.addWidgetBut.setToolTip('Ajouter un bouton 1, 2 (tilt) ou 3 moteurs\n'
                                     'clic droit sur un bouton ajouté pour le supprimer')
        self.addWidgetBut.clicked.connect(self.addCustomWidget)

        # "Save as" : enregistre l'interface dans un .py qui la rouvre
        self.saveAsBut = QPushButton('💾 Save as')
        self.saveAsBut.setToolTip("Enregistrer l'interface dans un fichier .py\n"
                                  "(lancer ce fichier pour la rouvrir)")
        self.saveAsBut.clicked.connect(self.saveAsPy)
        hboxCustom = QHBoxLayout()
        hboxCustom.addWidget(self.addWidgetBut)
        hboxCustom.addWidget(self.saveAsBut)
        vbox1.addLayout(hboxCustom)
        self.customGrid = QGridLayout()
        vbox1.addLayout(self.customGrid)
        self.loadCustomWidgets()

        for w in (
            self.widdgetTir,
            self.widgetLaser,
            self.connectionLabel,
            chamberName,
        ):
            w.setSizePolicy(
                QSizePolicy.Policy.Preferred,
                QSizePolicy.Policy.Fixed
                )

        self.tree = QTreeWidget()
        self.tree.header().hide()
        # Configuration pour permettre l'expansion automatique
        self.tree.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        #self.tree.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        z = 0

        if self.chamber is not None:
            self.setWindowTitle('Client RSAI ' + self.chamber)
            for i in range(0, len(self.rackNameFilter)):
                rackTree = QTreeWidgetItem(self.tree, [self.rackNameFilter[i]])
                for j in range(0, 14): # faire quelque chose pour savoir le nombre d'axe du rack 
                    self.motItem.append(QTreeWidgetItem(rackTree, [self.listMotorNameFilter[z], '']))
                    z += 1
        else:
            self.setWindowTitle('Client RSAI')
            for i in range(0, len(self.listRack)):
                rackTree = QTreeWidgetItem(self.tree, [self.rackName[i]])
                #z=0
                print(self.listMotorName)
                for j in range(0, self.nbMotRack[i]):
                    self.motItem.append(QTreeWidgetItem(rackTree, [self.listMotorName[z], '']))
                    z += 1

        vbox2 = QVBoxLayout()
        vbox2.addWidget(self.tree)
        vbox2.setContentsMargins(0, 0, 0, 0)
        vbox2.setSpacing(0)
        vbox = QVBoxLayout()
        vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        vbox.addLayout(vbox1)
        vbox.addLayout(vbox2)
        self.setLayout(vbox)

        self.tree.itemClicked.connect(self.actionPush)
        self.tree.itemExpanded.connect(self.EXPAND)
        self.tree.itemCollapsed.connect(self.COLLAPS)

        # Ajuster la taille initiale
        self.adjustSize()
    
        # Définir une taille minimale et maximale raisonnable
        self.setMinimumWidth(400)
        self.setMaximumHeight(800)
        # Appeler EXPAND pour ajuster correctement
        #self.EXPAND()

        # Timer pour mettre à jour le label de connexion
        self.labelTimer = QTimer()
        self.labelTimer.timeout.connect(self.updateConnectionLabel)
        self.labelTimer.start(1000)

    def updateConnectionLabel(self):
        """Met à jour le label de statut de connexion"""
        if self.zmqClient.server_available:
            self.connectionLabel.setText(f"✅ Connecté au serveur ZMQ : {self.server_address}")
            self.connectionLabel.setStyleSheet("color: green; font-weight: bold; font-size: 8pt;")
        else:
            self.connectionLabel.setText("⚠️ Serveur non disponible - Reconnexion en cours...")
            self.connectionLabel.setStyleSheet("color: orange; font-weight: bold; font-size: 8pt;")

    def actionPush(self, item: QTreeWidgetItem, colum: int):
        if item.parent():
            rackname = item.parent().text(0)
            motorname = item.text(0)
            ip = self.rack[rackname]
            numMot = self.dic_moteurs["self.dictMotor" + "_" + str(ip)][item.text(0)]
            motorID = str(ip) + 'M' + str(numMot)

            if motorID in self.motorCreatedId:
                index = self.motorCreatedId.index(motorID)
                self.open_widget(self.motorCreated[index])
            else:
                # Créer un widget moteur avec ZMQ
                self.motorWidget = ONEMOTORGUI(ip, numMot)
                time.sleep(0.1)
                self.open_widget(self.motorWidget)
                self.motorCreatedId.append(motorID)
                self.motorCreated.append(self.motorWidget)

    def motorsByIp(self):
        """{ip: {numMoteur: nomMoteur}} pour les racks affichés dans l'arbre"""
        racks = self.rackNameFilter if self.chamber is not None else self.rackName
        result = {}
        for rackName in racks:
            ip = str(self.rack[rackName])
            dic = self.dic_moteurs.get("self.dictMotor_" + ip, {})
            result[ip] = {num: name for name, num in dic.items() if name != 'ip'}
        return result

    def ipRackNames(self):
        """{ip: nomRack} pour afficher le rack à côté de l'IP"""
        return {str(ip): rackName for rackName, ip in self.rack.items()}

    def addCustomWidget(self):
        """Ouvre le dialogue de création d'un bouton spécial"""
        dialog = AddWidgetDialog(self.motorsByIp(), self, rackNames=self.ipRackNames())
        if not dialog.exec():
            return
        config = dialog.getConfig()
        if self.nameExists(config['name']):
            return
        self.customConfigs.append(config)
        self.addCustomButton(config)
        self.saveCustomWidgets()

    def nameExists(self, name, exclude=None):
        """Vrai (avec message) si un autre bouton porte déjà ce nom"""
        if any(c['name'] == name for c in self.customConfigs if c is not exclude):
            QMessageBox.warning(self, 'Add widget', f"Le bouton {name} existe déjà")
            return True
        return False

    def setCustomButtonText(self, but, config):
        but.setText(config['name'])
        but.setToolTip('\n'.join(f'{axe} : {ip} moteur {num}' for axe, (ip, num) in
                                 zip(AXES_NAMES[len(config['motors'])], config['motors'])))

    def addCustomButton(self, config):
        but = QPushButton()
        but.setMinimumHeight(40)
        self.setCustomButtonText(but, config)
        but.clicked.connect(lambda _, c=config: self.openCustomWidget(c))
        but.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        but.customContextMenuRequested.connect(
            lambda pos, c=config, b=but: self.customMenu(c, b, pos))
        n = len(self.customButtons)
        self.customGrid.addWidget(but, n // NB_COLUMNS_CUSTOM, n % NB_COLUMNS_CUSTOM)
        self.customButtons.append(but)
    def customMenu(self, config, but, pos):
        menu = QMenu(self)
        editAction = menu.addAction('Modifier ' + config['name'])
        delAction = menu.addAction('Supprimer ' + config['name'])
        action = menu.exec(but.mapToGlobal(pos))
        if action == editAction:
            self.editCustomWidget(config, but)
        elif action == delAction:
            self.removeCustomWidget(config)

    def editCustomWidget(self, config, but):
        """Modifie le nom et / ou les moteurs d'un bouton ajouté"""
        dialog = AddWidgetDialog(self.motorsByIp(), self, config=config,
                                 rackNames=self.ipRackNames())
        if not dialog.exec():
            return
        newConfig = dialog.getConfig()
        if self.nameExists(newConfig['name'], exclude=config):
            return
        # Fermer l'ancien widget : il sera recréé avec les nouveaux moteurs au prochain clic
        widget = self.customWidgets.pop(config['name'], None)
        if widget is not None:
            widget.close()
        # Modifier le dict en place : les lambdas du bouton gardent la même référence
        config.clear()
        config.update(newConfig)
        self.setCustomButtonText(but, config)
        self.saveCustomWidgets()

    def removeCustomWidget(self, config):
        index = self.customConfigs.index(config)
        self.customConfigs.pop(index)
        but = self.customButtons.pop(index)
        self.customGrid.removeWidget(but)
        but.deleteLater()
        widget = self.customWidgets.pop(config['name'], None)
        if widget is not None:
            widget.close()
        # Replacer les boutons restants dans la grille
        for n, b in enumerate(self.customButtons):
            self.customGrid.addWidget(b, n // NB_COLUMNS_CUSTOM, n % NB_COLUMNS_CUSTOM)
        self.saveCustomWidgets()

    def openCustomWidget(self, config):
        """Crée (au premier clic) puis ouvre le widget 1, 2 ou 3 moteurs"""
        name = config['name']
        if name not in self.customWidgets:
            try:
                motors = [(str(ip), int(num)) for ip, num in config['motors']]
            except (TypeError, ValueError) as e:
                QMessageBox.warning(self, name, f'Configuration invalide (IP, n° moteur) : {e}')
                return
            if len(motors) == 1:
                widget = ONEMOTORGUI(motors[0][0], motors[0][1], nomWin=name)
            elif len(motors) == 2:
                if TILTMOTORGUI is None:
                    QMessageBox.warning(self, name, 'TiltGui non disponible')
                    return
                widget = TILTMOTORGUI(motors[0][0], motors[0][1], motors[1][0], motors[1][1],
                                      nomWin=name, nomTilt=name)
            else:
                if THREEMOTORGUI is None:
                    QMessageBox.warning(self, name, 'threeMotorGui non disponible')
                    return
                widget = THREEMOTORGUI(motors[0][0], motors[0][1], motors[1][0], motors[1][1],
                                       motors[2][0], motors[2][1],
                                       nomWin=name, nomTilt=name, nomFoc='')
            self.customWidgets[name] = widget
        self.open_widget(self.customWidgets[name])

    def loadCustomWidgets(self):
        """Boutons du .py "Save as" lancé, sinon de confCustomWidgets.ini"""
        if self.customPyFile:
            # copie : les modifications ne touchent pas la liste du module
            self.customConfigs = json.loads(json.dumps(CUSTOM_BUTTONS or []))
        else:
            try:
                self.customConfigs = json.loads(self.confCustom.value(self.customKey, '[]'))
            except (TypeError, ValueError) as e:
                print(f"❌ Erreur lecture confCustomWidgets.ini : {e}")
                self.customConfigs = []
        for config in self.customConfigs:
            self.addCustomButton(config)

    def saveCustomWidgets(self):
        """Enregistre les boutons là d'où ils viennent (.py ouvert ou ini)"""
        if self.customPyFile:
            try:
                self.writePyFile(self.customPyFile)
            except OSError as e:
                QMessageBox.warning(self, 'Save', f"Impossible d'écrire {self.customPyFile} : {e}")
        else:
            self.confCustom.setValue(self.customKey, json.dumps(self.customConfigs))
            self.confCustom.sync()

    def saveAsPy(self):
        """Enregistre l'interface dans un .py (+ .desktop) qui la rouvre"""
        startDir = self.customPyFile or str(pathlib.Path(__file__).parent)
        path, _ = QFileDialog.getSaveFileName(self, 'Save as', startDir, 'Python (*.py)')
        if not path:
            return
        if not path.endswith('.py'):
            path += '.py'
        # Ne jamais écraser un vrai programme (RosaMotors.py...)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as fichier:
                if SAVE_AS_MARKER not in fichier.read():
                    QMessageBox.warning(self, 'Save as',
                                        f"{os.path.basename(path)} n'a pas été créé par Save as,\n"
                                        "il ne sera pas écrasé")
                    return
        try:
            self.writePyFile(path)
            desktop = self.writeDesktopFile(path)
        except OSError as e:
            QMessageBox.warning(self, 'Save as', f"Impossible d'écrire {path} : {e}")
            return
        # Les modifications suivantes seront enregistrées dans ce .py
        self.customPyFile = path
        self.checkConnection()
        print(f"💾 Interface enregistrée : {path} et {desktop}")

    def launcherClass(self):
        """Module et classe à relancer, et arguments du constructeur"""
        cls = type(self)
        module = cls.__module__
        moduleFile = getattr(sys.modules[module], '__file__', __file__)
        if module == '__main__':
            module = os.path.splitext(os.path.basename(moduleFile))[0]
        if cls.__name__ == 'MAINMOTOR':
            args = f'chamber={self.chamber!r}, racks={self.racks!r}'
        else:
            args = ''  # ROSAMOTOR, DANAMOTOR... fixent eux-mêmes chamber / racks
        return os.path.dirname(os.path.abspath(moduleFile)), module, cls.__name__, args

    def writePyFile(self, path):
        moduleDir, module, className, args = self.launcherClass()
        mainTreesDir = str(pathlib.Path(__file__).parent.resolve())
        code = f"""#!{sys.executable}
# -*- coding: utf-8 -*-
{SAVE_AS_MARKER}
# Interface enregistrée par "Save as" le {datetime.now():%d/%m/%Y %H:%M}
# Les boutons sont modifiables depuis l'interface (Add widget / clic droit),
# les modifications sont réenregistrées dans ce fichier.
import os
import sys
for directory in ({moduleDir!r}, {mainTreesDir!r}):
    if directory not in sys.path:
        sys.path.insert(0, directory)
from PyQt6.QtWidgets import QApplication
import MainTrees

BUTTONS = {pprint.pformat(self.customConfigs, indent=4, sort_dicts=False)}

MainTrees.CUSTOM_PY_FILE = os.path.abspath(__file__)
MainTrees.CUSTOM_BUTTONS = BUTTONS
from {module} import {className}  # noqa: E402

if __name__ == '__main__':
    appli = QApplication(sys.argv)
    win = {className}({args})
    win.show()
    sys.exit(appli.exec())
"""
        with open(path, 'w', encoding='utf-8') as fichier:
            fichier.write(code)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def writeDesktopFile(self, pyPath):
        """Lanceur .desktop à côté du .py pour l'ouvrir d'un double clic"""
        pyPath = os.path.abspath(pyPath)
        name = os.path.splitext(os.path.basename(pyPath))[0]
        desktop = os.path.splitext(pyPath)[0] + '.desktop'
        with open(desktop, 'w', encoding='utf-8') as fichier:
            fichier.write(f"""[Desktop Entry]
Version=1.0
Type=Application
Terminal=false
Exec="{sys.executable}" "{pyPath}"
Name={name}
StartupNotify=true
Icon={self.icon}moteur.png
""")
        os.chmod(desktop, os.stat(desktop).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return desktop

    def EXPAND(self):
        self.setFixedHeight(800)
    
    def COLLAPS(self):
        self.setFixedHeight(600)
    
    def actionButton(self):
        self.upRSAI.clicked.connect(self.updateFromRsai)
  
    def updateFromRsai(self):
        print('🔄 Mise à jour depuis RSAI...')
        cmdsend = "updateFromRSAI"
        response = self.sendCommand(cmdsend)

        if "error" in response:
            print(f"❌ Erreur update: {response}")
            return

        self.listMotorName = []
        self.listMotButton = list()
        irack = 0
        for IP in self.listRack:
            for i in range(0, 14):
                cmd = 'name'
                cmdsend = f"{IP}, {i+1}, {cmd}"
                response = self.sendCommand(cmdsend)
                name = response.split()[0] if response else f"Motor_{i+1}"
                self.listMotorName.append(name)
                self.listMotButton.append(QPushButton(name, self))
            irack += 1
  
        print("✅ Mise à jour terminée")

    def open_widget(self, fene):
        """Ouvre un nouveau widget"""
        if fene.isWinOpen is False:
            fene.show()
            fene.startThread2()
            fene.isWinOpen = True
        else:
            fene.raise_()
            fene.showNormal()

    def closeEvent(self, event):
        """Fermeture de la fenêtre"""
        print("🔒 Fermeture de MAINMOTOR...")
        self.isWinOpen = False

        # closeEvent n'est pas propagé aux enfants : arrêter le thread laser ici
        self.widgetLaser.close()

        # Arrêter les timers
        self.connectionTimer.stop()
        if hasattr(self, 'labelTimer'):
            self.labelTimer.stop()

        # Fermer tous les widgets moteurs
        for mot in self.motorCreated:
            mot.close()
        for widget in self.customWidgets.values():
            widget.close()
        time.sleep(0.1)
        
        # Fermer la connexion ZMQ
        self.zmqClient.close()
        time.sleep(0.1)
        
        event.accept()
        print("✅ MAINMOTOR fermé")
    
    
if __name__ == '__main__':
    appli = QApplication(sys.argv)
    
    # Créer la fenêtre principale
    s = MAINMOTOR()
    s.show()
    
    sys.exit(appli.exec())