"""Validación del corrector de respuestas: formatos equivalentes y no equivalentes."""
import json
from funciai_tutor import leer_conjunto, conjuntos_iguales, leer_numeros, listas_iguales
CASOS = [  # (respuesta del estudiante, referencia, ¿equivalente?)
 ("x≠2", "(-oo,2)U(2,oo)", True), ("R-{2}", "(-oo,2)U(2,oo)", True), ("R\\{2}", "(-oo,2)U(2,oo)", True),
 ("(-∞,2)∪(2,+∞)", "(-oo,2)U(2,oo)", True), ("x != 2", "(-oo,2)U(2,oo)", True), ("ℝ", "(-oo,oo)", True),
 ("todos los reales", "R", True), ("x>=-1", "[-1,oo)", True), ("x ≥ -1", "[-1,oo)", True), ("-1<=x<2", "[-1,2)", True),
 ("[0, oo)", "[0,oo)", True), ("[0, inf)", "[0,oo)", True), ("(0,oo)", "[0,oo)", False), ("x>-1", "[-1,oo)", False),
 ("(-oo,2]U(2,oo)", "(-oo,2)U(2,oo)", False), ("R", "(-oo,2)U(2,oo)", False), ("x≠3", "(-oo,2)U(2,oo)", False),
 ("[-1,2)U(2,oo)", "[-1,2)U(2,oo)", True), ("[-1,2)", "[-1,2)U(2,oo)", False), ("(-pi/2,pi/2)", "(-1.5707963,1.5707963)", True),
 ("[-1/2,1/2]", "[-0.5,0.5]", True), ("(-oo,-2]U[2,oo)", "(-oo,-2]U[2,oo)", True), ("(-oo,-2)U(2,oo)", "(-oo,-2]U[2,oo)", False),
 ("[1/e, oo)", "[0.3678794,oo)", True), ("x<0", "(-oo,0)", True), ("x<=0", "(-oo,0)", False),
]
NUM = [("0, sqrt(3), -sqrt(3)", [-1.7320508, 0, 1.7320508], True), ("-2,2", [-2, 2], True), ("2", [-2, 2], False),
       ("ninguno", [], True), ("no tiene", [], True), ("pi/4, 3pi/4", [0.7853982, 2.3561945], True),
       ("x=1", [1], True), ("1; 3", [1, 3], True), ("1/2", [0.5], True), ("0.5", [-0.5], False),
       ("1.347, -0.879", [-0.87939, 1.34730], True), ("e", [2.7182818], True)]
ok = n = 0; fallos = []
for r, ref, eq in CASOS:
    try: d = conjuntos_iguales(leer_conjunto(r), leer_conjunto(ref))
    except Exception: d = None
    n += 1; ok += int(d == eq)
    if d != eq: fallos.append((r, ref, eq, d))
for r, ref, eq in NUM:
    try: d = listas_iguales(leer_numeros(r), ref)
    except Exception: d = None
    n += 1; ok += int(d == eq)
    if d != eq: fallos.append((r, ref, eq, d))
print(f"{ok}/{n} correctos"); print(fallos)
json.dump({"ok": ok, "n": n, "fallos": fallos}, open("validacion_respuestas.json", "w"), ensure_ascii=False)
