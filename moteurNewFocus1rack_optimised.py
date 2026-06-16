# -*- coding: utf-8
""" Control des moteurs NewFocus
protocole TC/IP
python 3.X and PyQt6
@author: Gautier julien loa
Created on Wed Feb 28 11:59:41 2018
"""
#%% import
import socket
import time
from PyQt6.QtCore import QSettings,QMutex
import logging



class MOTORNEWFOCUS():
    
    def __init__(self, IP='10.0.32.63',hostNumber=0,parent=None):

        super(MOTORNEWFOCUS, self).__init__()
        self.hostNumber = hostNumber
        
        if self.hostNumber !=0:
            self.numMoteur = self.hostNumber + '>' + self.numMoteur   # ajout de l host poiur les controleurs en cascade avec meme add IP
        
        self.ip= IP 
        self.port = 23
        self.bufferSize = 1024
        self.mutex1 = QMutex()
        self.socket1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try :
         self.socket1.connect((self.ip, self.port))
        
        except Exception as e: 
            print('connexion newFocus error IP',e )
        try :
            self.socket1.send(('*IDN?'+'\n').encode())
            nameFocus = self.socket1.recv(self.bufferSize) # il faut lire 2 fois la premier fois qu on lit ???
            nameFocus = self.socket1.recv(self.bufferSize)
            
            print('newfocus connected @',self.ip,nameFocus.decode())
        except Exception as e: 
            print('connexion newFocus error IP',e )


    def stopConnexion(self):
        print('stop new Focus')
        try :
            self.socket1.close()
        except Exception as e:
            print(e)

    def sendMessage(self, msg):
        print('message send', msg) 
        self.mutex1.lock()   
        try:
            self.socket1.send(msg.encode())
            time.sleep(0.5)  # Délai pour laisser le contrôleur traiter
        finally:
            self.mutex1.unlock()
        return 'ok'
            
    def querry(self, msg):
        self.mutex1.lock()
        try:
            self.socket1.send(msg.encode())
            pos = self.socket1.recv(self.bufferSize)  # ? Maintenant protégé
            pos1 = pos.decode('latin').strip()
            pos = pos1.split('>')[-1]
            return pos
        finally:
            self.mutex1.unlock()

    def position (self,numMoteur):
        """
        position (motor) : donne la position de motor
        """
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur   # ajout de l host poiur les controleurs en cascade avec meme add IP
        msg= (numMoteur+'TP?'+'\r'+'\n')
        
        pos = self.querry(msg=msg)
        
        if pos=='' or  " " in pos : #isinstance(pos,str) :
            pos = 123456789
        time.sleep(0.1)
        return (float(pos))


    def allPosition (self):
        """
        position (motor) : donne la position des 4  motor
        """
        pos=[]
        for i in range(1,5):
            numMoteur =str(i)
            if self.hostNumber !=0:
                numMoteur = self.hostNumber + '>' + numMoteur   # ajout de l host poiur les controleurs en cascade avec meme add IP
            msg= (numMoteur+'TP?'+'\r'+'\n')
            
            pos.append(self.querry(msg=msg))
        print('position all',pos)    
        try :
            pos=[float(x) for x in pos]  
        except Exception as e:
            print(e)
            pos=[11111,22222,3333,4444]    
        return (pos)


    def stopMotor(self,numMoteur): # stop le moteur motor
        """stopMotor(motor): stop le moteur motor
        """
        
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur
        msg = (numMoteur+'ST'+'\r'+'\n')
        a= self.sendMessage(msg=msg)
        print ("stop", self.moteurname,a )
        print (self.moteurname, "stopped @", self.position())

    def move(self,numMoteur,pos,vitesse=10000): 
        """
        move(motor,pos): mouvement absolu du moteur (motor) a la position pos 
        """
        
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur

        print (numMoteur,"position before ",self.position(),"(step)")
       
        #self.socket.send((self.numMoteur+'PA'+str(pos) +'\n').encode())
        msg = numMoteur+'PA'+str(pos) +'\r' +'\n'
        a=self.sendMessage(msg=msg)
        print (numMoteur, "absolu move  to",pos,"(step)",a)
        #tx='motor ' +self.moteurname +'  absolute move to ' + str(pos) + ' step  ' + '  position is :  ' + str(self.position())
       

    def rmove(self,numMoteur,posrelatif,vitesse=10000):
        """
        rmove(motor,posrelatife): : mouvement relatif du moteur (motor) a la position posrelatif 
        """
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur
        # posActuel = self.position(numMoteur)
        # print (time.strftime("%A %d %B %Y %H:%M:%S"))
        # print (numMoteur,"position before ",posActuel,"(step)")
        
        #self.socket.send((self.numMoteur+'PR'+str(int(posrelatif)) +'\n').encode())
        msg = numMoteur+'PR'+str(int(posrelatif)) +'\r' +'\n'
        a= self.sendMessage(msg=msg)
        print (numMoteur , "relative move of",posrelatif,"(step)",a)
        time.sleep(0.1)
        #tx='motor ' +self.moteurname +' rmove  of ' + str(posrelatif) + ' step  ' + '  position is :  ' + str(self.position())

        


    def setzero(self,numMoteur):
        """
        setzero(motor):Set Zero
        """
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur
        #self.socket.send((self.numMoteur+'DH'+'\n').encode())
        msg = numMoteur+'DH' +'\r'+'\n'
        a= self.sendMessage(msg=msg)
        print (time.strftime("%A %d %B %Y %H:%M:%S"))
        print (numMoteur,"set to zero",a)
       
    def setvelocity(self,numMoteur,v=2000):
        """
        setvelocity(motor,velocity): Set Velocity en step/s
        """
        if self.hostNumber !=0:
            numMoteur = self.hostNumber + '>' + numMoteur
        if v>2001:
            print ("speed Too Hight !!!")
        else:
            v1 = int(v)
            msg = numMoteur+'VA'+str(v) +'\r' +'\n'
            self.sendMessage(msg=msg)
            #self.socket.send((self.numMoteur+'VA'+str(v)+'\n')).encode()
            print ("velocity of",numMoteur,"set to",str(v))
        return v1

    def getStepValue(self): 
        # for rsai compatibility
        return 1
    def getButLogPlusValue(self):
    
        return 99999999999999999999999999999999999999

    def getButLogMoinsValue(self):
        return -999999999999999999999999999999999999999
    
    def getName(self):
        return str(self.moteurname)
    def etatMotor(self):
        return 'ok'

if __name__ == "__main__":
    print("test")
    # a = MOTORNEWFOCUS(numMoteur=1,hostNumber=2,IP='10.0.32.62')
    # print(a.position())
    # time.sleep(1)
    b = MOTORNEWFOCUS(IP='10.0.4.86',hostNumber=0)
    numMoteur='1'
    print('2',b.allPosition())
    b.rmove(numMoteur,-1000)
    # #
    
    print('2',b.allPosition())
    # time.sleep(1)
    b.rmove('3',-100)
    print('2',b.allPosition())
    
    # b = MOTORNEWFOCUS(numMoteur=4,hostNumber=2,IP='10.0.32.62')
    # print(b.position())
    # #startConnexion()
