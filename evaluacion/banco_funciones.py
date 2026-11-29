"""Banco de referencia para la validación técnica de FunciAI.

Cada fila contiene una función y las respuestas correctas, obtenidas a mano con los métodos
habituales de un curso de Cálculo I (no con el motor que se evalúa).

Campos: categoría, f, dominio, imagen, ceros, paridad, x de máximos relativos, x de mínimos
relativos, asíntotas verticales, asíntotas horizontales (valores de y), ¿inyectiva en todo su dominio?

None indica que esa propiedad no se contrasta para la función. En funciones periódicas, ceros y
extremos se dan en un período [0, T], que es la convención que muestra FunciAI.
Los conjuntos se escriben como intervalos; «R» son los reales y «R-{a}» excluye puntos.
"""
import math

pi, s2, s3, e = math.pi, math.sqrt(2), math.sqrt(3), math.e
R = "R"

CATEGORIAS = {
    "POL": "Polinómica",
    "RAC": "Racional",
    "RAD": "Radical",
    "EXP": "Exponencial y logarítmica",
    "TRI": "Trigonométrica e inversa",
    "ABS": "Valor absoluto",
}

BANCO = [
    # ---------------- Conjunto original (35 funciones) ----------------
    ("POL", "x^2-4", R, "[-4,oo)", [-2, 2], "par", [], [0], [], [], False),
    ("POL", "x^3-3x", R, R, [-s3, 0, s3], "impar", [-1], [1], [], [], False),
    ("RAC", "(x^2-1)/(x-1)", "R-{1}", "R-{2}", [-1], "ninguna", [], [], [], [], True),
    ("RAD", "1/(x-2)+sqrt(x+1)", "[-1,2)U(2,oo)", None, [-0.87939, 1.34730], "ninguna", [0.44852], [4.12817], [2], [], False),
    ("EXP", "ln(x)", "(0,oo)", R, [1], "ninguna", [], [], [0], [], True),
    ("EXP", "e^x", R, "(0,oo)", [], "ninguna", [], [], [], [0], True),
    ("RAC", "x/(x^2+1)", R, "[-1/2,1/2]", [0], "impar", [1], [-1], [], [0], False),
    ("ABS", "|x|", R, "[0,oo)", [0], "par", [], [0], [], [], False),
    ("TRI", "sin(x)", R, "[-1,1]", [0, pi, 2 * pi], "impar", [pi / 2], [3 * pi / 2], [], [], False),
    ("RAC", "(2x+1)/(x-3)", "R-{3}", "R-{2}", [-0.5], "ninguna", [], [], [3], [2], True),
    ("POL", "x^3", R, R, [0], "impar", [], [], [], [], True),
    ("RAD", "sqrt(4-x^2)", "[-2,2]", "[0,2]", [-2, 2], "par", [0], [], [], [], False),
    ("EXP", "x e^(-x)", R, "(-oo,1/e]", [0], "ninguna", [1], [], [], [0], False),
    ("RAC", "1/x^2", "R-{0}", "(0,oo)", [], "par", [], [], [0], [0], False),
    ("POL", "x^4-2x^2", R, "[-1,oo)", [-s2, 0, s2], "par", [0], [-1, 1], [], [], False),
    ("RAC", "(x^2+1)/x", "R-{0}", "(-oo,-2]U[2,oo)", [], "impar", [-1], [1], [0], [], False),
    ("RAC", "x^2/(x-1)", "R-{1}", "(-oo,0]U[4,oo)", [0], "ninguna", [0], [2], [1], [], False),
    ("RAD", "sqrt(x^2+1)", R, "[1,oo)", [], "par", [], [0], [], [], False),
    ("RAD", "x^(2/3)", R, "[0,oo)", [0], "par", [], [0], [], [], False),
    ("EXP", "ln(x^2-1)", "(-oo,-1)U(1,oo)", R, [-s2, s2], "par", [], [], [-1, 1], [], False),
    ("EXP", "e^(-x^2)", R, "(0,1]", [], "par", [0], [], [], [0], False),
    ("EXP", "x ln(x)", "(0,oo)", "[-1/e,oo)", [1], "ninguna", [], [1 / e], [], [], False),
    ("TRI", "atan(x)", R, "(-pi/2,pi/2)", [0], "impar", [], [], [], [-pi / 2, pi / 2], True),
    ("POL", "(x-1)^2(x+2)", R, R, [-2, 1], "ninguna", [-1], [1], [], [], False),
    ("RAD", "cbrt(x)", R, R, [0], "impar", [], [], [], [], True),
    ("ABS", "|x-1|+2", R, "[2,oo)", [], "ninguna", [], [1], [], [], False),
    ("TRI", "tan(x)", None, R, [0, pi], "impar", [], [], [pi / 2], [], False),
    ("TRI", "cos(2x)", R, "[-1,1]", [pi / 4, 3 * pi / 4], "par", [0, pi], [pi / 2], [], [], False),
    ("TRI", "x+sin(x)", R, R, [0], "impar", [], [], [], [], True),
    ("RAC", "1/(x^2-4)", "R-{-2,2}", "(-oo,-1/4]U(0,oo)", [], "par", [0], [], [-2, 2], [0], False),
    ("RAD", "sqrt(x-1)", "[1,oo)", "[0,oo)", [1], "ninguna", [], [], [], [], True),
    ("POL", "x^3-6x^2+9x+1", R, R, None, "ninguna", [1], [3], [], [], False),
    ("POL", "2x+3", R, R, [-1.5], "ninguna", [], [], [], [], True),
    ("RAC", "(x^2-4)/(x^2-1)", "R-{-1,1}", "(-oo,1)U[4,oo)", [-2, 2], "par", [], [0], [-1, 1], [1], False),
    ("EXP", "e^(1/x)", "R-{0}", "(0,1)U(1,oo)", [], "ninguna", [], [], [0], [1], True),
    # ---------------- Ampliación (30 funciones) ----------------
    ("POL", "x^3-3x^2", R, R, [0, 3], "ninguna", [0], [2], [], [], False),
    ("POL", "x^5-5x", R, R, [-5 ** 0.25, 0, 5 ** 0.25], "impar", [-1], [1], [], [], False),
    ("POL", "x^4", R, "[0,oo)", [0], "par", [], [0], [], [], False),
    ("RAC", "(x^2-9)/(x+3)", "R-{-3}", "R-{-6}", [3], "ninguna", [], [], [], [], True),
    ("RAC", "x/(x-1)^2", "R-{1}", "[-1/4,oo)", [0], "ninguna", [], [-1], [1], [0], False),
    ("RAC", "(x^2-4)/(x^2+1)", R, "[-4,1)", [-2, 2], "par", [], [0], [], [1], False),
    ("RAC", "(x^2+x-2)/(x-1)", "R-{1}", "R-{3}", [-2], "ninguna", [], [], [], [], True),
    ("RAC", "1/(x^2+2x+2)", R, "(0,1]", [], "ninguna", [-1], [], [], [0], False),
    ("RAC", "(x-2)/(x^2-4)", "R-{-2,2}", "(-oo,0)U(0,1/4)U(1/4,oo)", [], "ninguna", [], [], [-2], [0], True),
    ("RAD", "sqrt(x^2-4)", "(-oo,-2]U[2,oo)", "[0,oo)", [-2, 2], "par", [], [], [], [], False),
    ("RAD", "(x+1)/sqrt(x^2+1)", R, "(-1,sqrt(2)]", [-1], "ninguna", [1], [], [], [-1, 1], False),
    ("RAD", "x^(1/3)(x-4)", R, "[-3,oo)", [0, 4], "ninguna", [], [1], [], [], False),
    ("RAD", "sqrt(x)/(x-4)", "[0,4)U(4,oo)", R, [0], "ninguna", [], [], [4], [0], True),
    ("EXP", "x^2 e^(-x)", R, "[0,oo)", [0], "ninguna", [2], [0], [], [0], False),
    ("EXP", "ln(x)/x", "(0,oo)", "(-oo,1/e]", [1], "ninguna", [e], [], [0], [0], False),
    ("EXP", "e^x/(x-1)", "R-{1}", "(-oo,0)U[e^2,oo)", [], "ninguna", [], [2], [1], [0], False),
    ("EXP", "1/(1+e^(-x))", R, "(0,1)", [], "ninguna", [], [], [], [0, 1], True),
    ("EXP", "x^2 ln(x)", "(0,oo)", "[-1/(2e),oo)", [1], "ninguna", [], [math.exp(-0.5)], [], [], False),
    ("EXP", "3^x-1", R, "(-1,oo)", [0], "ninguna", [], [], [], [-1], True),
    ("EXP", "ln(x-2)", "(2,oo)", R, [3], "ninguna", [], [], [2], [], True),
    ("EXP", "2^(-x^2)", R, "(0,1]", [], "par", [0], [], [], [0], False),
    ("EXP", "x/ln(x)", "(0,1)U(1,oo)", "(-oo,0)U[e,oo)", [], "ninguna", [], [e], [1], [], False),
    ("TRI", "sin(x)^2", R, "[0,1]", [0, pi], "par", [pi / 2], [0, pi], [], [], False),
    ("TRI", "cos(x)+sin(x)", R, "[-sqrt(2),sqrt(2)]", [3 * pi / 4, 7 * pi / 4], "ninguna", [pi / 4], [5 * pi / 4], [], [], False),
    ("TRI", "asin(x)", "[-1,1]", "[-pi/2,pi/2]", [0], "impar", [], [], [], [], True),
    ("TRI", "acos(x)", "[-1,1]", "[0,pi]", [1], "ninguna", [], [], [], [], True),
    ("TRI", "x cos(x)", R, R, None, "impar", None, None, [], [], False),
    ("ABS", "|x^2-4|", R, "[0,oo)", [-2, 2], "par", [0], [-2, 2], [], [], False),
    ("ABS", "x|x|", R, R, [0], "impar", [], [], [], [], True),
    ("ABS", "|x|/x", "R-{0}", "{-1,1}", [], "impar", None, None, [], [-1, 1], False),
]
