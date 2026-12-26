"""Loopback-only, stateless estimate service."""
import csv
import io
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from model import calculate, _number, _text
from workbook import export

ROOT = Path(__file__).parent
DEMO = (ROOT / 'demo.json').read_bytes()
FIELDS = 'name price wage date source'.split()


def sample():
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, delimiter=';', extrasaction='ignore')
    writer.writeheader()
    writer.writerows(json.loads(DEMO)['works'])
    return out.getvalue().encode('utf-8-sig')


def prices(raw):
    try:
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), delimiter=';', strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError
        items = []
        names = set()
        for row in reader:
            if None in row or not all(row.values()) or len(items) >= 100:
                raise ValueError
            row = {k: v.strip() for k, v in row.items()}
            if not all(row.values()) or row['name'] in names:
                raise ValueError
            for key in ("name", "source"):
                _text(row, key, key)
            names.add(row['name'])
            if date.fromisoformat(row['date']).isoformat() != row['date']:
                raise ValueError
            for key in ('price', 'wage'):
                value = row[key].replace(',', '.')
                _number({key: value}, key, key)
                row[key] = value
            items.append(row)
        if not items:
            raise ValueError
        return {'prices': items}
    except (ValueError, InvalidOperation, csv.Error):
        raise ValueError('Проверьте CSV по образцу. Нужны уникальные работы, цены и даты ГГГГ-ММ-ДД.')


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime='application/json', status=200):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        port = self.server.server_port
        host = self.headers.get('Host')
        return host in (f'localhost:{port}', f'127.0.0.1:{port}') and self.headers.get('Origin', 'http://' + host) == 'http://' + host

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == '/':
            return self.reply((ROOT / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        if self.path == '/demo':
            return self.reply(DEMO)
        if self.path == '/sample.csv':
            return self.reply(sample(), 'text/csv; charset=utf-8')
        self.send_error(404)

    def do_POST(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path not in ('/calculate', '/excel', '/prices'):
            return self.send_error(404)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 512000:
                raise ValueError('Ожидается файл до 512 КБ.')
            body = self.rfile.read(size)
            if self.path == '/prices':
                return self.reply(prices(body))
            data = json.loads(body)
            result = calculate(data)
            if self.path == '/calculate':
                return self.reply(result)
            if any('демо' in w['source'].lower() for w in data['works']):
                data['demo'] = True
            return self.reply(export(data, result), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            self.reply({'error':'Неверный формат данных'}, status=400)
        except ValueError as exc:
            self.reply({'error':str(exc)}, status=400)


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 8765), Handler) as server:
        print('http://127.0.0.1:8765', flush=True)
        server.serve_forever()
