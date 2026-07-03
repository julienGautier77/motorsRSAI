# -*- coding: utf-8 -*-
"""
Interface Graphique pour le pilotage de quatre moteurs NewFocus
Contrôle direct avec la classe MOTORNEWFOCUS
python 3.X PyQt6
@author: Gautier julien loa
Created on january 2026
"""

from PyQt6 import QtCore
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QGroupBox, QToolButton, QPushButton, 
                             QDoubleSpinBox, QGridLayout)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt, pyqtSignal
import sys
import time
import pathlib
import os
import qdarkstyle
from moteurNewFocus1rack_optimised import MOTORNEWFOCUS


class WIDGET4MOTEURS(QWidget):
    """
    Widget pour contrôler 4 moteurs NewFocus avec 2 tilts
    """
    
    def __init__(self, IP='10.0.2.60', host=0,
                 motor1='1', motor2='2', motor3='3', motor4='4',
                 nomWin='4 Moteurs',
                 nomTilt1='Tilt 1', nomTilt2='Tilt 2',
                 jogValue=100,
                 invLat1=False, invVert1=False,
                 invLat2=False, invVert2=False,
                 parent=None):
        
        super(WIDGET4MOTEURS, self).__init__()
        
        # Configuration
        p = pathlib.Path(__file__)
        sepa = os.sep
        self.icon = str(p.parent) + sepa + 'icons' + sepa
        
        self.iconFlecheHaut = self.icon + "flechehaut.png"
        self.iconFlecheHaut = pathlib.Path(self.iconFlecheHaut)
        self.iconFlecheHaut = pathlib.PurePosixPath(self.iconFlecheHaut)
        
        self.iconFlecheBas = self.icon + "flechebas.png"
        self.iconFlecheBas = pathlib.Path(self.iconFlecheBas)
        self.iconFlecheBas = pathlib.PurePosixPath(self.iconFlecheBas)
        
        self.iconFlecheDroite = self.icon + "flechedroite.png"
        self.iconFlecheDroite = pathlib.Path(self.iconFlecheDroite)
        self.iconFlecheDroite = pathlib.PurePosixPath(self.iconFlecheDroite)
        
        self.iconFlecheGauche = self.icon + "flechegauche.png"
        self.iconFlecheGauche = pathlib.Path(self.iconFlecheGauche)
        self.iconFlecheGauche = pathlib.PurePosixPath(self.iconFlecheGauche)
        self.isWinOpen = False
        # Connexion au rack NewFocus
        
        self.rack = MOTORNEWFOCUS(IP=IP, hostNumber=host)
        
        # Numéros des moteurs
        self.motors = {
            'tilt1_lat': motor1,
            'tilt1_vert': motor2,
            'tilt2_lat': motor3,
            'tilt2_vert': motor4
        }
        
        # Configuration
        self.IP = IP
        self.jogValue = jogValue
        self.nomTilt1 = nomTilt1
        self.nomTilt2 = nomTilt2
        self.inv = {
            'tilt1_lat': invLat1,
            'tilt1_vert': invVert1,
            'tilt2_lat': invLat2,
            'tilt2_vert': invVert2
        }
        
        self.setWindowTitle(nomWin)
        try:
            self.setWindowIcon(QIcon(self.icon + 'LOA.png'))
        except:
            pass
        
        # Threads pour afficher les positions
        self.threads = {}
        self.setup()
        
    def setup(self):
        """Configuration de l'interface"""
        main_layout = QVBoxLayout()
        self.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))
        # Titre principal avec IP
        title = QLabel(f"{self.windowTitle()} ({self.IP})")
        title.setAlignment(Qt.AlignmentFlag.AlignTop)
        title.setStyleSheet('font: bold 14px; color: blue; padding: 0px;')
        main_layout.addWidget(title)
        
        # Layout horizontal pour les deux tilts
        tilts_layout = QVBoxLayout()
        
        # Tilt 1
        self.tilt1_widget = self.createTiltWidget(
            self.nomTilt1, 'tilt1_lat', 'tilt1_vert'
        )
        tilts_layout.addWidget(self.tilt1_widget)
        
        # Tilt 2
        self.tilt2_widget = self.createTiltWidget(
            self.nomTilt2, 'tilt2_lat', 'tilt2_vert'
        )
        tilts_layout.addWidget(self.tilt2_widget)
        
        main_layout.addLayout(tilts_layout)
        
        # Bouton STOP global
        self.stopAllButton = QPushButton('STOP TOUS LES MOTEURS')
        self.stopAllButton.setStyleSheet("background-color: red; font: bold 10pt; padding: 5px;")
        self.stopAllButton.clicked.connect(self.stopAllMotors)
        main_layout.addWidget(self.stopAllButton)
        
        self.setLayout(main_layout)
        self.setMaximumWidth(280)
        self.setMinimumWidth(200)
        self.setMaximumHeight(600)
        self.setMinimumHeight(600)
        
    def createTiltWidget(self, nom, motor_lat_key, motor_vert_key):
        """Crée un widget de contrôle pour un tilt (2 moteurs)"""
        group = QGroupBox()
        group.setStyleSheet('QGroupBox {border: 2px solid gray; border-radius: 5px; margin-top: 5px; padding: 5px;}')
        
        vbox = QVBoxLayout()
        
        # Nom du tilt
        nameBox = QLabel(nom)
        nameBox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nameBox.setStyleSheet('font: bold 14px; color: purple')
        vbox.addWidget(nameBox)
        
        # Grille de contrôle
        grid = QGridLayout()
        grid.setVerticalSpacing(5)
        grid.setHorizontalSpacing(5)
        
        # Boutons directionnels
        sizebut = 30 
        haut = QToolButton()
        haut.setStyleSheet("QToolButton:!pressed{border-image: url(%s);background-color: transparent ;border-color: gray;}""QToolButton:pressed{image: url(%s);background-color: gray ;border-color: gray}"%(self.iconFlecheHaut,self.iconFlecheHaut))
        haut.setMinimumSize(sizebut, sizebut)
        haut.setMaximumSize(sizebut, sizebut)
        haut.clicked.connect(lambda: self.moveMotor(motor_vert_key, 1))
        
        bas = QToolButton()
        bas.setStyleSheet("QToolButton:!pressed{border-image: url(%s);background-color: transparent ;border-color: gray;}""QToolButton:pressed{image: url(%s);background-color: gray ;border-color: gray}"%(self.iconFlecheBas,self.iconFlecheBas))
        bas.setMinimumSize(sizebut, sizebut)
        bas.setMaximumSize(sizebut, sizebut)
        bas.clicked.connect(lambda: self.moveMotor(motor_vert_key, -1))
        
        gauche = QToolButton()
        gauche.setStyleSheet("QToolButton:!pressed{border-image: url(%s);background-color: transparent ;border-color: gray;}""QToolButton:pressed{image: url(%s);background-color: gray ;border-color: gray}"%(self.iconFlecheGauche,self.iconFlecheGauche))
        gauche.setMinimumSize(sizebut, sizebut)
        gauche.setMaximumSize(sizebut, sizebut)
        gauche.clicked.connect(lambda: self.moveMotor(motor_lat_key, -1))
        
        droite = QToolButton()
        droite.setStyleSheet("QToolButton:!pressed{border-image: url(%s);background-color: transparent ;border-color: gray;}""QToolButton:pressed{image: url(%s);background-color: gray ;border-color: gray}"%(self.iconFlecheDroite,self.iconFlecheDroite))
        droite.setMinimumSize(sizebut, sizebut)
        droite.setMaximumSize(sizebut, sizebut)
        droite.clicked.connect(lambda: self.moveMotor(motor_lat_key, 1))
        
        # Jog value au centre
        jogStep = QDoubleSpinBox()
        jogStep.setMaximum(1000000)
        jogStep.setValue(self.jogValue)
        jogStep.setMaximumWidth(100)
        jogStep.setStyleSheet("font: bold 10pt")
        jogStep.setSuffix(" step")
        
        # Stockage pour accès ultérieur
        if not hasattr(self, 'jogSteps'):
            self.jogSteps = {}
        self.jogSteps[motor_lat_key] = jogStep
        self.jogSteps[motor_vert_key] = jogStep  # Partagé pour les deux axes
        
        grid.addWidget(haut, 0, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(gauche, 1, 0, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(jogStep, 1, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(droite, 1, 2, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(bas, 2, 1, Qt.AlignmentFlag.AlignCenter)
        
        vbox.addLayout(grid)
        
        # Labels de position
        hbox_labels = QHBoxLayout()
        lat_label = QLabel('Latéral:')
        lat_label.setStyleSheet("font: bold 8pt")
        vert_label = QLabel('Vertical:')
        vert_label.setStyleSheet("font: bold 8pt")
        hbox_labels.addWidget(lat_label)
        hbox_labels.addWidget(vert_label)
        vbox.addLayout(hbox_labels)
        
        # Affichage des positions
        hbox_pos = QHBoxLayout()
        pos_lat = QLabel('0')
        pos_lat.setStyleSheet("font: bold 10pt; color: green")
        pos_lat.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pos_vert = QLabel('0')
        pos_vert.setStyleSheet("font: bold 10pt; color: green")
        pos_vert.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Stockage des labels pour mise à jour
        if not hasattr(self, 'pos_labels'):
            self.pos_labels = {}
        self.pos_labels[motor_lat_key] = pos_lat
        self.pos_labels[motor_vert_key] = pos_vert
        
        hbox_pos.addWidget(pos_lat)
        hbox_pos.addWidget(pos_vert)
        vbox.addLayout(hbox_pos)
        
        # Boutons Zero
        hbox_zero = QHBoxLayout()
        zero_lat = QPushButton('Zero Lat')
        zero_lat.setStyleSheet("font: bold 8pt")
        zero_lat.clicked.connect(lambda: self.setZero(motor_lat_key))
        zero_vert = QPushButton('Zero Vert')
        zero_vert.setStyleSheet("font: bold 8pt")
        zero_vert.clicked.connect(lambda: self.setZero(motor_vert_key))
        hbox_zero.addWidget(zero_lat)
        hbox_zero.addWidget(zero_vert)
        vbox.addLayout(hbox_zero)
        
        # Bouton STOP local
        stop_button = QPushButton('STOP')
        stop_button.setStyleSheet("background-color: red; font: bold 8pt")
        stop_button.clicked.connect(lambda: self.stopTilt(motor_lat_key, motor_vert_key))
        vbox.addWidget(stop_button)
        
        group.setLayout(vbox)
        return group
        
    def moveMotor(self, motor_key, direction):
        """Déplace un moteur"""
        motor_num = self.motors[motor_key]
        jog_value = self.jogSteps[motor_key].value()
        
        # Appliquer l'inversion si nécessaire
        if self.inv[motor_key]:
            direction = -direction
            
        move_value = direction * jog_value
        
        #print(f"Mouvement moteur {motor_num}: {move_value} steps")
        self.rack.rmove(motor_num, int(move_value))
        
        # Mise à jour immédiate de la position
        QtCore.QTimer.singleShot(200, lambda: self.updatePosition(motor_key))
        
    def setZero(self, motor_key):
        """Remet le compteur à zéro"""
        motor_num = self.motors[motor_key]
        self.rack.setzero(motor_num)
        #print(f"Moteur {motor_num} remis à zéro")
        QtCore.QTimer.singleShot(100, lambda: self.updatePosition(motor_key))
        
    def stopTilt(self, motor_lat_key, motor_vert_key):
        """Arrête les deux moteurs d'un tilt"""
        self.rack.stopMotor(self.motors[motor_lat_key])
        self.rack.stopMotor(self.motors[motor_vert_key])
        # print(f"Tilt arrêté: moteurs {self.motors[motor_lat_key]} et {self.motors[motor_vert_key]}")
        
    def stopAllMotors(self):
        """Arrête tous les moteurs"""
        for motor_num in self.motors.values():
            self.rack.stopMotor(motor_num)
        #print("Tous les moteurs arrêtés")
        
    def updatePosition(self, motor_key):
        """Met à jour l'affichage de la position"""
        try:
            motor_num = self.motors[motor_key]
            pos = self.rack.position(motor_num)
            self.pos_labels[motor_key].setText(f"{pos:.1f}")
        except Exception as e:
            print(f"Erreur lecture position moteur {motor_key}: {e}")
            self.pos_labels[motor_key].setText("Error")
            
    def startThread2(self):
        """Démarre les threads d'affichage des positions"""
        for motor_key in self.motors.keys():
            thread = PositionThread(self.rack, self.motors[motor_key])
            thread.POS.connect(lambda pos, mk=motor_key: self.updatePositionFromThread(mk, pos))
            self.threads[motor_key] = thread
            thread.start()
            time.sleep(0.1)
            
    def updatePositionFromThread(self, motor_key, pos):
        """Met à jour la position depuis le thread"""
        try:
            self.pos_labels[motor_key].setText(f"{pos:.1f}")
            self.pos_labels[motor_key].setStyleSheet("font: bold 10pt; color: green")
        except Exception as e:
            print(f"Erreur mise à jour position {motor_key}: {e}")
            
    def closeEvent(self, event):
        """Fermeture de la fenêtre"""
        # Arrêt des threads
        for thread in self.threads.values():
            thread.stopThread()
        time.sleep(0.2)
        
        # Fermeture de la connexion
        # try:
        #     self.rack.stopConnexion()
        # except:
        #     pass
        self.isWinOpen = False 
        event.accept()


class PositionThread(QtCore.QThread):
    """Thread pour afficher les positions en temps réel"""
    POS = pyqtSignal(float)
    
    def __init__(self, rack, motor_num, parent=None):
        super(PositionThread, self).__init__(parent)
        self.rack = rack
        self.motor_num = motor_num
        self.stop = False
        
    def run(self):
        while not self.stop:
            try:
                pos = self.rack.position(self.motor_num)
                self.POS.emit(pos)
                time.sleep(0.2)
                #print(pos)
            except Exception as e:
                print(f"Erreur thread position moteur {self.motor_num}: {e}")
                time.sleep(1)
                
    def stopThread(self):
        self.stop = True


if __name__ == '__main__':
    
    appli = QApplication(sys.argv)
    
    # Configuration pour 4 moteurs sur un rack NewFocus
    widget = WIDGET4MOTEURS(
        IP='10.0.2.60',
        host=0,
        motor1='1',  # Moteur latéral tilt 1
        motor2='2',  # Moteur vertical tilt 1
        motor3='4',  # Moteur latéral tilt 2
        motor4='3',  # Moteur vertical tilt 2
        nomWin='4 Moteurs NewFocus P2 ',
        nomTilt1='Tilt Spherique P2',
        nomTilt2='Tilt Miroir P2',
        jogValue=100,
        invLat1=False,
        invVert1=False,
        invLat2=False,
        invVert2=False
    )
    
    widget.show()
    widget.startThread2()
    
    appli.exec()
