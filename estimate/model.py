"""Расчёт отделки одной прямоугольной комнаты. Все ставки вводит мастер."""
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext


def _round(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _number(data, key, label, maximum=1_000_000):
    raw = str(data.get(key, "")).strip()
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", raw) or Decimal(raw) > maximum:
        raise ValueError(f"{label} — введите число от 0 до {maximum}, до 6 знаков после точки.")
    return Decimal(raw)


def _text(data, key, label):
    value = data.get(key)
    if (not isinstance(value, str) or not value.strip() or len(value) > 250
            or not value.isprintable()):
        raise ValueError(f"{label} — заполните одной строкой до 250 символов.")
    return value


def _row(work, walls, floor):
    if not isinstance(work, dict):
        raise ValueError("Нужны параметры работы.")
    for key, label in (("name", "Работа"), ("material", "Материал"),
                       ("unit", "Единица измерения"), ("source", "Источник цены")):
        _text(work, key, label)
    try:
        stamp = _text(work, "date", "Дата")
        if date.fromisoformat(stamp).isoformat() != stamp:
            raise ValueError
    except ValueError:
        raise ValueError("Укажите дату цены в формате ГГГГ-ММ-ДД.") from None
    surface = work.get("surface")
    if surface not in ("walls", "floor", "ceiling"):
        raise ValueError("Выберите стены, пол или потолок.")
    area = walls if surface == "walls" else floor
    rate = _number(work, "rate", "Расход")
    waste = _number(work, "waste", "Запас, %", 100)
    qty = _round(area * rate * (1 + waste / 100))
    cost = _round(qty * _number(work, "price", "Цена"))
    time = _round(area * _number(work, "hours", "Трудоёмкость"))
    labor = _round(time * _number(work, "wage", "Ставка"))
    return dict(area=area, qty=qty, cost=cost, time=time, labor=labor, total=cost + labor)


def calculate(d):
    """Use rounded quantities and hours for billing, as in the exported sheet."""
    if not isinstance(d, dict) or not isinstance(d.get("demo"), bool):
        raise ValueError("Укажите режим сметы.")
    _text(d, "room", "Помещение")
    works = d.get("works")
    if not isinstance(works, list) or not 1 <= len(works) <= 100:
        raise ValueError("Добавьте от 1 до 100 работ.")
    with localcontext() as context:
        context.prec = 48
        length = _number(d, "length", "Длина", 1000)
        width = _number(d, "width", "Ширина", 1000)
        height = _number(d, "height", "Высота", 1000)
        openings = _number(d, "openings", "Площадь проёмов")
        walls = _round(2 * (length + width) * height - openings)
        floor = _round(length * width)
        if floor <= 0 or height <= 0:
            raise ValueError("Проверьте размеры комнаты. Площадь пола и высота должны быть положительными.")
        if walls <= 0:
            raise ValueError("После вычета проёмов должно остаться не менее 0,01 м² стен.")
        rows = []
        for i, work in enumerate(works, 1):
            try:
                rows.append(_row(work, walls, floor))
            except ValueError as exc:
                raise ValueError(f"Работа №{i}. {exc}") from None
        sums = {k: sum(row[k] for row in rows) for k in ("cost", "time", "labor", "total")}
        if sums["total"] >= 10**12 or sums["time"] >= 10**12 or any(r["qty"] >= 10**12 for r in rows):
            raise ValueError("Слишком большие значения для экспорта. Проверьте объёмы и цены.")
        return dict(walls=float(walls), floor=float(floor),
                    rows=[{k: float(v) for k, v in row.items()} for row in rows],
                    **{k: float(v) for k, v in sums.items()})
