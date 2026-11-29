# Registro de cambios

## 1.1.2

- **Signo menos unificado.** En la salida se mezclaban dos caracteres: «−» (U+2212) en ∞ y en los decimales, y «-» en los valores exactos, por ejemplo «(−∞, -2·√2)». Ahora se usa siempre «−». El cambio responde a la observación de un juez experto sobre un «signo inconsistente». Se verificó además que las 28 regiones de signo, monotonía y concavidad de las seis funciones del protocolo de expertos coinciden con la evaluación numérica de f, f′ y f″.

## 1.1.1

Corrección de los defectos que reveló el conjunto de prueba independiente
(`evaluacion/resultados_prueba_v1.1.0/`):

- **Lectura de `e^x`.** Con `e^(…)` y `e^x` en la misma función, `e^x` se convertía en el símbolo
  `expx` (p. ej. `e^(2x) - e^x`). Ahora `e` se interpreta siempre como el número de Euler.
- **Límites en ±∞.** SymPy 1.14 devuelve lim x→−∞ 2^x = ∞. El límite se calcula ahora como el
  límite en +∞ de f(±t), con t > 0, y se contrasta con valores numéricos de f.
- **Puntos angulosos.** Los ceros del argumento de cada |g(x)| se añaden como puntos críticos. Así
  se detectan los tramos constantes de, p. ej., |x+2| − |x−2|.
- **Imagen vacía.** Una imagen ∅ devuelta por SymPy ya no se acepta sin verificarla.

## 1.1.0

### Correcciones del motor

- **Imagen verificada.** `function_range` de SymPy puede omitir valores alcanzados: para x²e⁻ˣ
  devuelve (0, ∞) en lugar de [0, ∞). Toda imagen simbólica se contrasta ahora con muestras de f y
  con los valores en los puntos críticos. Si no cuadra, se calcula por tramos monótonos y, como
  último recurso, numéricamente.
- **Funciones oscilantes no acotadas** (x·cos x). La imagen ya no produce expresiones con
  `AccumBounds`; se detecta el crecimiento sin cota y se informa ℝ, marcado como numérico.
- **Período fundamental.** `sp.periodicity` devolvía 2π para sen²x. Ahora se busca el menor T/k.
- **Inyectividad en dominios con varios intervalos.** Una función estrictamente monótona en cada
  intervalo es inyectiva si las imágenes de los intervalos no se solapan (p. ej. √x/(x−4)).
- **Validación de ramas de la inversa.** Para x·|x| se aceptaba √x como inversa global porque solo
  se probaban puntos x > 0. Ahora se prueba a ambos lados.
- **Derivada idénticamente nula** (|x|/x). El buscador numérico tomaba cada punto de la malla como
  punto crítico y el estudio no terminaba. Ahora se ignoran los tramos donde f′ ≡ 0.
- **Evaluación numérica robusta.** `lambdify` fallaba con `zoo` en f″ de x^(1/3)(x−4).
- **Límites con tiempo máximo.** El cálculo de límites a petición del estudiante podía bloquear la interfaz.
- **Valor absoluto pegado** (`x|x|`) se lee como producto.
- El número de Euler se muestra como `e`, no como `E`.

### Correcciones del tutor

- **Extracción de la función.** «f(x) = (x+1)/(x−2) y su dominio» se leía con «y su dominio» como
  parte de f. Ahora se corta en el primer conector y se toma el prefijo más largo que es una función
  válida. Además, la propiedad pedida se pregunta en cuanto termina el estudio.
- **Respuesta «ni par ni impar»** se calificaba como «impar».
- **Respuesta sobre la inversa.** La palabra «no» se buscaba como subcadena; ahora se busca como palabra.
- **Intervalos con funciones en los extremos** («(−1, sqrt(2)]», «[−1/(2e), oo)») no se podían leer.
- **Escalamiento de pistas.** Tras abrir en H3, la siguiente pista bajaba a H1. Ahora la ayuda
  nunca retrocede: H1 → H2 → H3 → H4.

### Nuevas funciones

- **Bitácora anónima** (`registros/bitacora_funciai.csv`) y código de participante, para estudios en el aula.
- **Modo consola** (`funciai_consola.py`) para la reproducibilidad y los equipos sin entorno gráfico.
- **Validación ampliada** (`evaluacion/`): 65 funciones de desarrollo y 25 de prueba independiente,
  comparación con SymPy directo, IC 95 % de Wilson, tiempos, y figuras a 300 ppp.
- **Simulación BKT** (`evaluacion/simular_bkt.py`): capacidad predictiva, fidelidad del estado y
  política de ayuda.
- `requirements.txt` corregido: la interfaz usa tkinter, no PyQt6.
