# Flujo completo, con sus comprobaciones

Cómo pasa un video del corte de la persona a una copia de CapCut editada. Todos los comandos se corren desde `scripts/`.

## Reparto del trabajo

| Parte | Quién |
|---|---|
| Cortes: dejar en un proyecto de CapCut solo lo que va, en orden | La persona, en CapCut |
| B-roll, subtítulos, sonidos, música, flashes, zooms, trazos rojos y llamado a la acción | El agente, con estas herramientas, sobre una copia |
| Correcciones finales | La persona, sobre la copia |

Se entrega un **proyecto de CapCut** que se puede corregir, no un video cerrado.

## Reglas del flujo

- **Nunca se modifica, renombra ni borra el proyecto de la persona.** Las herramientas solo leen el original y escriben una copia con otro nombre (por ejemplo `Mi video · capas v1`, después `v2`…).
- **CapCut cerrado mientras se escribe una copia.** CapCut guarda sus borradores mientras está abierto y pisaría lo escrito. `capas_capcut.py` y `limpiar_copias.py` se niegan a escribir si CapCut está abierto; `--probar` sí se puede usar con CapCut abierto.
- **Los medios de la copia no se mueven.** `capas_capcut.py` copia cada medio del plan dentro de la copia (`assets/capas/`); los clips del corte original siguen apuntando a su ruta de siempre.
- **No se exporta, publica ni sube nada** sin el visto bueno de la persona.

## Requisitos

- macOS con CapCut de escritorio (probado con CapCut 9.9 y 10.0 beta). Los borradores están en `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`.
- Python 3.9 o más nuevo, solo con la biblioteca estándar.
- `ffmpeg` y `ffprobe`.
- Para transcribir: [uv](https://docs.astral.sh/uv/) y `mlx-whisper` (lo trae `uv run --with`). `mlx-whisper` corre en Mac con Apple Silicon; en otra máquina, cambia `transcribir()` por otro Whisper que entregue tiempos por palabra.
- Una vez: `python3 descargar_kit.py` para bajar los efectos de sonido del kit, y agregar a mano los cuatro que lista (ver `sonidos/KIT.md`).

## Pasos

### 1. Ver el borrador

```sh
python3 capas_capcut.py --origen "Mi video" --info
```

Muestra las líneas de tiempo, sus pistas y cada segmento con sus tiempos y medios. `--origen` acepta el nombre del borrador o la ruta a su carpeta. Si el borrador tiene varias líneas de tiempo, todas las órdenes que siguen llevan `--linea "<nombre>"`.

Si dice que el borrador está **cifrado**, no se puede trabajar sobre él: CapCut cifra algunos borradores. Pide a la persona que duplique el proyecto en CapCut o que use otro.

Antes de seguir, guarda la huella del original para comprobar al final que no cambió:

```sh
ORIGEN="$HOME/Movies/CapCut/User Data/Projects/com.lveditor.draft/Mi video"
find "$ORIGEN" -type f ! -name '.locked' -print0 | sort -z | xargs -0 shasum | shasum > /tmp/huella-antes.txt
```

(CapCut reescribe algunos archivos del original cada vez que lo abre la persona: compara solo si nadie lo abrió entre medio.)

### 2. Transcribir

```sh
uv run -q --with mlx-whisper python transcribir_linea.py --origen "Mi video" \
    --linea "Línea de tiempo 01" --salida trabajo/mi-video [--hasta 54.4] [--velocidades 1,1.1,1.05]
```

Deja en `trabajo/mi-video/`: `audio.wav`, `palabras.json` (cortes de la pista principal, audios, frases y palabras con sus tiempos sobre la línea **final**) y `guion.md`. Si el plan va a recortar o cambiar la velocidad, se transcribe con el mismo `--hasta` y las mismas `--velocidades` para que los tiempos ya sean los finales.

Lee `guion.md` y corrige en `palabras.json` lo que Whisper escuchó mal (nombres de marca, productos, cifras). Una palabra mal escrita sale así en los subtítulos.

### 3. Escribir la guía

La guía es un JSON corto que dice qué va dónde: fin del gancho, ventanas donde la cara tiene que verse, banco de planos de B-roll (con ventanas `cuando` para los detalles que se nombran), llamado a la acción, voz, zooms, estilo. Formato completo: [guia-y-plan.md](guia-y-plan.md). Ejemplo: `scripts/ejemplo-guia.json`.

Valores por defecto recomendados: [reglas-de-edicion.md](reglas-de-edicion.md). Para elegir el B-roll por detalle de producto: [broll.md](broll.md). Si hay varios videos del mismo proyecto, conviene un generador de guías: [guia-por-proyecto.md](guia-por-proyecto.md).

### 4. Armar el plan

```sh
python3 armar_plan.py trabajo/mi-video/palabras.json trabajo/mi-video/guia.json trabajo/mi-video/plan.json \
    --informe trabajo/mi-video/informe.md
```

Si la guía tiene un error (clave desconocida, archivo que falta, valor raro), lo dice y no escribe nada. Lee el informe (ver «Cómo leer el informe»).

### 5. Probar sin tocar CapCut

```sh
PRUEBA=$(mktemp -d)
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" \
    --plan trabajo/mi-video/plan.json --nombre "Mi video · capas v1" --probar "$PRUEBA"
```

Escribe la copia completa en `$PRUEBA/Mi video · capas v1` y la comprueba: cada segmento con su material, ninguna pista con segmentos que se pisen y todos los medios del plan dentro de la copia. Si algo falla por culpa del plan, no deja nada escrito.

### 6. Comprobar que los cortes no cambiaron

```sh
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" --info --plan trabajo/mi-video/plan.json
python3 capas_capcut.py --origen "$PRUEBA/Mi video · capas v1" --info
```

La primera orden muestra la línea **final** que deja el bloque `principal` del plan (recorte y velocidad) con el lugar original de cada clip al lado. En la segunda, la pista principal de la copia tiene que tener los mismos clips, en el mismo orden y con el mismo rango de origen; solo pueden cambiar sus tiempos en la línea si el plan pidió recorte o velocidad. Si un clip falta, sobra o cambió de rango de origen, no sigas: revisa el plan.

### 7. Crear la copia en CapCut

Pide a la persona que **cierre CapCut** y corre lo mismo sin `--probar`:

```sh
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" \
    --plan trabajo/mi-video/plan.json --nombre "Mi video · capas v1"
```

No sobrescribe: si ya existe un borrador con ese nombre, falla. Usa `v2`, `v3`… CapCut encuentra la carpeta nueva al abrirse; no hace falta tocar `root_meta_info.json`.

### 8. Verificar

- La salida dice `Copia creada:` y `Origen (sin modificar):`.
- No hay un aviso `el borrador de origen usa N medio(s) que no están en el disco` nuevo. Si aparece, esos medios faltaban ya en el original: díselo a la persona.
- La huella del original es la misma:

  ```sh
  find "$ORIGEN" -type f ! -name '.locked' -print0 | sort -z | xargs -0 shasum | shasum | diff - /tmp/huella-antes.txt && echo "original sin cambios"
  ```

- Al abrir CapCut, la copia aparece en la lista con su nombre y ningún clip sale como «medio perdido».
- La primera vez que se usa una forma nueva (ver «Qué falta mirar» en [herramientas.md](herramientas.md)), pide a la persona que la mire en CapCut.

### 9. Correcciones

La persona abre la copia y corrige o pide cambios. Cada corrección se anota con su fecha y la regla que sale (ver el registro en [reglas-de-edicion.md](reglas-de-edicion.md)). Para la siguiente versión se cambia la guía, se vuelve a armar el plan y se crea `v2` desde el **mismo original**, no desde la copia anterior.

### 10. Limpiar copias viejas

```sh
python3 limpiar_copias.py --prefijo "Mi video · capas v" --excepto "Mi video · capas v3" --probar
python3 limpiar_copias.py --prefijo "Mi video · capas v" --excepto "Mi video · capas v3"
```

Mueve las copias a la papelera de CapCut (`.recycle_bin`), las quita de `root_meta_info.json` y deja un respaldo de ese archivo. Solo toca carpetas que creó `capas_capcut.py` (tienen `.generado_capas`), nunca el original de una copia, y se niega con CapCut abierto. Corre primero con `--probar` y muestra la lista a la persona antes de mover. Las copias se recuperan o se borran del todo desde «Papelera» en CapCut.

## Cómo leer el informe

`armar_plan.py --informe` escribe un Markdown con estas secciones:

| Sección | Qué mirar |
|---|---|
| Cifras | Reparto B-roll / cara (objetivo ~70 %), cantidad de planos y su duración media, efectos cada 10 s. |
| Qué mirar primero al abrir la copia | Lo que no tiene muestra comprobada en CapCut 10. Díselo a la persona. |
| Lista de control del brief | 12 puntos con `cumple`, `no cumple` o `a revisar a mano`. Un `no cumple` se arregla en la guía antes de crear la copia, salvo que la persona lo haya pedido así. |
| Avisos | Banco de B-roll chico, palabra clave que no está en la transcripción, archivo o fuente que falta, archivo de B-roll repetido más de `usos_por_archivo` veces. Cada aviso se resuelve o se explica. |
| Voz | Nivel medido y ganancia aplicada por clip. |
| Zooms, Flashes, Reparto de la imagen | Tramo por tramo, qué se ve y con qué efecto. Sirve para ubicar en CapCut lo que la persona quiera cambiar. |

`a revisar a mano` es lo que el generador no puede saber: si los planos muestran el producto en uso, si la voz se entiende, si recarga. Míralo en una hoja de cuadros del B-roll elegido o pide a la persona que lo mire.

La salida en consola resume lo mismo: cantidad de textos, planos, sonidos, y cada aviso.

## Qué no se puede poner por código

Viven en la nube de CapCut y se aplican a mano: plantillas de subtítulo, efectos de texto con nombre que no estén copiados en la herramienta, transiciones distintas de «Flash blanco», cambios de voz, filtros y LUT propios de CapCut. Si la persona los quiere, díselo como tarea para ella.
