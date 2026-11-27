"""
Muestra una tabla comparando las librerías que hayas probado (la última prueba de cada una).

Ejecutar desde la carpeta scroll_gestos:
    .venv/bin/python comparativa/ver_resultados.py
"""
import csv
import os

RESULTADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultados.csv")

if not os.path.exists(RESULTADOS):
    print("Aún no hay resultados. Ejecuta primero los detectores y sal con q.")
    raise SystemExit

ultimos = {}
with open(RESULTADOS, encoding="utf-8") as f:
    for fila in csv.DictReader(f):
        ultimos[fila["libreria"]] = fila          # se queda con la última prueba de cada una

print(f"{'Librería':14} {'FPS':>6} {'ms detector':>12} {'% con mano':>11} {'Temblor':>9}   fecha")
print("-" * 70)
for nombre, f in ultimos.items():
    temblor = f"{f['temblor_pct_palma']}%" if f["temblor_pct_palma"] else "sin medir"
    print(f"{nombre:14} {f['fps_medio']:>6} {f['ms_detector']:>12} {f['pct_con_mano'] + '%':>11} "
          f"{temblor:>9}   {f['fecha']}")


def mejor(campo, mayor_es_mejor):
    validos = [(float(f[campo]), n) for n, f in ultimos.items() if f[campo]]
    if not validos:
        return "-"
    return (max(validos) if mayor_es_mejor else min(validos))[1]


print("\nMás fluido (FPS):          ", mejor("fps_medio", True))
print("Detector más rápido:       ", mejor("ms_detector", False))
print("Pierde menos la mano:      ", mejor("pct_con_mano", True))
print("Menos temblor (precisión): ", mejor("temblor_pct_palma", False))
print("\nEl temblor es lo que más se nota en la precisión del scroll y del pellizco.")
