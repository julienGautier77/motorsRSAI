import requests
import time
# ip = 'http://10.0.3.120'
# session = requests.Session()
# try:
#     rep = session.get(f"{ip}/A?state=OFF")
#     print(rep.text)
# except requests.exceptions.RequestException as e:
#     print(e)
    
# session.close()

class BLOQUEUR():
    def __init__(self, ip = 'http://10.0.3.120'):
        super().__init__()
        self.session = requests.Session()
        self.ip = ip 
    def bloqAOff(self):
        try:
            self.session.get(f"{self.ip}/A?state=ON")
        except requests.exceptions.RequestException as e:
            print(e)
    def bloqAOn(self):
        try:
            self.session.get(f"{self.ip}/A?state=OFF")
        except requests.exceptions.RequestException as e:
            print(e)
    def close(self):
        self.session.close()

if __name__ == '__main__':
     blo = BLOQUEUR(ip='http://10.0.3.125')
     blo.bloqAOn()
     time.sleep(5)
     blo.bloqAOff()
     blo.close()