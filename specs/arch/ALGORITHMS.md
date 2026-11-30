# ALGORITHMS.md — Análisis algorítmico
> RF-06-03 · BRIEF §13 · Versión 1.0 — 2026-11-30 (T-20)
> Analiza la complejidad de dos operaciones reales del sistema: el **control de duplicados** y el **rango etario con la agregación de las cifras públicas**. Cada caso enlaza al código que lo implementa. Los números de línea corresponden a `main` del 30-nov-2026: si el código cambia, se sigue el nombre de la función.

---

## 0. Alcance y notación
BRIEF §13 pide el análisis **sin benchmarks**. Los planes de ejecución (`EXPLAIN ANALYZE`) de este documento no miden rendimiento. Sirven como **evidencia de qué estructura de datos usa PostgreSQL** en cada consulta: índice o recorrido completo. Se obtuvieron en local con los datos ficticios de T-19 (`python -m scripts.seed --seed 42`, PostgreSQL 16):

| Símbolo | Significado | Valor con los datos de T-19 |
|---|---|---|
| `n` | Edificaciones | 6.043 |
| `m` | Personas | 17.410 |
| `i` | Inspecciones | 7.361 |
| `r` | Filas que cumplen una condición (tamaño del resultado) | depende de la consulta |
| `L` | Longitud de una clave de texto en caracteres (nombre, documento, código catastral) | ≈ 30 |

**Costo de comparar claves.** Comparar dos claves de texto cuesta O(L), y una búsqueda en un B-tree hace O(log n) comparaciones, así que en rigor cuesta **O(L · log n)**. Como `L` está acotado (los códigos catastrales miden 30 caracteres y los nombres unas decenas), en el resto del documento la comparación se toma como O(1) y se escribe O(log n), que es la convención usual. Donde el factor `L` aporta algo, se escribe explícito.

---

## 1. Control de duplicados (RN-01, RN-06)

### 1.1 El problema
Antes de guardar una edificación hay que saber si su código catastral ya existe (RN-01). Antes de guardar una persona hay que saber si ya está en esa edificación (RN-06). La persona es la misma si coincide:
- el tipo y el número de documento, o
- si no tiene documento, el nombre normalizado y la fecha de nacimiento.

Es una búsqueda de pertenencia: ¿está la clave `k` en el conjunto de claves guardadas?

### 1.2 Alternativas
| Estructura | Búsqueda | Inserción | Por qué sí o por qué no |
|---|---|---|---|
| **Recorrido lineal** (comparar contra cada fila) | O(n) | O(1) más la búsqueda | El costo crece con cada edificación registrada. Con 6.043 filas, el plan descarta 6.042 para encontrar una (§1.5) |
| **Tabla hash en memoria** (un `set` de Python) | O(1) promedio; O(n) peor caso | O(1) promedio | Es la más rápida en teoría, pero no sirve aquí: <br>• Vive en la memoria de un proceso. Si el backend se reinicia, desaparece; Render reinicia el servicio cada vez que se duerme. <br>• Hay que reconstruirla leyendo toda la tabla: O(n) en cada arranque. <br>• No ve lo que inserta otro proceso u otra petición concurrente. Dos inspectores registrando el mismo código al mismo tiempo pasarían los dos. <br>• Ocupa O(n) de memoria duplicando lo que ya está en la BD |
| **Índice único B-tree** de PostgreSQL | **O(log n)** | **O(log n)** | Es persistente y transaccional. Lo comparten todas las peticiones, y la propia BD rechaza el duplicado de forma **atómica**. También sirve para ordenar y para buscar por rangos (§2.2). **Es la elegida** |

> **¿Y un índice hash de PostgreSQL?** Daría O(1) promedio y también sería persistente. Pero `UNIQUE` y los índices únicos **solo admiten B-tree**. La única forma de exigir unicidad con hash es una restricción `EXCLUDE USING hash (col WITH =)`, que se descartó por tres razones: no sirve para `ON CONFLICT`, no ordena ni busca por rangos (que el listado y los filtros sí necesitan, §2.2), y su ventaja sobre un B-tree de altura 2 (§1.4) es despreciable.

### 1.3 Implementación
| Regla | Índice | Código |
|---|---|---|
| RN-01: código catastral único | `UNIQUE (cadastral_code)` → `buildings_cadastral_code_key` | [`models.py`](../../backend/app/models.py#L83) · [`services/buildings.py` `_unit_of_work`](../../backend/app/services/buildings.py#L37) |
| RN-06 con documento | Único parcial `(building_id, document_type, document_number) WHERE document_type <> 'none'` → `uq_people_building_document` | [`models.py`](../../backend/app/models.py#L150) · [`services/people.py` `_unit_of_work`](../../backend/app/services/people.py#L57) |
| RN-06 sin documento | Único parcial `(building_id, normalized_name, birth_date) WHERE document_type = 'none'` → `uq_people_building_name_birth_date` | [`models.py`](../../backend/app/models.py#L158) · [`services/people.py` `normalize_name`](../../backend/app/services/people.py#L28) |

**No se consulta antes de insertar.** El servicio inserta directamente dentro de un *savepoint*, y si el índice rechaza la fila, traduce el `IntegrityError` a un 409 con el mensaje de la regla. Buscar primero y luego insertar serían dos operaciones separadas, y entre ellas otra petición podría insertar la misma clave: una condición de carrera del tipo *check-then-act*. Con el índice, la búsqueda y la inserción son **una sola operación atómica** de costo O(log n).

**Normalización del nombre.** [`normalize_name`](../../backend/app/services/people.py#L28) aplica a la cadena estos pasos, cada uno en un recorrido lineal O(L):
1. Descompone los caracteres con Unicode NFKD.
2. Quita las marcas combinantes, es decir, tildes y diéresis.
3. Colapsa los espacios internos y recorta los de los extremos.
4. Aplica `casefold`, el plegado de mayúsculas de Unicode. Es más amplio que pasar a minúsculas: por ejemplo, "ß" se convierte en "ss".

Así, "María  Pérez" y " maria perez" producen la misma clave. Se calcula una vez al guardar y queda en la columna `normalized_name`, de modo que la búsqueda en el índice compara cadenas ya normalizadas. **Costo por persona: O(L) para normalizar, más O(L · log m) para la búsqueda en el índice**, que con `L` acotado es O(log m).

### 1.4 Por qué O(log n), y qué tan pequeño es ese log
Un B-tree guarda las claves ordenadas en páginas de 8 KB, y cada página interna apunta a cientos de hijos. Buscar una clave recorre un solo camino de la raíz a una hoja, así que el costo es la **altura** del árbol: ⌈log<sub>b</sub> n⌉, donde `b` es el número de hijos por página.

| Índice | Páginas | Altura (raíz + hojas) |
|---|---|---|
| `buildings_cadastral_code_key` (6.043 claves de 30 caracteres) | 45 | **2** |
| `uq_people_building_document` (16.678 claves) | 132 | **2** |
| `uq_people_building_name_birth_date` (732 claves) | 11 | **2** |

Datos obtenidos con `bt_metap` en local. Con `b` ≈ 150 claves por página, un árbol de altura 3 alcanza para unos 3,4 millones de edificaciones. El volumen del proyecto multiplicado por 500 se buscaría leyendo **3 páginas**. Un recorrido lineal crece en la misma proporción que la tabla.

### 1.5 Evidencia: plan de ejecución
Búsqueda de un código catastral existente:
```
Index Scan using buildings_cadastral_code_key on buildings  (actual rows=1)
Execution Time: 0.036 ms
```
La misma consulta con los índices desactivados (`SET enable_indexscan = off`), que equivale al recorrido lineal:
```
Seq Scan on buildings  (actual rows=1)
  Rows Removed by Filter: 6042
Execution Time: 0.299 ms
```
Verificación de un documento repetido en una edificación: la resuelve solo el índice, sin leer la tabla.
```
Index Only Scan using uq_people_building_document on people  (actual rows=1)
Execution Time: 0.031 ms
```

---

## 2. Rango etario (RN-07)

### 2.1 Por persona: O(1)
La edad **no se guarda**, porque cambia cada día. Se calcula al mostrar a la persona:
- [`age(birth_date, today)`](../../backend/app/services/ages.py#L11) resta los años y quita uno si aún no ha pasado el cumpleaños. Usa una comparación de tuplas `(mes, día)` y un número constante de operaciones aritméticas: **O(1)**.
- [`age_range(birth_date, today)`](../../backend/app/services/ages.py#L18) compara la edad contra los tres cortes fijos (10, 18 y 60), así que hace a lo sumo 3 comparaciones: **O(1)**.

Mostrar la ficha con `k` personas cuesta O(k).

### 2.2 Para filtrar y contar: traducir el rango a un intervalo de fechas
Filtrar "personas de 60 o más" calculando la edad de cada fila obliga a evaluar la función en las `m` personas: O(m), sin poder usar ningún índice. La condición no es *sargable*: el índice está sobre `birth_date`, no sobre `edad(birth_date)`.

[`birth_date_bounds(range_, today)`](../../backend/app/services/ages.py#L49) invierte el problema. Calcula **una sola vez**, en O(1), el intervalo de fechas de nacimiento que corresponde al rango:

| Rango | Condición sobre `birth_date` (hoy = `t`) |
|---|---|
| 0–9 | `birth_date > t − 10 años` |
| 10–17 | `t − 18 años < birth_date <= t − 10 años` |
| 18–59 | `t − 60 años < birth_date <= t − 18 años` |
| 60+ | `birth_date <= t − 60 años` |

Una condición de rango sobre la columna indexada `ix_people_birth_date` se resuelve con un recorrido de rango del B-tree: **O(log m + r)**. Primero se baja hasta la primera fecha del intervalo y luego se leen solo las `r` personas que caen en él.

Los intervalos son **disjuntos y cubren todas las fechas**, así que cada persona cae en exactamente un rango. El caso del 29 de febrero se trata igual que en `age()` (en [`_years_before`](../../backend/app/services/ages.py#L40)), de modo que el filtro y la edad mostrada nunca discrepan.

Usan esta traducción:
- La **consulta con filtros** (RF-04-01): [`services/filters.py`](../../backend/app/services/filters.py#L41).
- Las **cifras públicas**: [`services/stats.py` `age_range_condition`](../../backend/app/services/stats.py#L27).

**En la consulta con filtros, el rango es una parte del costo, no el total.** Allí el intervalo va dentro del `EXISTS` que busca personas de cada edificación ([`filters.py`](../../backend/app/services/filters.py#L97)). PostgreSQL resuelve ese `EXISTS` como una **semi-unión por hash**, en tres pasos:
1. Con el índice de fechas obtiene las `r` personas del rango: O(log m + r).
2. Arma con ellas una tabla hash por `building_id`: O(r).
3. Recorre las edificaciones y conserva las que aparecen en esa tabla: O(n), o menos si otro filtro usa un índice, como la comuna.

Costo total: **O(n + log m + r)**. La parte que depende de las personas nunca recorre la tabla `people` completa. Plan real de `GET /api/buildings?age_range=60+`, armado con `building_conditions`:
```
Aggregate
  ->  Hash Semi Join  (actual rows=2650)
        Hash Cond: (buildings.id = people.building_id)
        ->  Seq Scan on buildings  (actual rows=6043)
        ->  Hash
              ->  Bitmap Heap Scan on people  (actual rows=3497)
                    ->  Bitmap Index Scan on ix_people_birth_date  (actual rows=3497)
                          Index Cond: (birth_date <= '1966-11-30'::date)
Execution Time: 2.026 ms
```
Con `comuna=19` además, el recorrido de edificaciones también usa su índice (`Bitmap Index Scan on ix_buildings_comuna`, 287 filas en lugar de 6.043).

### 2.3 Evidencia: plan de ejecución
Contar las personas de 0 a 9 años con el intervalo, que recorre solo la parte del índice que corresponde:
```
Index Only Scan using ix_people_birth_date on people  (actual rows=2131)
Execution Time: 0.226 ms
```
La misma pregunta calculando la edad en cada fila. Evalúa la función sobre las 17.410 personas y no puede usar el índice:
```
Seq Scan on people
  Filter: (EXTRACT(year FROM age('2026-11-30', birth_date)) < 10)
  Rows Removed by Filter: 15279
Execution Time: 3.357 ms
```
Las dos devuelven las mismas 2.131 personas. La primera lee 2.131 entradas del índice; la segunda, 17.410 filas.

---

## 3. Agregación de las cifras públicas (RF-05-01, BRIEF §11.1)
[`get_public_stats`](../../backend/app/services/public.py#L17) calcula las cifras en cada petición, siempre desde lo registrado (RF-05-03 CA-2). Hace tres consultas:

| Paso | Consulta | Complejidad |
|---|---|---|
| Edificaciones por comuna y sticker | `GROUP BY comuna, current_sticker` sobre las inspeccionadas ([`public.py`](../../backend/app/services/public.py#L24)) | **O(n)**: un recorrido más agregación por *hash*, O(1) promedio por fila. Hay como máximo `g` = 23 comunas × 3 stickers = 69 grupos |
| Personas por rango etario | **Un solo recorrido** con cuatro `COUNT(*) FILTER (WHERE <intervalo del rango>)` ([`public.py`](../../backend/app/services/public.py#L31)) | **O(m)**: cuatro comparaciones de fecha por persona, un número constante |
| Última actualización | `GREATEST(MAX(inspections.created_at), MAX(people.updated_at))` | **O(i + m)**, pero solo porque esas columnas no tienen índice (ver abajo) |
| Armar la respuesta | [`build_stats`](../../backend/app/services/stats.py#L39), en Python, sobre los `g` grupos | **O(g)**, con `g` ≤ 69: constante respecto a los datos |

**Total: O(n + m + i).** Hay que separar las dos partes:
- **Los conteos cuestan Θ(n + m), y eso es óptimo.** Un conteo exacto sin cifras precalculadas tiene que mirar cada edificación y cada persona al menos una vez.
- **El término `i` no es inevitable.** Sale de los dos `MAX`, que recorren su tabla porque `inspections.created_at` y `people.updated_at` no tienen índice. Con un índice B-tree en cada columna, cada `MAX` leería solo el extremo del árbol: O(log i + log m). No se agregó porque cada índice encarece todas las inserciones y la migración solo se justificaría por esta consulta. Con los volúmenes actuales, los dos recorridos tardan menos de un milisegundo. **Es una decisión de costo, no un límite del algoritmo.**

**Por qué un solo recorrido para los rangos.** Hacer cuatro consultas, una por rango, también es O(m), pero recorre las personas cuatro veces. `COUNT(*) FILTER` evalúa las cuatro condiciones en la misma pasada. El plan muestra un único `Aggregate` sobre un recorrido de solo índice:
```
Aggregate
  ->  Index Only Scan using ix_people_birth_date on people  (actual rows=17410)
Execution Time: 1.371 ms
```
y el conteo por comuna, un recorrido con agregación por *hash*:
```
HashAggregate  (actual rows=69)
  ->  Seq Scan on buildings  (actual rows=6043)
Execution Time: 0.938 ms
```

> DATA-MODEL §4.2 proponía contar con `GROUP BY` sobre un `CASE`. `COUNT(*) FILTER` es equivalente en complejidad, O(m) en una pasada, y deja cada rango como una columna, lo que simplifica armar la respuesta.

**Alternativa descartada: cifras precalculadas.** Una vista materializada o contadores actualizados en cada inserción darían una lectura en O(1) o O(g). A cambio, habría que mantenerlos de forma consistente en cada inspección y cada cambio de persona, y la pantalla podría mostrar cifras atrasadas, cuando RF-05-03 pide calcularlas desde lo registrado. Con los volúmenes del proyecto el cálculo lineal tarda milisegundos, así que no compensa esa complejidad.

---

## 4. Resumen
| Operación | Técnica | Complejidad | Código |
|---|---|---|---|
| Duplicado de edificación (RN-01) | Índice único B-tree, inserción atómica | O(log n); recorrido lineal O(n); hash en memoria O(1) promedio pero no persistente ni concurrente | [`services/buildings.py`](../../backend/app/services/buildings.py#L37) |
| Duplicado de persona (RN-06) | Índices únicos parciales B-tree + nombre normalizado | O(L) + O(L · log m), es decir O(log m) con `L` acotado | [`services/people.py`](../../backend/app/services/people.py#L28) |
| Edad y rango de una persona (RN-07) | Cálculo directo | O(1) | [`services/ages.py`](../../backend/app/services/ages.py#L11) |
| Filtrar por rango etario | Rango → intervalo de `birth_date` con índice | O(log m + r) en vez de O(m); en la consulta con filtros, O(n + log m + r) por la semi-unión con las edificaciones | [`services/ages.py` `birth_date_bounds`](../../backend/app/services/ages.py#L49) |
| Cifras públicas | `GROUP BY` + `COUNT FILTER` en un recorrido | Conteos Θ(n + m), óptimo; `MAX` sin índice O(i + m) | [`services/public.py`](../../backend/app/services/public.py#L17) |
