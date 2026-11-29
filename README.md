# FunciAI 1.1.2

[![DOI](https://zenodo.org)](https://doi.org/10.5281/zenodo.20128566)
[![License: MIT](https://shields.io)](https://opensource.org)
[![Python](https://shields.io)](https://python.org)
[![GitHub release](https://shields.io)](https://github.com)


![License](https://img.shields.io/badge/License-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Estado](https://img.shields.io/badge/estado-investigación%20científica-green)
![Versión](https://img.shields.io/badge/versión-v1.0.0-orange)
[![Repositorio](https://img.shields.io/badge/repositorio-GitHub-black)](https://github.com/kvnotg96/NLPUpec)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.20128567.svg)](https://doi.org/10.5281/zenodo.20128567)

Tutor inteligente para el estudio de funciones reales de variable real (Cálculo I). Un motor
simbólico-numérico basado en SymPy calcula y justifica once propiedades de la función. Un tutor
con modelo del estudiante (Bayesian Knowledge Tracing) gradúa la ayuda en cuatro niveles (H1–H4)
y corrige las respuestas del estudiante contra el motor. El modelo de lenguaje es opcional y solo
redacta: ningún resultado matemático depende de él.

## Archivos

| Archivo | Función |
|---|---|
| `FunciAI.py` | Interfaz gráfica (tkinter + Matplotlib): chat, gráfica dinámica por capas, panel de propiedades y progreso BKT |
| `funciai_motor.py` | Motor: dominio, imagen, ceros, interceptos, signo, paridad, monotonía, extremos, concavidad, asíntotas e inversa, cada una con sus pasos |
| `funciai_tutor.py` | Tutor: intenciones, corrección de respuestas, pistas H1–H4, modelo BKT y bitácora anónima |
| `funciai_consola.py` | El mismo tutor en consola, y estudio completo por línea de comandos |
| `banco_respuestas.py` | Prueba del corrector de respuestas (formatos equivalentes y no equivalentes) |
| `evaluacion/banco_funciones.py` | 65 funciones de desarrollo con respuestas de referencia obtenidas a mano |
| `evaluacion/banco_prueba.py` | 25 funciones de prueba independiente (no usadas al corregir el motor) |
| `evaluacion/RESULTADOS.md` | Resumen de cifras, tablas y figuras para el artículo |
| `CAMBIOS.md` | Registro de correcciones de cada versión |
| `evaluacion/expertos/` | Validación por 6 jueces: respuestas anonimizadas (J1–J6), análisis (V de Aiken, W de Kendall, SUS), tablas y figura |
| `evaluacion/evaluar_motor.py` | Validación técnica: FunciAI frente a la referencia y frente a SymPy directo |
| `evaluacion/simular_bkt.py` | Verificación por simulación del modelo del estudiante y de la política de ayuda |

## Instalación y uso

```
pip install -r requirements.txt
python FunciAI.py                                 # interfaz gráfica
python funciai_consola.py                         # tutor en consola
python funciai_consola.py --funcion "x^3 - 3x"    # estudio completo con pasos
```

Para la redacción opcional con un modelo de lenguaje, se define `ANTHROPIC_API_KEY` u
`OPENAI_API_KEY` (y, si se quiere, `FUNCIAI_MODELO`) y se activa la casilla «Redacción IA».

## Reproducir la validación

```
python banco_respuestas.py            # corrector de respuestas
cd evaluacion
python evaluar_motor.py               # banco de desarrollo, 65 funciones (~10 min)
python evaluar_motor.py prueba        # conjunto de prueba independiente, 25 funciones
python simular_bkt.py                 # modelo del estudiante (semilla fija, <1 min)
python expertos/analizar_expertos.py  # juicio de expertos
```

Los resultados (tablas CSV, resúmenes JSON y figuras PNG a 300 ppp) quedan en `evaluacion/resultados/`.

## Bitácora para estudios de aula

Cada sesión se registra en `registros/bitacora_funciai.csv`: preguntas, nivel de ayuda, aciertos,
probabilidad de dominio antes y después, y tiempo de respuesta. No se guardan nombres: la sesión
lleva un código aleatorio y el docente puede asignar un código de participante (botón
«Participante» o `--participante E07`) para cruzar los datos con un pretest/postest.

## Limitaciones conocidas

- Los ceros y extremos de funciones no periódicas que el álgebra simbólica no resuelve se buscan
  numéricamente en la ventana [−12, 12]; fuera de ella pueden pasar inadvertidos.
- En funciones periódicas, ceros y extremos se informan en un período [0, T].
- Funciones definidas a trozos con llaves no se admiten como entrada (sí el valor absoluto).

Licencia: MIT.
