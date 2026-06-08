from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


PORTA = 8090
ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if self.path == "/":
            self.path = "/pagina-web-mqtt.html"
        super().do_GET()


if __name__ == "__main__":
    print("Pagina web local: http://127.0.0.1:{}/".format(PORTA))
    ThreadingHTTPServer(("127.0.0.1", PORTA), Handler).serve_forever()
