# motorsRSAI (ex serveurRSAI_ZMQ)
Interfaces (clients) for RSAI motors with ZMQ 

## Server
The ZMQ motor server (`zmq_server_RSAI.py`, Firebird access, PilMotTango.dll)
is now in its own repository **serveurMoteurZMQ** (runs on the Motor-Server 10.0.1.57).
This repository keeps the clients: `zmq_client_RSAI.py` and the motor interfaces.
The protocol is shared: a change in `zmq_client_RSAI.py` may need one in the server.
