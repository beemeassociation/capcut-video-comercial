# El formato de un borrador de CapCut 10 (lo aprendido)

Lo que se sabe del formato por leer borradores reales de CapCut 9.9 y 10.0 beta en macOS y por abrir en CapCut copias escritas por `capas_capcut.py`. No hay documentación oficial: todo es observado. Cuando dice «se comprobó», se abrió en CapCut; lo demás es lectura de archivos.

## Regla de oro

**Nunca escribas en la carpeta de borradores con CapCut abierto.** CapCut guarda sus borradores e índices mientras corre y pisa lo que escribas (o lo deja a medias). Escribe con CapCut cerrado; CapCut encuentra las carpetas nuevas al abrirse. Para comprobar sin cerrar CapCut, escribe la copia en otra carpeta (`--probar`).

## Dónde están

macOS: `~/Movies/CapCut/User Data/Projects/com.lveditor.draft/`. Una carpeta por borrador, con el nombre que se ve en CapCut. Ahí mismo:

- `root_meta_info.json`: el índice de la lista de proyectos.
- `.recycle_bin/`: la papelera, con una carpeta por borrador borrado y su propio `root_meta_info.json`.
- `.cloud_cache_*`: caché de la nube; no se toca.

Los recursos descargados de la nube (efectos, LUT, sonidos de la biblioteca) están en `~/Movies/CapCut/User Data/Cache/` (`effect/<id>/…`, `music/<hash>.mp3`).

## Una carpeta de borrador

| Archivo | Qué es |
|---|---|
| `Timelines/project.json` | Desde CapCut 10: el proyecto con varias líneas de tiempo. `timelines` es la lista (cada una con `id`, `name`, `update_time` y, si se borró, `is_marked_delete`) y `main_timeline_id` dice cuál es la principal. |
| `Timelines/<id>/draft_info.json` | El contenido de una línea de tiempo (pistas, segmentos, materiales). Junto a él, `draft_info.json.bak` y `template-2.tmp` con lo mismo. |
| `draft_info.json` (raíz) | Copia de la línea principal. Los borradores anteriores a CapCut 10 tienen solo este, sin `Timelines/`. |
| `timeline_layout.json` | Qué líneas de tiempo se ven en el panel (`dockItems` con `timelineIds` y `timelineNames`). |
| `draft_meta_info.json` | Identidad del borrador: `draft_id`, `draft_name`, `draft_fold_path`, `draft_root_path`, `tm_draft_modified`, `tm_duration`. |
| `attachment_editing.json`, `attachment_pc_common.json`, `draft.extra`, `common_attachment/` | Anexos de la línea principal; la raíz refleja los de esa línea. |
| `Timelines/<id>/attachment/`, `attachment/` | Caché incremental de la edición. Si existe, CapCut la puede preferir a `draft_info.json`: al escribir una copia, se borra para que CapCut lea el JSON. |
| `.locked` | Lo crea CapCut mientras el borrador está abierto. No se copia. |

**Borradores cifrados.** CapCut cifra algunos borradores (por ejemplo, ciertos proyectos con más funciones de la nube; suelen traer `crypto_key_store.dat`). Su `draft_info.json` no empieza con `{` y no se puede leer. Las herramientas lo detectan y no hacen nada.

**Versión del formato.** `draft_info.json` trae `new_version`: 195.0.0 (CapCut 9.9.0), 196.0.0 (9.9.5), 197.0.0 (10.0.0-beta3). `capas_capcut.py` avisa si el borrador tiene otro.

## Dentro de `draft_info.json`

- **Tiempos en microsegundos** (1 s = 1 000 000). A 30 fps, un cuadro son 33 333 µs.
- `canvas_config` (ancho, alto), `fps`, `duration`.
- `tracks`: lista ordenada de pistas, cada una con `type` (`video`, `audio`, `text`, `effect`…), `name` (CapCut 10 muestra y conserva el nombre; se comprobó) y `segments`.
- `materials`: un diccionario de listas por tipo (`videos`, `audios`, `texts`, `speeds`, `effects`, `canvases`, `transitions`, `material_animations`, `sound_channel_mappings`, `placeholder_infos`, `vocal_separations`, `beats`…). Cada material tiene un `id`.
- **Segmento**: `material_id` (el material principal), `extra_material_refs` (ids de los materiales auxiliares: velocidad, lienzo, animación, transición, ajustes), `source_timerange` (el tramo del archivo), `target_timerange` (dónde cae en la línea), `speed`, `volume`, `clip` (escala, posición, rotación, alfa), `common_keyframes`, `track_render_index`, `render_index`.
- Cada elemento nuevo necesita **todos** los campos que pone CapCut. Por eso las herramientas no escriben formas a mano: clonan plantillas copiadas de borradores reales (`PLANTILLAS` en `capas_capcut.py`, con su origen en `_origen`).

## Velocidad

Un clip con velocidad lleva `speed` en el segmento **y** un material en `materials.speeds` (`type: speed`, `mode: 0`, `speed`, `curve_speed: null`) referido desde `extra_material_refs`. La duración en la línea es la duración de origen dividida por la velocidad, ajustada al cuadro; el rango de origen no cambia. `is_tone_modify: false` conserva el tono de la voz. Con velocidad, los clips siguientes se corren para que queden seguidos, sin huecos ni solapes. Una pista de audio propia (voz en off) no se puede correr sin desfasarse: las herramientas se niegan a cambiar la velocidad en ese caso.

## Ajuste de color («Ajustar»)

El panel «Ajustar» de un clip son 16 materiales en `materials.effects`, uno por parámetro y en este orden: `brightness` (v2), `contrast` (v3), `saturation` (v1), `sharpen` (v1), `highlight` (v3), `shadow` (v3), `white`, `black`, `clear`, `temperature` (v3), `tone` (v3), `fade`, `light_sensation`, `vignetting` (v1), `lut` y `smart_color_adjust`. Cada uno tiene `value` de −1 a 1 (el «+35» de la interfaz es 0.35). Sus ids van en `extra_material_refs` del clip **después** de la velocidad y del marcador, **antes** del lienzo, y el segmento lleva `enable_adjust: true`. La forma viene de un borrador de CapCut 9.9.0; en CapCut 10 todavía no se comprobó con una muestra propia.

## Fotogramas clave

`common_keyframes` es una lista de grupos, uno por propiedad (`property_type`: `KFTypeScaleX` para la escala uniforme, `KFTypeAlpha` para la opacidad…), cada uno con `keyframe_list` de puntos (`time_offset`, `values`, curva lineal). **`time_offset` va en el tiempo del material** (el clip de origen), no en el de la línea de tiempo. Con velocidad distinta de 1, la herramienta sigue la misma regla (sin muestra real de las dos cosas juntas).

- **Zoom**: grupo `KFTypeScaleX`. Escala 1,0 = el medio entra completo en el lienzo.
- **Fundidos y tarjeta del flash**: grupo `KFTypeAlpha` de 1 a 0 (o al revés). La tarjeta blanca del flash con esta forma se abrió en CapCut 10 y se aprobó.

## Orden de dibujo

- `track_render_index` = posición de la pista en `tracks`.
- Video: `render_index` = posición de la pista.
- Texto: `render_index` desde 14000 hacia arriba, sin repetir, en el orden en que se dibujan.
- Si se quita una pista, las que siguen bajan de lugar y hay que renumerar los dos índices como lo hace CapCut.
- Las pistas nuevas se crean en este orden: capas (B-roll), flashes, textos. Así la tarjeta del flash queda sobre el B-roll y bajo los textos.

## Transiciones y textos

- La transición «Flash blanco» (0,07 s) es un material en `materials.transitions` referido desde el clip que **sale** del corte.
- Textos: segmento con `material_id` a `materials.texts`; el contenido va en `content` como JSON con estilos por rango (`fill`, `strokes`, `effectStyle`). Las fuentes propias se guardan por ruta absoluta: no muevas la carpeta `fuentes/` después de crear una copia.

## Copiar un borrador

Lo que hace `capas_capcut.py` y abrió bien en CapCut:

1. Copiar la carpeta entera con otro nombre (sin `.locked`).
2. Dejar una sola línea de tiempo: borrar las otras carpetas de `Timelines/`, darle un id nuevo a la que queda y reescribir `project.json` y `timeline_layout.json`.
3. Borrar `attachment/` (caché incremental) y copiar los anexos de la línea a la raíz.
4. Escribir el `draft_info.json` nuevo en la raíz y en la carpeta de la línea (con su `.bak` y `template-2.tmp`).
5. **Identidad propia**: reemplazar en todos los `.json`, `.bak`, `.tmp` y `.extra` los ids viejos (línea de tiempo y proyecto) por ids nuevos, y en `draft_meta_info.json` poner `draft_id` nuevo, `draft_name`, `draft_fold_path` y `draft_root_path` de la copia. Si no, CapCut confunde la copia con el original.
6. Copiar los medios del plan dentro de la copia (`assets/capas/`).

No hace falta tocar `root_meta_info.json`: **CapCut descubre las carpetas nuevas al abrirse** y las agrega a la lista.

## `root_meta_info.json` y la papelera

`root_meta_info.json` tiene `all_draft_store` (una entrada por borrador, con `draft_name`, `draft_fold_path`, `draft_root_path`, `draft_json_file`, `draft_cover`, `tm_draft_create`, `tm_draft_modified`, `tm_draft_removed`…), `draft_ids` y `root_path`.

Para mandar una copia a la papelera sin abrir CapCut (lo hace `limpiar_copias.py`): mover su carpeta a `.recycle_bin/` y quitar su entrada de `all_draft_store`, guardando antes un respaldo del archivo. CapCut indexa la papelera al abrirse y la copia aparece en «Papelera», desde donde se recupera o se borra del todo. Cuando CapCut borra un proyecto él mismo, además lo anota en `.recycle_bin/root_meta_info.json` con `tm_draft_removed` en milisegundos.

## Lo que no se puede escribir

Viven en la nube de CapCut y no tienen un archivo local estable: plantillas de subtítulo, efectos de texto con nombre que no se hayan copiado de un borrador, transiciones con nombre (salvo «Flash blanco»), cambios de voz, filtros y LUT propios de CapCut. Tampoco hay muestra de fotogramas clave de posición (paneos).
