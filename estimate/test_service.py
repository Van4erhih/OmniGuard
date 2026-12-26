"""Independent checks for the demo, CSV contract and actual XLSX contents."""
import io
import json
import unittest
import xml.etree.ElementTree as ET
import zipfile

from model import calculate
from server import DEMO, prices, sample
from workbook import export


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO)

    def test_demo_bill(self):
        self.assertTrue(self.data['demo'])
        bill = calculate(self.data)
        self.assertEqual((bill['walls'], bill['floor']), (44, 20))
        self.assertEqual([r['qty'] for r in bill['rows']], [5.54, 12.1])
        self.assertEqual((bill['cost'], bill['time'], bill['labor'], bill['total']),
                         (6276, 16.72, 11352, 17628))

    def test_sample_round_trip(self):
        imported = prices(sample())['prices']
        self.assertEqual(len(imported), len(self.data['works']))
        for row, work in zip(imported, self.data['works']):
            for key in ('name', 'source', 'date'):
                self.assertEqual(row[key], work[key])
            for key in ('price', 'wage'):
                self.assertEqual(float(row[key]), work[key])

    def test_csv_local_numbers_and_quoted_source(self):
        csv = 'name;price;wage;date;source\nПол;30,45;600;2024-02-29;"Прайс; май"'
        row = prices(csv.encode())['prices'][0]
        self.assertEqual(float(row['price']), 30.45)
        self.assertEqual(row['source'], 'Прайс; май')

    def test_csv_rejects_invalid_input(self):
        header = 'name;price;wage;date;source\n'
        row = 'Пол;30;600;2024-02-29;Прайс\n'
        for body in ('', row * 2, row.replace('2024', '2025'), row.replace('30', '-1'),
                     row.replace('600', '1000001'), row.replace('600', '0.1234567'), row.replace('600', 'NaN'), row.replace('Прайс', '')):
            with self.subTest(body=body), self.assertRaises(ValueError):
                prices((header + body).encode())

    def test_workbook_formulas_and_text(self):
        source = '=1+2'
        self.data['works'][0]['source'] = source
        body = export(self.data, calculate(self.data))
        self.assertIsInstance(body, bytes)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertIsNone(archive.testzip())
            strings = ET.fromstring(archive.read('xl/sharedStrings.xml'))
            values = [''.join(s.itertext()) for s in strings]
            self.assertIn(source, values)
            formulas = []
            text = []
            for name in archive.namelist():
                if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                    for cell in ET.fromstring(archive.read(name)).iterfind('.//{*}c'):
                        if cell.get('t') == 's':
                            text.append(values[int(cell.findtext('{*}v'))])
                        if cell.find('{*}f') is not None:
                            formulas.append(cell)
            self.assertIn(source, text)
            self.assertTrue(any('демо' in item.lower() for item in text))
            self.assertFalse(any('1+2' == c.findtext('{*}f') for c in formulas))
            self.assertTrue(any(float(c.findtext('{*}v')) == 17628 for c in formulas))
            expressions = {c.get('r'): c.findtext('{*}f') for c in formulas}
            self.assertEqual(expressions['H9'], 'ROUND(C9*F9*(1+G9/100),2)')
            self.assertEqual(expressions['N10'], 'ROUND(L10*M10,2)')
            self.assertEqual(expressions['O11'], 'ROUND(SUM(O9:O10),2)')
