"""FunciAI en consola: el mismo motor y el mismo tutor, sin interfaz gráfica.

Uso:
    python funciai_consola.py                         conversación con el tutor
    python funciai_consola.py --funcion "x^3 - 3x"    estudio completo e impresión de los pasos
    python funciai_consola.py --funcion "ln(x)/x" --json estudio.json
    python funciai_consola.py --participante E07      registra la sesión en registros/bitacora_funciai.csv

Sirve para reproducir resultados, usar FunciAI en equipos sin entorno gráfico y automatizar pruebas.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from funciai_motor import MotorFunciones, __version__, bonito, leer_funcion, parametros_de  # noqa: E402
from funciai_tutor import AYUDA_HTML, Bitacora, Tutor  # noqa: E402


def a_texto(h: str) -> str:
    h = re.sub(r"<br\s*/?>|</(div|p|tr|ol|ul|h3)>|<table[^>]*>", "\n", h)
    h = re.sub(r"<li>", "\n  • ", h)
    h = re.sub(r"<td[^>]*>", "  ", h)
    return html.unescape(re.sub(r"<[^>]+>", "", h)).strip()


def estudio_completo(texto: str, ruta_json: str | None = None) -> int:
    expr = leer_funcion(texto)
    if parametros_de(expr):
        print("La función tiene parámetros; asígnales valores numéricos para el estudio.")
        return 1
    est = MotorFunciones(expr).estudio()
    print(f"\nEstudio de f(x) = {bonito(expr)}\n" + "=" * 60)
    for p in est.props.values():
        print(f"\n{p.titulo} {'[exacto]' if p.exacto else '[con apoyo numérico]'}\n  {p.resultado}")
        for s in p.pasos:
            print("   - " + s.lstrip("• "))
    if ruta_json:
        with open(ruta_json, "w", encoding="utf-8") as fh:
            json.dump({"funcion": str(expr), "version": __version__,
                       "propiedades": {k: {"resultado": p.resultado, "exacto": p.exacto, "pasos": p.pasos}
                                       for k, p in est.props.items()}}, fh, ensure_ascii=False, indent=1)
        print(f"\nGuardado en {ruta_json}")
    return 0


def conversacion(participante: str = "") -> int:
    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registros")
    tutor = Tutor(bitacora=Bitacora(os.path.join(carpeta, "bitacora_funciai.csv"), participante))
    print(f"FunciAI {__version__} (consola). Escribe «salir» para terminar.\n")
    print(a_texto(AYUDA_HTML) + "\n")
    while True:
        try:
            txt = input("Tú> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if txt.lower() in ("salir", "exit", "quit"):
            break
        if not txt:
            continue
        for m in tutor.responder(txt):
            print("FunciAI> " + a_texto(m.html) + "\n")
            if m.nueva_funcion:
                expr = leer_funcion(m.nueva_funcion)
                if parametros_de(expr):
                    print("FunciAI> En consola, escribe la función con valores numéricos en lugar de parámetros.\n")
                    continue
                motor = MotorFunciones(expr)
                tutor.motor, tutor.estudio = motor, motor.estudio()
                tutor._log("estudio", texto=bonito(expr))
                k = tutor.pendiente_tras_estudio
                tutor.pendiente_tras_estudio = None
                siguientes = tutor.preguntar(k) if k else []
                for m2 in siguientes:
                    print("FunciAI> " + a_texto(m2.html) + "\n")
                if not k:
                    print("FunciAI> Listo. Pregúntame por cualquier propiedad o escribe «estudio completo».\n")
    return 0


def main():
    ap = argparse.ArgumentParser(description="FunciAI en consola")
    ap.add_argument("--funcion", help="estudia esta función y termina")
    ap.add_argument("--json", help="con --funcion, guarda el estudio en este archivo JSON")
    ap.add_argument("--participante", default="", help="código anónimo del participante para la bitácora")
    a = ap.parse_args()
    if a.funcion:
        return estudio_completo(a.funcion, a.json)
    return conversacion(a.participante)


if __name__ == "__main__":
    sys.exit(main())
