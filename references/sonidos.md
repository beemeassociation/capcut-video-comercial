# Sonidos y música: cómo buscarlos y elegirlos

## Reglas de oficio

- **Uno por acción visible**, alineado a su golpe: `inicio del sonido = momento de la acción − «pico a» del archivo` (el segundo del golpe dentro del archivo; el kit lo trae medido en `sonidos/KIT.md`).
- **Rotar variantes.** El mismo whoosh diez veces se nota; el kit trae tres soplidos y dos pops para turnarlos.
- **Nunca sintetizados.** Los efectos hechos con ffmpeg (tonos, ruido filtrado) se rechazaron. Sirven los clásicos reconocibles: clic de mouse, obturador, whoosh, pop, campana.
- **Debajo de la voz.** El pico de un efecto queda entre 9 y 22 dB bajo los picos de la voz (medido en los reels de referencia). La prueba: la voz se sigue entendiendo entera.
- **Nada en los giros del guion** («no es que…»): ahí el silencio pega más que cualquier efecto.
- **Cuántos:** en un comercial de ritmo rápido, uno en cada cambio de plano (con planos de 1–1,5 s son 6–10 cada 10 s). En una pieza calma, unos pocos suaves, a lo sumo uno cada 8 s.

## Cómo copiar el sonido de una referencia

1. Baja el reel de referencia y separa la voz del resto (por ejemplo con `demucs`), o al menos escúchalo con audífonos varias veces.
2. Anota cada efecto: segundo, qué pasa en la imagen (corte, producto, texto, trazo), qué tipo de sonido es (soplido, clic, clic múltiple, obturador, pop, subida, campana) y cuánto dura.
3. Mide cuánto más bajo está cada efecto que la voz: `ffmpeg -i tramo.wav -af volumedetect -f null -` sobre un tramo solo con el efecto y otro solo con voz; la diferencia de `max_volume` es la «diferencia» de la fórmula de volumen.
4. Cuenta efectos cada 10 s y fíjate si hay música (y cuántos dB bajo la voz).
5. Busca un sonido **parecido** de cada tipo (abajo). No copies el archivo del creador: copia el gesto.

## Dónde buscar

| Fuente | Cómo | Derechos |
|---|---|---|
| **MyInstants** (`myinstants.com`) | Busca en inglés («mouse click», «camera shutter», «whoosh», «riser», «pop»). La página de cada sonido reproduce un `.mp3` de `https://www.myinstants.com/media/sounds/<archivo>.mp3`; esa URL se baja con `curl -L -o archivo.mp3 <url>`. Anota nombre y URL. | Los suben usuarios, sin licencia declarada. **Solo para orgánico.** |
| **Biblioteca de CapCut** | En CapCut, «Audio → Efectos de sonido», búsqueda por nombre en inglés. Para tenerlo como archivo: ponlo en un proyecto, cierra CapCut y busca en `~/Movies/CapCut/User Data/Cache/music/` el `.mp3` de esa duración (el nombre es un hash; el nombre real aparece en el `draft_info.json` del proyecto). | Con licencia dentro de CapCut. Fuera de CapCut, las condiciones no están claras: úsalo en videos que se editan y publican desde CapCut. |
| **Bibliotecas libres** (Pixabay, Mixkit, Freesound, la biblioteca de audio de YouTube) | Búsqueda por tipo de sonido; bajan `.mp3` o `.wav`. | Cada una tiene su licencia, y en Freesound cambia por archivo (CC0, CC-BY con atribución, CC-BY-NC sin uso comercial). **Lee la licencia de cada archivo** y anótala. Son la opción para pauta cuando la licencia permite uso comercial. |
| **Bibliotecas pagas** (Epidemic Sound, Artlist y similares) | Suscripción. | Licencia comercial clara mientras dure la suscripción. Lo más seguro para pauta. |

Cada video lleva un registro de fuentes (archivo, origen, URL o nombre, licencia). Las herramientas no lo escriben: anótalo aparte.

## Preparar un sonido

Antes de ponerlo en el kit o en un plan:

1. Quitar el silencio del principio y de la cola (si no, el golpe cae tarde).
2. Llevar el pico a −3 dBFS (así los volúmenes del plan son comparables entre sonidos).
3. Medir dónde quedó el golpe («pico a») y la duración.

`descargar_kit.py` hace los tres pasos con ffmpeg (`silenceremove` a −70 dB al inicio y −60 dB en la cola, `volume` hasta −3 dBFS) para los sonidos del kit. Para uno nuevo, usa sus funciones `procesar()` y `medir()` o las mismas órdenes de ffmpeg.

Si cambias un sonido del kit, conserva su nombre de archivo y actualiza su «pico a» en `SONIDOS` de `armar_plan.py` y en `KIT.md`.

## Volúmenes

- **Voz:** subirla a unos −16 LUFS en la línea de tiempo (`voz` en la guía; `armar_plan.py` mide cada clip y calcula la ganancia). Medir: `ffmpeg -i voz.wav -af ebur128 -f null -` (línea «I:»).
- **Efectos:** la columna «voz a −16 LUFS» de `KIT.md`. Fórmula para otro nivel de voz: `volumen = 10^((P95_voz + diferencia − pico_del_archivo) / 20)`.
- **Música (si va):** 14 dB bajo la voz, cerca de −30 LUFS con la voz a −16; sin ducking en los reels de referencia. Fundido de entrada de 0,5–2 s y de salida de 1,5–3 s. Las canciones con muchos graves tapan la voz: bájalas otros 3 dB o elige otra.
- **Mezcla final** (al exportar): los reels virales medidos están cerca de **−14 LUFS integrado** con el pico verdadero bajo −1 dBFS. CapCut no lo garantiza: mide el video exportado y, si hace falta, ajusta.
- Después de mezclar, **transcribe la mezcla**: si Whisper pierde palabras, algo está alto.

## Orgánico contra pauta

| | Orgánico | Pauta (anuncio pagado) |
|---|---|---|
| MyInstants | Sí, con riesgo bajo | **No** |
| Biblioteca de CapCut | Sí, publicando desde CapCut | Revisar las condiciones de CapCut Commercial |
| Canciones conocidas | Sí, si la plataforma las ofrece en su biblioteca | **No**, salvo licencia |
| Libres con licencia comercial, pagas | Sí | Sí |

Antes de pautar un video, **cambia** la música y los sonidos de MyInstants. Pregúntale a la persona el destino de cada video si no está claro.
