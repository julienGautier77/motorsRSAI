#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Widget showing for P1, P2 and P3 : blocker state, lambda and sum of the densities
"""
import sys
import threading
from PyQt6.QtWidgets import QApplication, QWidget, QGridLayout, QLabel
from PyQt6.QtCore import Qt, QThread, pyqtSignal
import qdarkstyle
from getLaserConfig import get_laser_info

LASERS = ['P1', 'P2', 'P3']
DENSITIES = {'DO01': 0.1, 'DO03': 0.3, 'DO06': 0.6, 'DO1': 1, 'DO2': 2, 'DO3': 3, 'DO4': 4}
REFRESH_S = 2


def sum_densities(info):
    return sum(value for key, value in DENSITIES.items() if info[key])


class LaserConfigThread(QThread):
    '''
    thread to read the laser config without blocking the GUI
    '''
    signalInfo = pyqtSignal(str, object)  # laser name, dict from get_laser_info or None if error

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stopEvent = threading.Event()

    def run(self):
        while not self.stopEvent.is_set():
            for name in LASERS:
                if self.stopEvent.is_set():
                    return
                try:
                    self.signalInfo.emit(name, get_laser_info(name))
                except (OSError, ValueError, IndexError) as e:
                    print(f'error reading {name}: {e}')
                    self.signalInfo.emit(name, None)
            self.stopEvent.wait(REFRESH_S)

    def stop(self):
        self.stopEvent.set()
        self.wait()


class LaserConfigWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Laser config')
        self.setStyleSheet(qdarkstyle.load_stylesheet(qt_api='pyqt6'))
        self.bloqueurLabels = {}
        self.lambdaLabels = {}
        self.densiteLabels = {}

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(1)
        for col, title in enumerate(['', 'Bloqueur', 'Lambda', 'Somme DO']):
            grid.addWidget(self._label(title), 0, col)

        for row, name in enumerate(LASERS, start=1):
            self.bloqueurLabels[name] = self._label()
            self.lambdaLabels[name] = self._label()
            self.densiteLabels[name] = self._label()
            grid.addWidget(self._label(name, bold=True), row, 0)
            grid.addWidget(self.bloqueurLabels[name], row, 1)
            grid.addWidget(self.lambdaLabels[name], row, 2)
            grid.addWidget(self.densiteLabels[name], row, 3)

        self.thread = LaserConfigThread(self)
        self.thread.signalInfo.connect(self.updateLaser)
        self.thread.start()

    def _label(self, text='--', bold=False):
        label = QLabel(text)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumWidth(80)
        if bold:
            label.setStyleSheet('font-weight: bold')
        return label

    def updateLaser(self, name, info):
        if info is None:  # no stale value displayed if the server does not answer
            self.bloqueurLabels[name].setText('--')
            self.bloqueurLabels[name].setStyleSheet('')
            self.lambdaLabels[name].setText('--')
            self.densiteLabels[name].setText('--')
            return
        if info['bloqueur']:  # bit at 1 : blocker closed
            self.bloqueurLabels[name].setText('Fermé')
            self.bloqueurLabels[name].setStyleSheet('background-color: green; color: white; font-weight: bold')
        else:
            self.bloqueurLabels[name].setText('Ouvert')
            self.bloqueurLabels[name].setStyleSheet('background-color: red; color: white; font-weight: bold')
        self.lambdaLabels[name].setText(f"{info['lambda']:.2f}")
        self.densiteLabels[name].setText(f'{sum_densities(info):.1f}')

    def closeEvent(self, event):
        self.thread.stop()
        event.accept()


if __name__ == "__main__":
    appli = QApplication(sys.argv)
    e = LaserConfigWidget()
    e.show()
    appli.exec()
