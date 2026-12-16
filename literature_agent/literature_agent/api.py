"""Small synchronous REST adapter. Configuration and endpoints stay server-owned."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
from urllib.parse import urlsplit


def create_server(agent, host=None, port=None):
    host = agent.settings.api_host if host is None else host
    port = agent.settings.api_port if port is None else port
    token = os.getenv(agent.settings.api_key_env, '')
    if host not in ('127.0.0.1', 'localhost', '::1') and not token:
        raise ValueError('Non-loopback binding requires a configured API token')
    gate = threading.BoundedSemaphore(agent.settings.workers)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def log_message(self, fmt, *args): pass  # Never log request contents/credentials.

        def send_json(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            if token and not hmac.compare_digest(self.headers.get('Authorization', '').encode(), ('Bearer ' + token).encode()):
                self.send_json(401, {'error': 'Unauthorized'})
                return False
            return True

        def do_GET(self):
            if not self.authorized(): return
            path = urlsplit(self.path).path
            try:
                if path == '/health': return self.send_json(200, {'status': 'ok', 'model_configured': agent.model is not None})
                parts = path.strip('/').split('/')
                if len(parts) == 3 and parts[:2] == ['v1', 'runs']:
                    return self.send_json(200, agent.store.events(parts[2]))
                if len(parts) == 3 and parts[:2] in (['v1', 'reports'], ['v1', 'evidence']):
                    return self.send_json(200, agent.store.get('report' if parts[1] == 'reports' else 'evidence', parts[2]))
                self.send_json(404, {'error': 'Not found'})
            except KeyError: self.send_json(404, {'error': 'Not found'})
            except ValueError as exc: self.send_json(400, {'error': str(exc)})

        def do_POST(self):
            if not self.authorized(): return
            if not gate.acquire(blocking=False): return self.send_json(429, {'error': 'Server busy; retry later'})
            try:
                if self.headers.get('Transfer-Encoding'): raise ValueError('Chunked requests are unsupported')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 1_000_000:
                    return self.send_json(413, {'error': 'Expected JSON body of 1–1000000 bytes'})
                if self.headers.get_content_type() != 'application/json':
                    return self.send_json(415, {'error': 'Use application/json'})
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict): raise ValueError('Body must be an object')
                path = urlsplit(self.path).path
                fields = {'/v1/search': {'query'}, '/v1/verify': {'claim', 'dry_run'}, '/v1/batch': {'claims', 'dry_run'},
                          '/v1/requirements': {'relation', 'simulation_config'}, '/v1/prepare': {'relation', 'dry_run', 'simulation_config'},
                          '/v1/export-simulation': {'report', 'simulation_config'}}
                fields['/v1/prepare-batch'] = {'relations', 'dry_run', 'simulation_config'}
                if path not in fields: return self.send_json(404, {'error': 'Not found'})
                if set(data) - fields[path]: raise ValueError('Unexpected request fields')
                if path == '/v1/search': result = agent.search(data.get('query'))
                elif path == '/v1/verify': result = agent.verify(data.get('claim'), dry_run=data.get('dry_run', False))
                elif path == '/v1/requirements': result = agent.requirements(data.get('relation'), simulation_config=data.get('simulation_config'))
                elif path == '/v1/prepare': result = agent.prepare_simulation(data.get('relation'), dry_run=data.get('dry_run', False), simulation_config=data.get('simulation_config'))
                elif path == '/v1/prepare-batch':
                    result = {'reports': agent.prepare_batch(data.get('relations'), dry_run=data.get('dry_run', False), simulation_config=data.get('simulation_config'))}
                elif path == '/v1/export-simulation':
                    from .simulator import export_simulator_input
                    result = {'simulator_input': export_simulator_input(data.get('report'), data.get('simulation_config'))}
                else: result = {'reports': agent.batch(data.get('claims'), dry_run=data.get('dry_run', False))}
                self.send_json(200, result)
            except (ValueError, TypeError) as exc: self.send_json(400, {'error': str(exc)})
            except Exception: self.send_json(500, {'error': 'Internal processing error; inspect local service'})
            finally: gate.release()

    return ThreadingHTTPServer((host, port), Handler)


def serve(agent):
    server = create_server(agent)
    try: server.serve_forever()
    finally: server.server_close()
