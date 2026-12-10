"""
Servidor HTTP local (librería estándar, sin Flask).

    python run.py                -> http://127.0.0.1:5000
    python run.py --port 8000

Responsable: INTEGRANTE 4.
"""
import argparse
import json
import mimetypes
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
from app.controlador.rutas import api

VISTA = Path(__file__).resolve().parent / 'app' / 'vista'

class Handler(BaseHTTPRequestHandler):
    def enviar(self, status, body, tipo):
        self.send_response(status)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, d):
        self.enviar(status, json.dumps(d, ensure_ascii=False).encode(), 'application/json; charset=utf-8')

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path.startswith('/api/'):
            self.json(*api('GET',path)); return
        if path == '/':
            f = VISTA / 'templates/index.html'
        elif path.startswith('/static/'):
            root = (VISTA/'static').resolve()
            f = (root/path.removeprefix('/static/')).resolve()
            if not f.is_relative_to(root):
                self.send_error(404); return
        else:
            self.send_error(404); return
        if not f.is_file():
            self.send_error(404); return
        self.enviar(200,f.read_bytes(),mimetypes.guess_type(f.name)[0] or 'application/octet-stream')

    def do_POST(self):
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0 <= n <= 100000:
                raise ValueError('Petición demasiado grande')
            d = json.loads(self.rfile.read(n)) if n else {}
            if not isinstance(d,dict):
                raise ValueError('Se espera un objeto JSON')
        except (ValueError, UnicodeError) as e:
            self.json(400, {'ok':False,'errores':[str(e)]}); return
        self.json(*api('POST',urlsplit(self.path).path,d))

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=5000); p.add_argument('--no-browser',action='store_true'); a=p.parse_args()
    with ThreadingHTTPServer((a.host,a.port),Handler) as srv:
        url=f'http://127.0.0.1:{a.port}'
        print(f'Urgencias 3D: {url}',flush=True)
        if not a.no_browser: threading.Timer(.5,lambda:webbrowser.open(url)).start()
        try: srv.serve_forever()
        except KeyboardInterrupt: pass
