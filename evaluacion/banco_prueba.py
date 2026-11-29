"""Conjunto de prueba independiente (25 funciones) para la validación de FunciAI.

Estas funciones NO se usaron durante el desarrollo ni la corrección del motor: se escribieron
después de cerrar la versión 1.1.0 y se evaluaron una vez con ella (resultados_prueba_v1.1.0/). Los defectos que revelaron se corrigieron en la 1.1.1; la nueva ejecución queda en resultados_prueba/. Mismo formato que banco_funciones.py.
"""
import math

pi, s2, s3, e = math.pi, math.sqrt(2), math.sqrt(3), math.e
R = "R"

BANCO = [
    ("POL", "x^3+3x", R, R, [0], "impar", [], [], [], [], True),
    ("POL", "x^4-4x^3", R, "[-27,oo)", [0, 4], "ninguna", [], [3], [], [], False),
    ("POL", "x^2-6x+5", R, "[-4,oo)", [1, 5], "ninguna", [], [3], [], [], False),
    ("RAC", "(x+2)/(x-2)", "R-{2}", "R-{1}", [-2], "ninguna", [], [], [2], [1], True),
    ("RAC", "x^2/(x^2+4)", R, "[0,1)", [0], "par", [], [0], [], [1], False),
    ("RAC", "(x^2-2x)/(x-1)^2", "R-{1}", "(-oo,1)", [0, 2], "ninguna", [], [], [1], [1], False),
    ("RAC", "x^3/(x^2-1)", "R-{-1,1}", R, [0], "impar", [-s3], [s3], [-1, 1], [], False),
    ("RAC", "1/(x^3-x)", "R-{-1,0,1}", "R-{0}", [], "impar", [1 / s3], [-1 / s3], [-1, 0, 1], [0], False),
    ("RAD", "sqrt(9-x^2)", "[-3,3]", "[0,3]", [-3, 3], "par", [0], [], [], [], False),
    ("RAD", "sqrt(x+4)-2", "[-4,oo)", "[-2,oo)", [0], "ninguna", [], [], [], [], True),
    ("RAD", "x sqrt(4-x^2)", "[-2,2]", "[-2,2]", [-2, 0, 2], "impar", [s2], [-s2], [], [], False),
    ("RAD", "x^(4/5)", R, "[0,oo)", [0], "par", [], [0], [], [], False),
    ("EXP", "e^(2x)-e^x", R, "[-1/4,oo)", [0], "ninguna", [], [-math.log(2)], [], [0], False),
    ("EXP", "ln(x^2+1)", R, "[0,oo)", [0], "par", [], [0], [], [], False),
    ("EXP", "x e^x", R, "[-1/e,oo)", [0], "ninguna", [], [-1], [], [0], False),
    ("EXP", "ln(4-x^2)", "(-2,2)", "(-oo,ln(4)]", [-s3, s3], "par", [0], [], [-2, 2], [], False),
    ("EXP", "2^x", R, "(0,oo)", [], "ninguna", [], [], [], [0], True),
    ("EXP", "ln(x)^2", "(0,oo)", "[0,oo)", [1], "ninguna", [], [1], [0], [], False),
    ("TRI", "cos(x)", R, "[-1,1]", [pi / 2, 3 * pi / 2], "par", [0, 2 * pi], [pi], [], [], False),
    ("TRI", "sin(2x)", R, "[-1,1]", [0, pi / 2, pi], "impar", [pi / 4], [3 * pi / 4], [], [], False),
    ("TRI", "3sin(x)+4cos(x)", R, "[-5,5]", [pi - math.atan(4 / 3), 2 * pi - math.atan(4 / 3)], "ninguna",
     [math.atan(3 / 4)], [math.atan(3 / 4) + pi], [], [], False),
    ("TRI", "atan(1/x)", "R-{0}", "(-pi/2,0)U(0,pi/2)", [], "impar", [], [], [], [0], True),
    ("TRI", "asin(x/2)", "[-2,2]", "[-pi/2,pi/2]", [0], "impar", [], [], [], [], True),
    ("ABS", "|x+2|-|x-2|", R, "[-4,4]", [0], "impar", None, None, [], [-4, 4], False),
    ("ABS", "|x|-x^2", R, "(-oo,1/4]", [-1, 0, 1], "par", [-0.5, 0.5], [0], [], [], False),
]
