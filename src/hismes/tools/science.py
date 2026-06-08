"""Science & units tools — đổi đơn vị, hình học, vật lý, số học. Stdlib, offline."""

from __future__ import annotations

import math
from .registry import Tool

_LENGTH = {"m": 1.0, "km": 1000.0, "cm": 0.01, "mm": 0.001, "mi": 1609.344,
           "ft": 0.3048, "in": 0.0254, "yd": 0.9144, "nmi": 1852.0}
_MASS = {"g": 1.0, "kg": 1000.0, "mg": 0.001, "lb": 453.592, "oz": 28.3495, "t": 1e6}
_DATA = {"b": 1, "kb": 1024, "mb": 1024**2, "gb": 1024**3, "tb": 1024**4,
         "kib": 1024, "mib": 1024**2, "gib": 1024**3}
_TIME = {"s": 1.0, "min": 60.0, "h": 3600.0, "d": 86400.0, "ms": 0.001, "wk": 604800.0}
_SPEED = {"mps": 1.0, "kmh": 1000/3600, "mph": 1609.344/3600, "kn": 1852/3600}


def _conv(value, frm, to, table):
    frm, to = frm.lower(), to.lower()
    if frm not in table or to not in table:
        return {"error": f"đơn vị phải thuộc {sorted(table)}"}
    return {"result": round(value * table[frm] / table[to], 6)}


def register_science(registry) -> None:
    add = registry.add
    N = {"type": "number"}
    S = {"type": "string"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Đổi đơn vị ──
    T("convert_length", "Đổi độ dài (m/km/cm/mm/mi/ft/in/yd/nmi).",
      {"value": N, "from": S, "to": S}, lambda value, **k: _conv(value, k["from"], k["to"], _LENGTH))
    T("convert_mass", "Đổi khối lượng (g/kg/mg/lb/oz/t).",
      {"value": N, "from": S, "to": S}, lambda value, **k: _conv(value, k["from"], k["to"], _MASS))
    T("convert_data_size", "Đổi dung lượng (b/kb/mb/gb/tb).",
      {"value": N, "from": S, "to": S}, lambda value, **k: _conv(value, k["from"], k["to"], _DATA))
    T("convert_time", "Đổi thời gian (s/min/h/d/ms/wk).",
      {"value": N, "from": S, "to": S}, lambda value, **k: _conv(value, k["from"], k["to"], _TIME))
    T("convert_speed", "Đổi vận tốc (mps/kmh/mph/kn).",
      {"value": N, "from": S, "to": S}, lambda value, **k: _conv(value, k["from"], k["to"], _SPEED))

    def convert_temperature(value, frm, to):
        frm, to = frm.lower(), to.lower()
        c = {"c": value, "f": (value - 32) / 1.8, "k": value - 273.15}.get(frm)
        if c is None or to not in ("c", "f", "k"):
            return {"error": "đơn vị: c/f/k"}
        return {"result": round({"c": c, "f": c * 1.8 + 32, "k": c + 273.15}[to], 4)}
    T("convert_temperature", "Đổi nhiệt độ (C/F/K).", {"value": N, "from": S, "to": S},
      lambda value, **k: convert_temperature(value, k["from"], k["to"]))

    # ── Hình học ──
    T("circle_area", "Diện tích & chu vi hình tròn.", {"radius": N},
      lambda radius: {"area": round(math.pi * radius**2, 4), "circumference": round(2*math.pi*radius, 4)})
    T("rectangle_area", "Diện tích & chu vi hình chữ nhật.", {"width": N, "height": N},
      lambda width, height: {"area": width*height, "perimeter": 2*(width+height)})
    T("triangle_area", "Diện tích tam giác (đáy×cao/2).", {"base": N, "height": N},
      lambda base, height: {"area": base*height/2})
    T("sphere_volume", "Thể tích & diện tích mặt cầu.", {"radius": N},
      lambda radius: {"volume": round(4/3*math.pi*radius**3, 4),
                      "surface": round(4*math.pi*radius**2, 4)})
    T("pythagoras", "Cạnh huyền từ hai cạnh góc vuông.", {"a": N, "b": N},
      lambda a, b: {"hypotenuse": round(math.hypot(a, b), 6)})
    T("distance_2d", "Khoảng cách Euclid giữa hai điểm.", {"x1": N, "y1": N, "x2": N, "y2": N},
      lambda x1, y1, x2, y2: {"distance": round(math.hypot(x2-x1, y2-y1), 6)})

    # ── Vật lý ──
    T("kinetic_energy", "Động năng KE = ½mv² (J).", {"mass": N, "velocity": N},
      lambda mass, velocity: {"joules": round(0.5*mass*velocity**2, 4)})
    T("ohms_law", "Định luật Ohm: cung cấp 2 trong 3 (V, I, R).",
      {"voltage": N, "current": N, "resistance": N},
      lambda voltage=None, current=None, resistance=None: _ohm(voltage, current, resistance),
      required=[])
    T("bmi", "Chỉ số khối cơ thể (kg, m).", {"weight": N, "height": N},
      lambda weight, height: _bmi(weight, height))

    # ── Số học ──
    def prime_factors(n):
        n = int(n); factors = []
        d = 2
        while d*d <= n:
            while n % d == 0:
                factors.append(d); n //= d
            d += 1
        if n > 1:
            factors.append(n)
        return {"factors": factors}
    T("prime_factors", "Phân tích thừa số nguyên tố.", {"n": {"type": "integer"}}, prime_factors)

    def divisors(n):
        n = int(n)
        ds = [i for i in range(1, n+1) if n % i == 0] if n <= 100000 else []
        return {"divisors": ds, "count": len(ds)}
    T("divisors", "Liệt kê ước của n.", {"n": {"type": "integer"}}, divisors)

    def quadratic_roots(a, b, c):
        if a == 0:
            return {"error": "a ≠ 0"}
        disc = b*b - 4*a*c
        if disc < 0:
            return {"roots": [], "discriminant": disc, "note": "không có nghiệm thực"}
        sq = math.sqrt(disc)
        return {"roots": sorted({round((-b+sq)/(2*a), 6), round((-b-sq)/(2*a), 6)}),
                "discriminant": disc}
    T("quadratic_roots", "Giải phương trình bậc hai ax²+bx+c=0.", {"a": N, "b": N, "c": N},
      quadratic_roots)

    T("deg_to_rad", "Độ → radian.", {"degrees": N}, lambda degrees: {"radians": math.radians(degrees)})
    T("rad_to_deg", "Radian → độ.", {"radians": N}, lambda radians: {"degrees": math.degrees(radians)})


def _ohm(v, i, r):
    if v is None and i is not None and r is not None:
        return {"voltage": round(i*r, 4)}
    if i is None and v is not None and r is not None:
        return {"current": round(v/r, 4) if r else None}
    if r is None and v is not None and i is not None:
        return {"resistance": round(v/i, 4) if i else None}
    return {"error": "cung cấp đúng 2 trong 3 giá trị"}


def _bmi(weight, height):
    if height <= 0:
        return {"error": "height > 0"}
    bmi = weight / (height**2)
    cat = ("thiếu cân" if bmi < 18.5 else "bình thường" if bmi < 25
           else "thừa cân" if bmi < 30 else "béo phì")
    return {"bmi": round(bmi, 1), "category": cat}
