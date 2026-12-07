---
name: capcut-video-comercial
description: Edita videos comerciales y orgánicos de producto dentro de CapCut de escritorio (macOS) sobre una copia del proyecto que cortó la persona, con B-roll a pantalla completa, subtítulos, efectos de sonido, música, flashes, zooms, círculos y subrayados rojos dibujados a mano y llamado a la acción. Trae las herramientas en Python para transcribir una línea de tiempo, armar el plan y escribir la copia del borrador de CapCut, más reglas de edición probadas y cómo buscar sonidos y catalogar B-roll. Úsala siempre que haya que editar, montar o terminar un anuncio, reel, TikTok, short o video de lanzamiento en CapCut, agregar B-roll, subtítulos, sonidos, música, zooms o trazos rojos a un borrador de CapCut, hacer copias o versiones de un proyecto de CapCut, limpiar copias viejas, o leer o modificar un borrador de CapCut por código, aunque la persona no nombre la skill.
---

# Videos comerciales en CapCut

La persona corta su video en CapCut y deja solo lo que va. Esta skill hace el resto **sobre una copia** del proyecto: B-roll, subtítulos, sonidos, música, flashes, zooms, trazos rojos y llamado a la acción, cada cosa en una pista con nombre para que ella la corrija a mano. Se entrega un proyecto de CapCut, no un video exportado.

Todo el código está en `scripts/` (Python 3 con la biblioteca estándar, más `ffmpeg`/`ffprobe`). Los comandos de abajo se corren desde esa carpeta. Los mensajes de las herramientas están en español.

## Reglas que no se negocian

- **El proyecto de la persona nunca se modifica, renombra ni borra.** Las herramientas lo leen y escriben una copia con otro nombre (`Mi video · capas v1`, `v2`…). Si algo sale mal, el original sigue intacto: eso es lo que permite trabajar sin miedo.
- **CapCut cerrado mientras se escribe en su carpeta.** CapCut reescribe sus borradores mientras está abierto y pisaría la copia. Las herramientas se niegan a escribir con CapCut abierto; `--probar` escribe en otra carpeta y se puede usar con CapCut abierto.
- **Primero `--probar`, después la copia real.** La prueba arma la copia completa fuera de CapCut y la comprueba.
- **Las reglas de edición por defecto vienen de correcciones reales** (ver abajo). Si la persona o el brief dicen otra cosa, gana lo que digan. Cada corrección nueva se anota.
- **No inventes datos del producto** (nombres, precios, códigos, materiales). Salen de lo que dice quien habla o de la persona.
- **No exportes, publiques ni subas nada** sin el visto bueno de la persona.

## Antes de empezar

- Una vez: `python3 descargar_kit.py` baja los efectos de sonido del kit (no vienen en el repositorio por derechos) y lista cuatro que hay que agregar a mano desde CapCut. Sin el kit, `capas_capcut.py` se detiene con «no existe el archivo» en el primer sonido del plan.
- Pregunta, si no está claro: qué borrador y qué línea de tiempo, el destino (orgánico o pauta: cambia qué sonidos y música se pueden usar), dónde está el banco de B-roll y si quiere música.
- Requisitos y detalles de la instalación: [references/flujo.md](references/flujo.md).

## Flujo

1. **Ver el borrador.**
   `python3 capas_capcut.py --origen "Mi video" --info`
   Muestra líneas de tiempo, pistas y segmentos. Si dice «cifrado», no se puede: pide otro proyecto. Guarda la huella del original (comando en `flujo.md`) para comprobarla al final.

2. **Transcribir.**
   `uv run -q --with mlx-whisper python transcribir_linea.py --origen "Mi video" --linea "Línea de tiempo 01" --salida trabajo/mi-video`
   Con recorte o velocidad, agrega el mismo `--hasta` / `--velocidades` que llevará el plan. Lee `guion.md` y corrige en `palabras.json` lo mal escuchado (marcas, productos, cifras): así salen en los subtítulos.

3. **Escribir la guía** (`trabajo/mi-video/guia.json`): fin del gancho, ventanas donde se ve la cara, banco de B-roll con ventanas `cuando` para cada detalle que se nombra, llamado a la acción, voz, zooms, estilo. Formato: [references/guia-y-plan.md](references/guia-y-plan.md); ejemplo: `scripts/ejemplo-guia.json`. Para varios videos de un mismo proyecto, escribe un generador: [references/guia-por-proyecto.md](references/guia-por-proyecto.md).

4. **Armar el plan.**
   `python3 armar_plan.py trabajo/mi-video/palabras.json trabajo/mi-video/guia.json trabajo/mi-video/plan.json --informe trabajo/mi-video/informe.md`
   Lee el informe (abajo) y arregla la guía hasta que no queden avisos sin explicar.

5. **Probar.**
   `python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" --plan trabajo/mi-video/plan.json --nombre "Mi video · capas v1" --probar "$(mktemp -d)"`
   Si el plan rompe algo, no escribe nada y dice por qué.

6. **Comprobar que los cortes no cambiaron.** `--info --plan trabajo/mi-video/plan.json` sobre el original muestra la línea final; `--info` sobre la copia de prueba tiene que mostrar los mismos clips, en el mismo orden y con el mismo rango de origen. Solo sus tiempos cambian si el plan pidió recorte o velocidad.

7. **Crear la copia.** Pide a la persona que cierre CapCut y corre el paso 5 sin `--probar`. No sobrescribe: si el nombre existe, usa la versión siguiente.

8. **Verificar.** La salida dice `Copia creada` y `Origen (sin modificar)`; no hay medios nuevos que falten; la huella del original no cambió; al abrir CapCut la copia aparece y ningún clip sale como medio perdido. Dile a la persona qué mirar primero (sección del informe).

9. **Correcciones.** Lo que la persona cambie o pida se anota con fecha y la regla que sale. La versión siguiente se arma desde el **mismo original**, cambiando la guía.

Detalle de cada paso y sus comprobaciones: [references/flujo.md](references/flujo.md).

## Cómo leer el informe

| Sección | Qué hacer |
|---|---|
| Cifras | Reparto B-roll / cara cerca de 70 / 30, planos de 1–1,5 s, efectos cada 10 s. |
| Lista de control del brief | Cada `no cumple` se arregla en la guía, salvo que la persona lo haya pedido así. `a revisar a mano` (producto en uso, voz clara, si recarga) lo miras en el material o se lo dices a la persona. |
| Avisos | Banco chico, palabra que no está en la transcripción, archivo o fuente que falta, archivo repetido. Resuélvelos o explícalos. |
| Qué mirar primero al abrir la copia | Formas sin muestra comprobada en CapCut 10: pásaselas a la persona. |
| Voz, zooms, flashes, reparto | Tramo por tramo, para ubicar en CapCut lo que quiera cambiar. |

## Reglas de edición por defecto

Resumen de [references/reglas-de-edicion.md](references/reglas-de-edicion.md), donde está el porqué de cada una y cuáles fueron correcciones:

- B-roll a pantalla completa en ~70 % del video, planos de 1,0–1,5 s, del banco de la marca; un mismo archivo como mucho dos veces (`usos_por_archivo: 2`); el detalle muestra el producto exacto que se nombra.
- Textos: **solo subtítulos abajo y quietos y un «HAZ CLIC ACÁ 👇» rojo abajo**. Nada arriba (ni título, ni palabras grandes).
- **Sin color grading.** Sin música salvo que la pidan.
- Clic en cada cambio de plano, flashes en las entradas y salidas del B-roll, zooms a la cara, 2–3 círculos o subrayados rojos sobre detalles.
- Velocidad 1,0–1,1 por clip (más lento en gancho, producto y llamado a la acción).
- Voz a −16 LUFS. Efectos reales (MyInstants, CapCut), nunca sintetizados.
- Lanzamientos: primero el proceso, la prenda terminada al final.
- Piezas personales: `estilo: "calmo"` (planos largos con fundido, sin clics ni flashes, música bajo la voz).

## Sonidos y B-roll

- Buscar, elegir y nivelar sonidos y música, copiar el sonido de una referencia, y qué se puede usar en orgánico y en pauta: [references/sonidos.md](references/sonidos.md). El kit con sus volúmenes medidos: `scripts/sonidos/KIT.md`.
- Bajar un banco de Drive (manifiesto con `colocar_descarga.py`, ≥10 GB libres), catalogarlo por detalle con hojas de contacto y elegir planos por lo que se dice: [references/broll.md](references/broll.md).

## Limpiar copias viejas

```sh
python3 limpiar_copias.py --prefijo "Mi video · capas v" --excepto "Mi video · capas v3" --probar
python3 limpiar_copias.py --prefijo "Mi video · capas v" --excepto "Mi video · capas v3"
```

Mueve las copias a la papelera de CapCut y las quita de su índice (con respaldo). Solo toca carpetas que creó `capas_capcut.py`, nunca el original de una copia, y se niega con CapCut abierto. Muestra la lista de `--probar` a la persona antes de mover.

## Referencias

| Archivo | Cuándo leerlo |
|---|---|
| [references/flujo.md](references/flujo.md) | Requisitos, cada paso con sus comandos y comprobaciones, el informe. |
| [references/guia-y-plan.md](references/guia-y-plan.md) | Al escribir una guía: todas sus claves y qué hace `armar_plan.py` con cada una. |
| [references/herramientas.md](references/herramientas.md) | Al escribir o corregir un plan a mano: esquema completo de `capas_capcut.py`, pruebas y límites. |
| [references/formato-borrador-capcut.md](references/formato-borrador-capcut.md) | Al leer o tocar un borrador de CapCut por código, o si una copia no abre bien. |
| [references/reglas-de-edicion.md](references/reglas-de-edicion.md) | Antes de la primera guía de un proyecto y al anotar correcciones. |
| [references/sonidos.md](references/sonidos.md) | Al elegir o cambiar sonidos o música, o si el video se va a pautar. |
| [references/broll.md](references/broll.md) | Al bajar o catalogar un banco de B-roll. |
| [references/guia-por-proyecto.md](references/guia-por-proyecto.md) | Cuando hay varios videos del mismo proyecto. |

Pruebas: `cd scripts && python3 -m unittest`. Las que necesitan un borrador real de muestra se saltan con un aviso si no está (ver «Pruebas» en `herramientas.md`).
