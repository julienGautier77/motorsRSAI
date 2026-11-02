import socket as _socket
import time
server_host = '10.0.4.50'
serverPort = 50008

def get_laser_info(name):
    clientSocket =_socket.socket(_socket.AF_INET,_socket.SOCK_STREAM)
    clientSocket.settimeout(5)
    clientSocket.connect((server_host,serverPort))
    message = name
    clientSocket.sendall(message.encode())
    info = clientSocket.recv(512).decode().split(';')
    # print(info)
    lambda_status = info[1]
    densite = bin(int(info[0],16))[2:].zfill(8)
    listDensite = [int(bit) for bit in densite]
    clientSocket.close()

    allDO = int( sum(listDensite[0:6])  )

    return {'laser'   : name,
            'lambda'  : float(lambda_status),
            'bloqueur': bool(listDensite[7]),
            'DO01'    : bool(listDensite[6]),
            'DO03'    : bool(listDensite[5]),
            'DO06'    : bool(listDensite[4]),
            'DO1'     : bool(listDensite[3]),
            'DO2'     : bool(listDensite[2]),
            'DO3'     : bool(listDensite[1]),
            'DO4'     : bool(listDensite[0]),
            'allDO'   : bool(allDO)
            }

if __name__ == "__main__":

    P1 = get_laser_info('P1')
    P2 = get_laser_info('P2')

    print(P1)
    print(P2)
