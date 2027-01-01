# Warning: This could get your IP banned on aurorachat (I do not approve of illegal use though)

import threading

from flask import Flask, request, make_response, redirect
from flask_sock import Sock
from simple_websocket import Client, ConnectionClosed
import requests

PORT = 5992

#AURORA_HOST = "googtendo.org"
AURORA_HOST="localhost"
AURORA_HTTP_PORT = "7080"
AURORA_WS_PORT = "7071"

AURORA_HTTP_URL = f"http://{AURORA_HOST}:{AURORA_HTTP_PORT}/"
AURORA_WS_URL = f"ws://{AURORA_HOST}:{AURORA_WS_PORT}/"

app = Flask(__name__)
sock = Sock(app)


class AuroraConnection:
    def __init__(self):
        self.websocket = Client.connect(AURORA_WS_URL)
        self.running = True
        self._close_lock = threading.Lock()

    def send_raw(self, raw):
        self.websocket.send(raw)

    def receive(self):
        return self.websocket.receive()

    def close(self):
        with self._close_lock:
            if not self.running:
                return
            self.running = False

        if self.websocket.connected:
            try:
                self.websocket.close()
            except ConnectionClosed:
                pass


@sock.route("/")
def websocket_proxy(ws):
    aurora = AuroraConnection()

    def aurora_reader():
        try:
            while aurora.running:
                message = aurora.receive()
                if message is not None:
                    ws.send(message)
        except ConnectionClosed as e:
            if aurora.running:
                print("Aurora WebSocket closed:", e)
        except Exception as e:
            print("Aurora WebSocket reader error:", e)
        finally:
            aurora.close()
            try:
                ws.close()
            except Exception as e:
                print("Browser WebSocket close error:", e)

    reader_thread = threading.Thread(target=aurora_reader, daemon=True)
    reader_thread.start()

    try:
        while True:
            message = ws.receive()
            if message is None:
                break

            command = message.split("|", 1)[0]
            print("WS->AURORA command:", repr(command))
            aurora.send_raw(message
                            .replace("127.0.0.1", AURORA_HOST)
                            .replace(str(PORT), AURORA_HTTP_PORT))
    except Exception as e:
        print("Browser WebSocket error:", e)
    finally:
        aurora.close()

@app.get("/")
def index():
    return redirect("/web/")

@app.route("/<path:path>", methods=["GET", "QUERY", "HEAD", "POST", "PUT", "DELETE", "CONNECT", "OPTIONS", "TRACE"])
def main(path):
    r = requests.request(request.method,
                            AURORA_HTTP_URL
                            + ("" if AURORA_HTTP_URL.endswith("/") else "/") # add trailing slash
                            + path,
                            headers=request.headers,
                            data=request.get_data()
                        )
    print(r.text)
    if "Content-Type" in r.headers and r.headers["Content-Type"].startswith("text"):
        response = make_response(r.text
                                 .replace(AURORA_HOST, "127.0.0.1")
                                 .replace(AURORA_WS_PORT, str(PORT)))
    else:
        response = make_response(r.content)
    response.headers = r.headers
    return response

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=PORT,
        threaded=True
    )
