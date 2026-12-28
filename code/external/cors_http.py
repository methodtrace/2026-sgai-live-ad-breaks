"""Static file server with CORS (Access-Control-Allow-Origin: *) and no caching, for the external live source.
usage: python3 cors_http.py PORT DIR"""
import http.server, sys, functools
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()
    def log_message(self, *a): pass
port = int(sys.argv[1]); d = sys.argv[2]
http.server.ThreadingHTTPServer(('0.0.0.0', port), functools.partial(H, directory=d)).serve_forever()
