# Resultados de la validación de FunciAI 1.1.2 (material para el artículo)

Entorno: Python 3.13, SymPy 1.14.0, NumPy 2.5.3, SciPy 1.18.1. Un proceso por función, límite de 60 s.
Referencia: respuestas obtenidas a mano. Línea base «SymPy directo»: la llamada estándar de SymPy para
cada propiedad (`continuous_domain`, `function_range`, `solveset`, criterio de la segunda derivada,
`singularities` + `limit`, `solve`), sin el procesamiento de FunciAI.

## 1. Banco de desarrollo (65 funciones, 6 familias, 449 contrastes)

| Propiedad | n | FunciAI % [IC 95 %] | SymPy directo % [IC 95 %] |
|---|---|---|---|
| Dominio | 64 | 100,0 [94,3–100] | 100,0 [94,3–100] |
| Imagen | 64 | 100,0 [94,3–100] | 87,5 [77,2–93,5] |
| Ceros | 63 | 100,0 [94,3–100] | 95,2 [86,9–98,4] |
| Paridad | 65 | 100,0 [94,4–100] | 96,9 [89,5–99,2] |
| Extremos | 63 | 100,0 [94,3–100] | 87,3 [76,9–93,4] |
| Asíntotas | 65 | 100,0 [94,4–100] | 98,5 [91,8–99,7] |
| Inyectividad | 65 | 100,0 [94,4–100] | 73,8 [62,0–83,0] |
| **Global** | **449** | **100,0 [99,2–100]** | **91,3 [88,3–93,6]** |

Por familia (FunciAI / SymPy directo): polinómica 100 / 92,8; racional 100 / 100; radical 100 / 84,1;
exponencial y logarítmica 100 / 93,8; valor absoluto 100 / 85,3; trigonométrica e inversa 100 / 83,6.

Resultados exactos (simbólicos): 698 de 715 propiedades (97,6 %); el resto se obtuvo con apoyo
numérico y así se indica al estudiante.

Tiempo del estudio completo (11 propiedades), versión 1.1.2, procesador Intel Xeon de 2,1 GHz con 2 núcleos:
mediana 0,72 s (Q1 0,55; Q3 0,94), P90 1,22 s; el 76,9 % de las funciones tarda menos de 1 s y las tres más
lentas son x^(1/3)(x−4) (13,3 s), 1/(x−2)+√(x+1) (9,4 s) y tan x (8,6 s).

**Advertencia metodológica:** este banco se usó durante el desarrollo; sus 30 funciones nuevas
revelaron defectos que se corrigieron (ver CAMBIOS.md). Su 100 % mide cobertura, no generalización.

## 2. Conjunto de prueba independiente (25 funciones, 174 contrastes)

| Versión | FunciAI | SymPy directo |
|---|---|---|
| 1.1.0 (primera y única ejecución antes de corregir) | 163/174 = 93,7 % [89,0–96,4] | 158/174 = 90,8 % [85,6–94,3] |
| 1.1.1 y 1.1.2 (tras corregir los 3 defectos) | 174/174 = 100 % [97,8–100] | 163/174 = 93,7 % [89,0–96,4] |

Fallos de la 1.1.0: la lectura de `e^(2x) − e^x` (fallaban las 7 propiedades), la imagen y la asíntota de 2^x
(heredadas de un error de `limit` en SymPy 1.14) y la imagen y la inyectividad de |x+2| − |x−2|
(tramos constantes). La cifra honesta de generalización es la de la versión 1.1.0, 93,7 %. La de la 1.1.1
muestra que los defectos se corrigieron sin romper nada.

En el conjunto de prueba (versión 1.1.2), la mediana fue de 0,79 s, el máximo de 2,51 s, y el 98,2 % de los resultados fue
exacto (270/275).

## 3. Corrector de respuestas del estudiante

38/38 casos (26 conjuntos escritos en notaciones distintas, equivalentes y no equivalentes, y
12 listas de números) se calificaron como se esperaba.

## 4. Modelo del estudiante (simulación, 2000 secuencias × 12 oportunidades, semilla 2026)

Parámetros verdaderos sorteados ±50 % alrededor de los de FunciAI (L0 0,2; T 0,3; S 0,1; G 0,25).

- AUC al predecir el acierto siguiente: 0,771; RMSE 0,387; error de calibración (ECE) 0,009.
- Exactitud al clasificar el estado «domina / no domina»: 86,9 % en promedio. Es del 65 % en la
  2.ª oportunidad y supera el 95 % desde la 9.ª.
- El 96,5 % de las secuencias alcanza p ≥ 0,95, con una mediana de 5 oportunidades.
- Política de ayuda: todas las secuencias abren en H3 (ejemplo análogo). En la 6.ª oportunidad el
  74 % ya recibe solo H1 (recordatorio), y en la 12.ª el 96 %.

La simulación verifica el comportamiento del modelo; no mide aprendizaje real. Para esa medición
está la bitácora de aula (registros/bitacora_funciai.csv).

## Figuras (300 ppp)

- `resultados/fig_exactitud_propiedades.png`: exactitud por propiedad, FunciAI frente a SymPy directo.
- `resultados/fig_tiempos.png`: distribución de tiempos por función.
- `resultados/fig_exacto_vs_numerico.png`: resultados exactos frente a numéricos, por propiedad.
- `resultados/fig_bkt_estimado_vs_real.png`: dominio estimado frente a real (simulación).
- `resultados/fig_niveles_ayuda.png`: nivel de ayuda inicial por oportunidad (simulación).
