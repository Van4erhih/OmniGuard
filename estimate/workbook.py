"""Generate an editable workbook with cached values for simple viewers."""
from io import BytesIO

import xlsxwriter


def export(data, result):
    stream = BytesIO()
    book = xlsxwriter.Workbook(stream, dict(in_memory=True, strings_to_formulas=False,
                                            strings_to_urls=False))
    sheet = book.add_worksheet('Смета')
    sheet.hide_gridlines(2)
    sheet.freeze_panes(8, 2)
    sheet.set_landscape()
    sheet.set_paper(8)
    sheet.fit_to_pages(1, 0)
    sheet.repeat_rows(0, 7)
    for i, width in enumerate([26, 15, 14, 25, 10, 14, 12, 14, 14, 15, 14, 14, 14, 15, 17, 15, 30]):
        sheet.set_column(i, i, width)

    def style(bg, fg, fmt='General', bold=False):
        return book.add_format(dict(bg_color=bg, font_color=fg, bold=bold,
                                    valign='vcenter', text_wrap=True, num_format=fmt))

    head = style('#173244', '#FFFFFF', bold=True)
    note = style('#FFF0CE', '#764A07')
    text = style('#EFF6FF', '#124CA0')
    entry = style('#EFF6FF', '#124CA0', '0.00####')
    calc = style('#ECF8F3', '#105D50', '#,##0.00')
    total = style('#105D50', '#FFFFFF', '#,##0.00', True)
    sheet.merge_range('A1:Q1', 'OmniGuard   /   ' + data['room'], head)
    sheet.set_row(0, 32)
    demo = data['demo'] or any('демо' in w['source'].lower() for w in data['works'])
    sheet.merge_range('A2:Q2', 'ДЕМО • Все цены и параметры условны. Это не нормативы.' if demo
                      else 'Расчёт по данным мастера • Сверьте цены и единицы перед закупкой.', note)
    sheet.write_row('A4', ['Длина, м', 'Ширина, м', 'Высота, м', 'Проёмы, м²', 'Стены, м²', 'Пол, м²'], head)
    sheet.set_row(3, 32)
    sheet.write_row('A5', [float(data[k]) for k in ('length','width','height','openings')], entry)
    sheet.write_formula('E5', '=ROUND(2*(A5+B5)*C5-D5,2)', calc, result['walls'])
    sheet.write_formula('F5', '=ROUND(A5*B5,2)', calc, result['floor'])
    sheet.merge_range('A7:Q7', 'Синим выделен ввод, зелёным — расчёт. Площадь потолка равна площади пола. Проёмы вычтены только из стен.', note)
    sheet.write_row('A8', ['Работа','Поверхность','Площадь, м²','Материал','Ед.','Расход на м²',
                           'Запас, %','С запасом, ед.','₽ за ед.','Материал, ₽','Чел.·ч на м²',
                           'Чел.·ч','₽ за час','Труд, ₽','Итого, ₽','Дата цены','Источник'], head)
    sheet.set_row(7, 36)
    surfaces = {'walls':'Стены','floor':'Пол','ceiling':'Потолок'}
    for n, (w, r) in enumerate(zip(data['works'], result['rows']), 9):
        sheet.set_row(n-1, 46)
        for col, key in zip('ADEPQ', ['name','material','unit','date','source']):
            sheet.write_string(f'{col}{n}', w[key], text)
        sheet.write(f'B{n}', surfaces[w['surface']], text)
        for col, key in zip('FGIKM', ['rate','waste','price','hours','wage']):
            sheet.write(f'{col}{n}', float(w[key]), entry)
        for col, key, formula in [
            ('C','area',f'IF(B{n}="Стены",$E$5,$F$5)'),
            ('H','qty',f'ROUND(C{n}*F{n}*(1+G{n}/100),2)'),
            ('J','cost',f'ROUND(H{n}*I{n},2)'),
            ('L','time',f'ROUND(C{n}*K{n},2)'),
            ('N','labor',f'ROUND(L{n}*M{n},2)'),
            ('O','total',f'ROUND(J{n}+N{n},2)')]:
            sheet.write_formula(f'{col}{n}', '=' + formula, calc, r[key])
    sheet.data_validation(f'B9:B{n}', dict(validate='list', source=list(surfaces.values())))
    sheet.merge_range(f'A{n+1}:I{n+1}', 'Всего по комнате', total)
    for col, key in zip('JLNO', ['cost','time','labor','total']):
        sheet.write_formula(f'{col}{n+1}', f'=ROUND(SUM({col}9:{col}{n}),2)', total, result[key])
    sheet.merge_range(f'A{n+3}:Q{n+3}', 'Расход указан на все слои. Запас увеличивает только количество материала. Объёмы, часы и суммы округлены до сотых на каждом этапе.', note)
    sheet.merge_range(f'A{n+4}:Q{n+4}', 'Итог включает материалы и труд. Доставка и округление до целых упаковок не учтены.', note)
    book.close()
    return stream.getvalue()
