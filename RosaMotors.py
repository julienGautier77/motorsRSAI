#!/home/sallejaune/loaenv/bin/python
# -*- coding: utf-8 -*-
"""
RosaMotors.py - Interface ROSA avec boutons spéciaux et Focal Spot Monitor
Hérite de MainTrees.py sans le modifier
Avec écran de progression au démarrage
"""

from PyQt6.QtWidgets import (QApplication, QPushButton, QGridLayout, QLabel, 
                              QHBoxLayout, QProgressBar, QDialog, QVBoxLayout,
                                QGraphicsColorizeEffect, QWidget, QSizePolicy)
from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot, QThread,QSize
from PyQt6.QtGui import QColor, QPixmap, QIcon
import sys
import time
import pathlib
import os
import qdarkstyle
from PyQt6.QtCore import QPropertyAnimation, QSequentialAnimationGroup
# Import de la classe qui fonctionne
from MainTrees import MAINMOTOR
from oneMotorGui import ONEMOTORGUI

LAMBDA_P2_MIN = 2  # tir autorisé à partir de cette valeur si obturateur OUT

# Hauteur de la fenêtre selon l'arbre, remplace les 600 / 800 de MAINMOTOR devenus trop petits
HEIGHT_COLLAPSED = 850
HEIGHT_EXPANDED = 950

# Texte affiché pour les états moteur autres que IN / OUT
STATE_TEXT = {
    None: 'inconnu',
    'NOSERVER': 'serveur moteurs sans réponse',
    'BETWEEN': 'entre deux positions',
    'NOREF': 'références in/out introuvables',
}

# Import des widgets spéciaux
try:
    from threeMotorGui import THREEMOTORGUI
    from TiltGui import TILTMOTORGUI
except ImportError:
    print("⚠️ Widgets spéciaux non disponibles")
    THREEMOTORGUI = None
    TILTMOTORGUI = None
try :
    from TiltGuiNewFocus_1rack import WIDGET4MOTEURS
except ImportError:
    print('error new Focus')
    WIDGET4MOTEURS = None 

class ProgressScreen(QDialog):
    """
    Écran de progression pour le chargement de l'interface ROSA
    """
    def __init__(self, parent=None):
        super().__init__()
        self.setWindowTitle("Chargement ROSA Motors")
        self.setModal(True)
        self.setFixedSize(500, 250)
        
        p = pathlib.Path(__file__)
        icon_path = str(p.parent) + os.sep + 'icons' + os.sep + 'LOA.png'
        
        layout = QVBoxLayout()
        
        # Icône LOA
        if os.path.exists(icon_path):
            icon_label = QLabel()
            pixmap = QPixmap(icon_path)
            icon_label.setPixmap(pixmap.scaled(64, 64, 
                                       Qt.AspectRatioMode.KeepAspectRatio, 
                                       Qt.TransformationMode.SmoothTransformation))
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(icon_label)
        
        self.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))
        self.setWindowIcon(QIcon(icon_path))
        
        # Titre
        title = QLabel("Initialisation ROSA Motors Control")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16pt; font-weight: bold; color: #ff6b9d; margin: 10px;")  # Rose
        layout.addWidget(title)
        
        # Label de statut
        self.statusLabel = QLabel("Démarrage...")
        self.statusLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.statusLabel.setStyleSheet("font-size: 11pt; color: green; margin: 5px;")
        layout.addWidget(self.statusLabel)
        
        # Barre de progression
        self.progressBar = QProgressBar()
        self.progressBar.setMinimum(0)
        self.progressBar.setMaximum(100)
        self.progressBar.setValue(0)
        self.progressBar.setTextVisible(True)
        self.progressBar.setStyleSheet("""
            QProgressBar {
                border: 2px solid #333;
                border-radius: 5px;
                text-align: center;
                background-color: #1e1e1e;
                color: white;
                height: 30px;
            }
            QProgressBar::chunk {
                background-color: #ff6b9d;
                border-radius: 3px;
            }
        """)
        layout.addWidget(self.progressBar)
        
        self.setLayout(layout)
    
    def update_progress(self, value, text):
        """Met à jour la barre de progression"""
        self.progressBar.setValue(value)
        self.statusLabel.setText(text)
        QApplication.processEvents()


class PositionThread(QThread):
    """Thread pour lire la position du moteur Focal Spot"""
    POS = pyqtSignal(object)
    REFS = pyqtSignal(object)  # noms et valeurs des références lus sur le serveur
    
    def __init__(self, parent, mot):
        super().__init__(parent)
        self.parent = parent
        self.mot = mot
        self.running = True
    
    def ThreadINIT(self):
        """Initialisation du thread"""
        self.running = True
    
    def run(self):
        """Boucle principale du thread"""
        nbLoop = 0
        while self.running:
            try:
                pos = self.mot.position()
                etat = self.mot.etatMotor()
                self.POS.emit([pos, etat])
                nbLoop += 1
                if nbLoop % 4 == 0:  # environ toutes les 2 s
                    self.readRefs()
                time.sleep(0.5)
            except Exception as e:
                print(f"❌ Erreur lecture position Focal Spot: {e}")
                time.sleep(1)
    
    def readRefs(self):
        """Lit les références sur le serveur, ignorées si le serveur n'a pas répondu"""
        names = [self.mot.getRefName(i) for i in range(6)]
        values = [self.mot.getRefValue(i) for i in range(6)]
        if self.mot.server_available:
            self.REFS.emit([names, values])
    
    def stop(self):
        """Arrête le thread"""
        self.running = False


class ShootStatusWidget(QWidget):
    """Affiche si le tir est autorisé et l'état de chaque condition"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.conditions = None
        self.title = QLabel()
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.labels = [QLabel() for _ in range(3)]
        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)
        vbox.addWidget(self.title)
        for label in self.labels:
            vbox.addWidget(label)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)

    def setConditions(self, conditions):
        """conditions : liste de (condition remplie, texte)"""
        if conditions == self.conditions:
            return
        self.conditions = conditions
        if all(ok for ok, _ in conditions):
            self.title.setText('✅ Tir autorisé')
            self.title.setStyleSheet('background-color: green; color: white; font-weight: bold')
        else:
            self.title.setText('🚫 Tir bloqué')
            self.title.setStyleSheet('background-color: red; color: white; font-weight: bold')
        for label, (ok, text) in zip(self.labels, conditions):
            label.setText(f"{'✅' if ok else '❌'} {text}")
            label.setStyleSheet('' if ok else 'color: #ff6b6b; font-weight: bold')


class ROSAMOTOR(MAINMOTOR):
    """
    Classe ROSA - Hérite de MAINMOTOR
    Ajoute les boutons spéciaux et le monitoring Focal Spot
    """
    
    # Signal pour mettre à jour la barre de progression
    updateBar_signal = pyqtSignal(list)
    
    def __init__(self, parent=None):
        
        self.progressScreen = ProgressScreen()
        self.progressScreen.show()
        self.pourcent = 0
        self.refsServer = {}  # dernières références lues sur le serveur par fenêtre moteur
        # États pour l'autorisation de tir, None tant qu'ils ne sont pas connus
        self.focalSpotState = None
        self.obtuState = None
        self.lambdaP2 = None
        p = pathlib.Path(__file__)
        self.icon_path = str(p.parent) + os.sep + 'icons' + os.sep 
        self.progressScreen.update_progress(5, "Connexion au serveur ZMQ...")
        QApplication.processEvents()
        
        # Enlever racks=... pour lister tous les racks rosa
        super().__init__(chamber='rosa', parent=parent, racks=['Rosa_1', 'Rosa_2', 'Dana 1'])
        
        self.updateBar_signal.connect(self.update_progress_bar)
        
    
    def update_progress(self, value, text):
        """Met à jour l'écran de progression (appel direct)"""
        if hasattr(self, 'progressScreen') and self.progressScreen:
            self.progressScreen.update_progress(value, text)
            QApplication.processEvents()
    
    @pyqtSlot(list)
    def update_progress_bar(self, data):
        """Slot pour mettre à jour via signal"""
        text, value = data
        self.update_progress(value, text)
    
    def aff(self):
        """Surcharge de aff() pour ajouter la progression"""
        # Étape 2 : Récupération des racks
        self.update_progress(10, "Récupération de la liste des racks...")
        
        # Appeler le aff() du parent
        super().aff()
        
        # Étape 3 : Racks récupérés
        self.update_progress(15, f"{len(self.rackNameFilter)} rack(s) ROSA trouvé(s)")
    
    def SETUP(self):
        """
        Surcharge SETUP pour ajouter les boutons spéciaux et la progression
        """
        # Étape 4 : Configuration de l'interface
        self.update_progress(20, "Configuration de l'interface...")
        
        # Appeler le SETUP normal de MAINMOTOR
        super().SETUP()
        
        # Créé avant les threads de position, sous le widget de tir
        self.shootStatus = ShootStatusWidget()
        self.layout().itemAt(0).layout().insertWidget(1, self.shootStatus)
        
        # Étape 5 : Création des boutons spéciaux
        self.update_progress(22, "Création des boutons spéciaux...")
        self.create_rosa_special_buttons()
        
        # Étape 6 : Configuration du Focal Spot Monitor
        self.update_progress(80, "Configuration du Focal Spot Monitor...")
        self.create_focal_spot_monitor()
        self.update_progress(97, "Configuration de l'obturateur...")
        self.create_obturateur_monitor()
        self.widgetLaser.thread.signalInfo.connect(self.laserInfo)
        self.updateShootPossible()

        self.setMaximumHeight(HEIGHT_EXPANDED)
        self.resize(self.width(), HEIGHT_COLLAPSED)
        
        # Étape 7 : Finalisation
        self.update_progress(100, "✅ Interface ROSA prête !")
        time.sleep(0.5)
        
        # Fermer l'écran de progression
        if hasattr(self, 'progressScreen') and self.progressScreen:
            self.progressScreen.close()
            self.progressScreen = None
    
    def EXPAND(self):
        self.setFixedHeight(HEIGHT_EXPANDED)
    
    def COLLAPS(self):
        self.setFixedHeight(HEIGHT_COLLAPSED)
    
    def create_rosa_special_buttons(self):
        """Crée et ajoute les boutons spéciaux ROSA"""
        
        if not THREEMOTORGUI or not TILTMOTORGUI:
            print("⚠️ Widgets spéciaux non disponibles")
            return
        
        # Récupérer le layout principal
        main_layout = self.layout()
        
        # Créer une grille pour les boutons (4x3 pour ROSA)
        grid_layout = QGridLayout()
        
        # Progression pour chaque bouton
        self.pourcent = 25
        
        # CAM (Focal Spot)
        self.pourcent += 5
        self.update_progress(self.pourcent, "Ini motors CAM...")
        self.camWidget = THREEMOTORGUI(
            IPVert='10.0.1.31', NoMotorVert=12, 
            IPLat='10.0.1.31', NoMotorLat=8,
            IPFoc='10.0.1.31', NoMotorFoc=10,
            nomWin='Cam Focal Spot P1 ', nomTilt='CAM FS P1 ', nomFoc=''
        )
        self.cam_But = QPushButton('📷 CAM P1')
        self.cam_But.clicked.connect(lambda: self.open_widget(self.camWidget))
        self.cam_But.setMinimumHeight(40)

        # P1 TB (Turning Box)
        self.pourcent += 5
        self.update_progress(self.pourcent, "Ini motors Turning Box...")
        self.P1TB = TILTMOTORGUI(
            '10.0.1.30', 2, '10.0.1.30', 1,
            nomWin='P1 Turning Box', nomTilt='P1 TB'
        )
        self.P1TB_But = QPushButton('📦 P1 TB')
        self.P1TB_But.clicked.connect(lambda: self.open_widget(self.P1TB))
        self.P1TB_But.setMinimumHeight(40)

        # P2 TB
        self.pourcent += 5
        self.update_progress(self.pourcent, "Ini motors Turning Box...")
        self.P2TB = TILTMOTORGUI(
            '10.0.1.30', 4, '10.0.1.30', 3,
            nomWin='P2 Turning Box', nomTilt='P2 TB'
        )
        self.P2TB_But = QPushButton('📦 P2 TB')
        self.P2TB_But.clicked.connect(lambda: self.open_widget(self.P2TB))
        self.P2TB_But.setMinimumHeight(40)

        # P3 TB
        self.pourcent += 5
        self.P3TB = TILTMOTORGUI(
            IPLat='10.0.1.30', NoMotorLat=6,
            IPVert='10.0.1.30', NoMotorVert=5,
            nomWin='P3 Turning Box', nomTilt='P3 TB'
        )
        self.P3TB_But = QPushButton('📦 P3 TB')
        self.P3TB_But.clicked.connect(lambda: self.open_widget(self.P3TB))
        self.P3TB_But.setMinimumHeight(40)

        # P1 Mirror
        self.pourcent += 5
        self.update_progress(self.pourcent, "ini mot Mirrors...")
        self.P1M = TILTMOTORGUI(
            '10.0.1.31', 4, '10.0.1.31', 3,
            nomWin='P1 mirror', nomTilt='P1 M'
        )
        self.P1Mir_But = QPushButton('🪞 P1 Mir')
        self.P1Mir_But.clicked.connect(lambda: self.open_widget(self.P1M))
        self.P1Mir_But.setMinimumHeight(40)

        # P2 Mirror (Activé pour ROSA)
        self.P2Mir_But = QPushButton('🪞 P2 Mir')
        self.P2Mir_But.setEnabled(True)
        self.P2Mir_But.setMinimumHeight(40)
        self.pourcent += 5
        self.P2M = TILTMOTORGUI(
            '10.0.1.30', 3, '10.0.1.30', 4,
            nomWin='P2 mirror', nomTilt='P2 M'
        )
        self.P1Mir_But.clicked.connect(lambda: self.open_widget(self.P2M))
        self.update_progress(self.pourcent, "ini mot Mirrors P2...")

        # P3 Mirror (Activé pour ROSA)
        self.P3Mir_But = QPushButton('🪞 P3 Mir')
        self.P3Mir_But.setEnabled(True)
        self.P3Mir_But.setMinimumHeight(40)

        # P1 OAP
        self.pourcent += 5
        self.update_progress(self.pourcent, "Création bouton OAP...")
        self.P1OPA = TILTMOTORGUI(
            '10.0.1.31', 1, '10.0.1.31', 2,
            nomWin='P1 OPA', nomTilt='P1 OPA'
        )
        self.P1OAP_But = QPushButton('⚫ P1 OAP')
        self.P1OAP_But.clicked.connect(lambda: self.open_widget(self.P1OPA))
        self.P1OAP_But.setMinimumHeight(40)

        # JET
        self.pourcent += 5
        self.update_progress(self.pourcent, "Création boutons JET...")
        self.jet = THREEMOTORGUI(
            IPVert='10.0.1.31', NoMotorVert=13, 
            IPLat='10.0.1.31', NoMotorLat=11, 
            IPFoc='10.0.1.31', NoMotorFoc=14,
            nomWin='JET rosa', nomTilt='JET', nomFoc=''
        )
        self.jet_But = QPushButton('Jet')
        self.jet_But.setIcon(QIcon(self.icon_path + "target.png"))
        self.jet_But.setIconSize(QSize(20, 20))
        self.jet_But.clicked.connect(lambda: self.open_widget(self.jet))
        self.jet_But.setMinimumHeight(40)
        self.pourcent += 5
        self.update_progress(self.pourcent, "Init motors cam2...")

        # Obturateur 
        self.obtu_But = QPushButton('Obtu')
        self.obtu_But.setIconSize(QSize(20, 20))
        self.obtu = THREEMOTORGUI(
            IPVert='10.0.1.30', NoMotorVert=13, 
            IPLat='10.0.1.30', NoMotorLat=12, 
            IPFoc='10.0.1.30', NoMotorFoc=14,
            nomWin='Obturateur', nomTilt='Obtu ', nomFoc=''
        )
        self.obtu_But.clicked.connect(lambda: self.open_widget(self.obtu))
        self.obtu_But.setMinimumHeight(40)
        self.pourcent += 5
        self.update_progress(self.pourcent, "Init motors self.obtu...")

        # Pinhole
        self.pinhole_But = QPushButton('pinhole')
        self.pinhole_But.setIconSize(QSize(20, 20))
        self.pinhole = THREEMOTORGUI(
            IPVert='10.0.6.30', NoMotorVert=10, 
            IPLat='10.0.6.30', NoMotorLat=9, 
            IPFoc='10.0.6.30', NoMotorFoc=7,
            nomWin='pinhole', nomTilt='pinhole ', nomFoc=''
        )
        self.pinhole_But.clicked.connect(lambda: self.open_widget(self.pinhole))
        self.pinhole_But.setMinimumHeight(40)
        self.pourcent += 5
        self.update_progress(self.pourcent, "Init motors ......")
        
        

               # Disposition en grille 4x3
        grid_layout.addWidget(self.P1TB_But, 0, 0)
        grid_layout.addWidget(self.P2TB_But, 0, 1)
        grid_layout.addWidget(self.P3TB_But, 0, 2)
        grid_layout.addWidget(self.P1Mir_But, 1, 0)
        grid_layout.addWidget(self.P2Mir_But, 1, 1)
        grid_layout.addWidget(self.P3Mir_But, 1, 2)
        grid_layout.addWidget(self.P1OAP_But, 2, 0)
        grid_layout.addWidget(self.jet_But, 2, 1)
        grid_layout.addWidget(self.cam_But, 2, 2)
        grid_layout.addWidget(self.obtu_But, 3, 0)
        grid_layout.addWidget(self.pinhole_But, 3, 1)
        

        # Insérer la grille dans le layout principal
        main_layout.insertLayout(1, grid_layout)
        
        print("✅ Boutons spéciaux ROSA ajoutés")
    
    def create_focal_spot_monitor(self):
        """Crée le widget de monitoring du Focal Spot ROSA"""
    
        self.update_progress(85, "Initialisation Focal Spot Monitor...")
        
        # Créer le widget moteur Focal Spot (caché)
        self.motFS = ONEMOTORGUI(
            IpAdress="10.0.1.31", 
            NoMotor=5, 
            showRef=False, 
            unit=1, 
            jogValue=100, 
            parent=self
        )
        
        self.update_progress(88, "Lecture des références Focal Spot...")
    
        # Récupérer les positions de référence
        try:
            self.ref0 = self.motFS.refValueStep[0]  # Position IN
            self.ref1 = self.motFS.refValueStep[1]  # Position OUT
            print(f"📍 Références Focal Spot ROSA - IN: {self.ref0}, OUT: {self.ref1}")
        except Exception as e:
            print(f"⚠️ Erreur lecture références Focal Spot: {e}")
            self.ref0 = 0
            self.ref1 = 10000
        
        self.update_progress(90, "Création des boutons Focal Spot...")
        
        # Créer le layout horizontal pour le Focal Spot
        hbox_fs = QHBoxLayout()
        
        # Bouton IN (rouge)
        self.butFS_IN = QPushButton('⬇️ IN')
        self.butFS_IN.setMinimumHeight(36)
        self.butFS_IN.setMinimumWidth(80)
        self.butFS_IN.setStyleSheet("""
            QPushButton {
                background-color: #d32f2f;
                color: white;
                font-weight: bold;
                font-size: 11pt;
                border: 2px solid #333;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #f44336;
            }
            QPushButton:pressed {
                background-color: #b71c1c;
            }
        """)
        self.butFS_IN.clicked.connect(self.move_focal_spot_IN)
        
        # Bouton d'affichage de l'état (centre)
        self.butWarning = QPushButton('Focal Spot Mirror : ?')
        self.butWarning.setMinimumHeight(36)
        
        self.butWarning.clicked.connect(lambda: self.open_widget(self.motFS))
        
        # Bouton OUT (vert)
        self.butFS_OUT = QPushButton('⬆️ OUT')
        self.butFS_OUT.setMinimumHeight(36)
        self.butFS_OUT.setMinimumWidth(80)
        self.butFS_OUT.setStyleSheet("""
            QPushButton {
                background-color: #388e3c;
                color: white;
                font-weight: bold;
                font-size: 11pt;
                border: 2px solid #333;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #4caf50;
            }
            QPushButton:pressed {
                background-color: #2e7d32;
            }
        """)
        self.butFS_OUT.clicked.connect(self.move_focal_spot_OUT)
        
        # Ajouter les boutons au layout horizontal
        hbox_fs.addWidget(self.butFS_IN)
        hbox_fs.addWidget(self.butWarning, stretch=3)
        hbox_fs.addWidget(self.butFS_OUT)
        
        
        # Animation pour le clignotement (quand IN)
        self.effect = QGraphicsColorizeEffect()
        
        self.butWarning.setGraphicsEffect(self.effect)
    
        self.anim = QPropertyAnimation(self.effect, b"color", self)
        self.anim.setDuration(1000)  # Plus rapide : 500ms
        self.anim.setLoopCount(-1)
        
        # ⭐ Utiliser setKeyValueAt pour un clignotement plus visible
        self.anim.setKeyValueAt(0, QColor("#ff0000"))    # Rouge vif
        self.anim.setKeyValueAt(0.5, QColor("#8b0000"))    # Rouge sombre
        self.anim.setKeyValueAt(1, QColor("#ff0000"))    # Retour rouge vif
        
        # Insérer dans le layout principal
        main_layout = self.layout()
        main_layout.insertLayout(2, hbox_fs)
        
        self.update_progress(95, "Démarrage du monitoring...")
        
        # Démarrer le thread de lecture de position
        try:
            self.thread = PositionThread(self, mot=self.motFS.MOT[0])
            self.thread.POS.connect(self.Position)
            self.thread.REFS.connect(self.refsFocalSpot)
            self.thread.ThreadINIT()
            self.thread.start()
            print("✅ Monitoring Focal Spot ROSA démarré")
        except Exception as e:
            print(f"❌ Erreur démarrage monitoring Focal Spot: {e}")

    def create_obturateur_monitor(self):
        """Crée le widget de monitoring de l'obturateur (comme le Focal Spot)"""
        self.motObtu = ONEMOTORGUI(
            IpAdress="10.0.1.30",
            NoMotor=12,
            showRef=False,
            unit=1,
            jogValue=100,
            parent=self
        )

        hbox_obtu = QHBoxLayout()

        self.butObtu_IN = QPushButton('⬇️ IN')
        self.butObtu_IN.setMinimumHeight(36)
        self.butObtu_IN.setMinimumWidth(80)
        self.butObtu_IN.setStyleSheet(self.butFS_OUT.styleSheet())  # couleurs inversées par rapport au Focal Spot
        self.butObtu_IN.clicked.connect(self.move_obturateur_IN)

        self.butObtu = QPushButton('Obturateur : ?')
        self.butObtu.setMinimumHeight(36)
        self.butObtu.clicked.connect(lambda: self.open_widget(self.motObtu))

        self.butObtu_OUT = QPushButton('⬆️ OUT')
        self.butObtu_OUT.setMinimumHeight(36)
        self.butObtu_OUT.setMinimumWidth(80)
        self.butObtu_OUT.setStyleSheet(self.butFS_IN.styleSheet())
        self.butObtu_OUT.clicked.connect(self.move_obturateur_OUT)

        self.readObtuRefs()
        print(f"📍 Références obturateur {self.motObtu.refName} - IN: {self.refObtuIN}, OUT: {self.refObtuOUT}")

        hbox_obtu.addWidget(self.butObtu_IN)
        hbox_obtu.addWidget(self.butObtu, stretch=3)
        hbox_obtu.addWidget(self.butObtu_OUT)

        # Animation pour le clignotement (quand OUT)
        self.effectObtu = QGraphicsColorizeEffect()
        self.butObtu.setGraphicsEffect(self.effectObtu)

        self.animObtu = QPropertyAnimation(self.effectObtu, b"color", self)
        self.animObtu.setDuration(1000)
        self.animObtu.setLoopCount(-1)
        self.animObtu.setKeyValueAt(0, QColor("#ff0000"))
        self.animObtu.setKeyValueAt(0.5, QColor("#8b0000"))
        self.animObtu.setKeyValueAt(1, QColor("#ff0000"))

        # Sous la ligne du Focal Spot
        self.layout().insertLayout(3, hbox_obtu)

        try:
            self.threadObtu = PositionThread(self, mot=self.motObtu.MOT[0])
            self.threadObtu.POS.connect(self.PositionObtu)
            self.threadObtu.REFS.connect(self.refsObturateur)
            self.threadObtu.ThreadINIT()
            self.threadObtu.start()
            print("✅ Monitoring obturateur démarré")
        except Exception as e:
            print(f"❌ Erreur démarrage monitoring obturateur: {e}")

    def refState(self, mot, Pos, refIN, refOUT):
        """'IN', 'OUT' ou un état de STATE_TEXT ; le serveur est testé d'abord car sans lui position() renvoie 1"""
        if not mot.server_available:
            return 'NOSERVER'
        if refIN is None or refOUT is None:
            return 'NOREF'
        if refIN - 100 < Pos < refIN + 100:
            return 'IN'
        if refOUT - 100 < Pos < refOUT + 100:
            return 'OUT'
        return 'BETWEEN'

    def updateShootPossible(self):
        """Tir autorisé seulement si Focal Spot OUT et obturateur IN, ou OUT avec lambda P2 >= LAMBDA_P2_MIN"""
        lambdaText = 'inconnu (serveur laser ?)' if self.lambdaP2 is None else f'{self.lambdaP2:.2f}'
        lambdaOk = self.lambdaP2 is not None and self.lambdaP2 >= LAMBDA_P2_MIN
        if self.obtuState == 'IN':
            lambdaRule = 'libre : obturateur IN'
        else:
            lambdaRule = f'requis : >= {LAMBDA_P2_MIN} si obturateur OUT'
        conditions = [
            (self.focalSpotState == 'OUT',
             f"Focal Spot : {STATE_TEXT.get(self.focalSpotState, self.focalSpotState)} (requis : OUT)"),
            (self.obtuState in ('IN', 'OUT'),
             f"Obturateur : {STATE_TEXT.get(self.obtuState, self.obtuState)} (requis : IN ou OUT)"),
            (self.obtuState == 'IN' or lambdaOk,
             f"Lambda P2 : {lambdaText} ({lambdaRule})"),
        ]
        self.shootStatus.setConditions(conditions)
        shootPossible = all(ok for ok, _ in conditions)
        if shootPossible != self.widdgetTir.shootPossible:
            print(f"🔫 Tir {'autorisé' if shootPossible else 'bloqué'} - Focal Spot: {self.focalSpotState}, "
                  f"obturateur: {self.obtuState}, lambda P2: {self.lambdaP2}")
        self.widdgetTir.shootPossible = shootPossible

    @pyqtSlot(str, object)
    def laserInfo(self, name, info):
        if name == 'P2':
            self.lambdaP2 = None if info is None else info['lambda']
            self.updateShootPossible()

    def syncRefs(self, gui, refs):
        """Recharge les références de la fenêtre moteur si elles ont changé sur le serveur"""
        if refs == self.refsServer.get(gui):
            return
        gui.updateFromRSAI()
        # Relecture au prochain passage si le serveur a décroché pendant la mise à jour
        self.refsServer[gui] = refs if gui.MOT[0].server_available else None

    @pyqtSlot(object)
    def refsFocalSpot(self, refs):
        self.syncRefs(self.motFS, refs)

    @pyqtSlot(object)
    def refsObturateur(self, refs):
        self.syncRefs(self.motObtu, refs)

    def readFocalSpotRefs(self):
        """Valeurs courantes de la fenêtre moteur, modifiées ou non depuis le démarrage"""
        self.ref0 = self.motFS.refValueStep[0]  # Position IN
        self.ref1 = self.motFS.refValueStep[1]  # Position OUT

    def readObtuRefs(self):
        """Valeurs courantes de la fenêtre moteur, cherchées par nom (ici ref0 = out et ref1 = in)"""
        refNames = [str(name).strip().lower() for name in self.motObtu.refName]
        try:
            self.refObtuIN = self.motObtu.refValueStep[refNames.index('in')]
            self.refObtuOUT = self.motObtu.refValueStep[refNames.index('out')]
        except ValueError:
            # Pas de position par défaut : on ne déplace pas ce moteur sans références connues
            self.refObtuIN = None
            self.refObtuOUT = None
        self.butObtu_IN.setEnabled(self.refObtuIN is not None)
        self.butObtu_OUT.setEnabled(self.refObtuIN is not None)

    def move_obturateur_IN(self):
        """Déplace l'obturateur vers sa référence 'in'"""
        try:
            self.readObtuRefs()
            self.motObtu.MOT[0].move(int(self.refObtuIN))
            self.butObtu.setText('⏳ Moving to IN...')
        except Exception as e:
            print(f"❌ Erreur déplacement obturateur IN: {e}")

    def move_obturateur_OUT(self):
        """Déplace l'obturateur vers sa référence 'out'"""
        try:
            self.readObtuRefs()
            self.motObtu.MOT[0].move(int(self.refObtuOUT))
            self.butObtu.setText('⏳ Moving to OUT...')
        except Exception as e:
            print(f"❌ Erreur déplacement obturateur OUT: {e}")

    def setObtuColor(self, color):
        """Couleur fixe du bouton d'état de l'obturateur (animation arrêtée)"""
        if self.animObtu.state() == QPropertyAnimation.State.Running:
            self.animObtu.stop()
        self.butObtu.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                font-weight: bold;
                font-size: 12pt;
                border: 2px solid #333;
                border-radius: 5px;
                color: white;
            }}
        """)
        self.effectObtu.setColor(QColor(color))

    @pyqtSlot(object)
    def PositionObtu(self, Posi):
        """Mise à jour de la position de l'obturateur, change la couleur selon la position"""
        try:
            self.readObtuRefs()
            Pos = Posi[0]
            self.obtuState = self.refState(self.motObtu.MOT[0], Pos, self.refObtuIN, self.refObtuOUT)
            self.updateShootPossible()
            if self.refObtuIN is not None and self.refObtuIN - 100 < Pos < self.refObtuIN + 100:
                self.setObtuColor('green')
                self.butObtu.setText('✅ Obturateur : IN')
            elif self.refObtuOUT is not None and self.refObtuOUT - 100 < Pos < self.refObtuOUT + 100:
                self.butObtu.setText('⚠️ Obturateur : OUT')
                if self.animObtu.state() == QPropertyAnimation.State.Stopped:
                    self.setObtuColor('red')
                    self.animObtu.start()
            else:
                self.setObtuColor('orange')
                self.butObtu.setText(f'❓ Obturateur (Pos: {int(Pos)})')
        except Exception as e:
            print(f"❌ Erreur mise à jour position obturateur: {e}")
            self.obtuState = None
            self.updateShootPossible()

    def move_focal_spot_IN(self):
        """Déplace le Focal Spot Mirror vers la position IN (ref0)"""
        try:
            #  print(f"🔴 Déplacement Focal Spot ROSA → IN (position {self.ref0})")
            self.readFocalSpotRefs()
            self.motFS.MOT[0].move(int(self.ref0))
            self.butWarning.setText('⏳ Moving to IN...')
        except Exception as e:
            print(f"❌ Erreur déplacement IN: {e}")
    
    def move_focal_spot_OUT(self):
        """Déplace le Focal Spot Mirror vers la position OUT (ref1)"""
        try:
            #  print(f"🟢 Déplacement Focal Spot ROSA → OUT (position {self.ref1})")
            self.readFocalSpotRefs()
            self.motFS.MOT[0].move(int(self.ref1))
            self.butWarning.setText('⏳ Moving to OUT...')
        except Exception as e:
            print(f"❌ Erreur déplacement OUT: {e}")
    
    @pyqtSlot(object)
    def Position(self, Posi):
        """
        Mise à jour de la position du Focal Spot
        Change la couleur selon la position
        """
        try:
            self.readFocalSpotRefs()
            self.Posi = Posi
            Pos = Posi[0]
            self.etat = str(Posi[1])
            self.focalSpotState = self.refState(self.motFS.MOT[0], Pos, self.ref0, self.ref1)
            self.updateShootPossible()
            
            # Vérifier la position par rapport aux références
            if self.ref0 - 100 < Pos < self.ref0 + 100:
                # Position IN (rouge clignotant)
                self.butWarning.setText('⚠️ Focal Spot : IN')
                # ⭐ Démarrer l'animation 
                if self.anim.state() == QPropertyAnimation.Stopped:  # Si pas déjà en cours
                    self.anim.start()
                    self.anim.start()
            elif self.ref1 - 100 < Pos < self.ref1 + 100:
                # Position OUT (vert)
                if self.anim.state()== QPropertyAnimation.Running:
                    self.anim.stop()
                
                self.butWarning.setStyleSheet("""
                    QPushButton {
                        background-color: green;
                        font-weight: bold;
                        font-size: 12pt;
                        border: 2px solid #333;
                        border-radius: 5px;
                        color: white;
                    }
                """)
                self.effect.setColor(QColor("green"))
                self.butWarning.setText('✅ Focal Spot : OUT')
            
            else:
                # Position intermédiaire
                if self.anim.state() == QPropertyAnimation.Running:
                    self.anim.stop()
                self.butWarning.setStyleSheet("""
                    QPushButton {
                        background-color: orange
                        font-weight: bold;
                        font-size: 12pt;
                        border: 2px solid #333;
                        border-radius: 5px;
                        color: white;
                    }
                """)
                self.effect.setColor(QColor("orange"))
                self.butWarning.setText(f'❓ Focal Spot(Pos: {int(Pos)})')
        
        except Exception as e:
            print(f"❌ Erreur mise à jour position: {e}")
            self.focalSpotState = None
            self.updateShootPossible()
        
    def closeEvent(self, event):
        """Fermeture propre avec arrêt du thread"""
        print("🔒 Fermeture de ROSAMOTOR...")
        
        # Fermer l'écran de progression s'il est encore ouvert
        if hasattr(self, 'progressScreen') and self.progressScreen:
            self.progressScreen.close()
        
        # Arrêter le thread de monitoring Focal Spot
        if hasattr(self, 'thread'):
            self.thread.stop()
            self.thread.wait(2000)
        if hasattr(self, 'threadObtu'):
            self.threadObtu.stop()
            self.threadObtu.wait(2000)
        # Appeler le closeEvent du parent
        super().closeEvent(event)


if __name__ == '__main__':
    appli = QApplication(sys.argv)
    
    # Créer l'interface ROSA avec écran de progression
    s = ROSAMOTOR()
    s.show()
    
    sys.exit(appli.exec())