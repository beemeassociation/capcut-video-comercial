# Herramientas: capas_capcut.py

Toma un borrador de CapCut que el usuario ya cortó, hace una **copia con otro nombre** y le agrega capas a la copia a partir de un plan en JSON: textos, tarjetas de B-roll con fundidos, efectos de sonido, música, flashes, zooms y un ajuste de color. También puede recortar, cambiar la velocidad (global o por clip) y quitar textos de relleno del borrador. Después el usuario abre la copia en CapCut y corrige a mano.

Es el paso «capas» del flujo de [flujo.md](flujo.md). Las rutas de este documento son relativas a `scripts/`.

- El borrador original **nunca se escribe**. Solo se lee.
- Cada elemento agregado es un elemento normal de CapCut (texto, clip, audio, transición, fotograma clave), en una pista con nombre.
- Los medios del plan se copian dentro de la copia, en `assets/capas/`, y se enlazan con ruta absoluta. Así no se rompen si se mueve el archivo de origen.
- Solo usa la biblioteca estándar de Python, más `ffprobe` (viene con ffmpeg) para medir los medios.

## Uso

```sh
cd <carpeta de la skill>/scripts

# 1. Ver qué hay en el borrador: líneas de tiempo, pistas, segmentos con sus tiempos y medios.
python3 capas_capcut.py --origen "Mi video" --info

# 2. Probar el plan sin tocar CapCut: escribe la copia completa en una carpeta aparte.
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" \
    --plan plan.json --nombre "Mi video · capas v1" --probar /ruta/a/una/carpeta

# 3. Crear la copia en CapCut. Hay que cerrar CapCut antes.
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" \
    --plan plan.json --nombre "Mi video · capas v1"
```

| Opción | Qué hace |
|---|---|
| `--origen` | Nombre del borrador en la carpeta de CapCut, o la ruta a su carpeta. |
| `--linea` | Nombre de la línea de tiempo. Es obligatorio si el borrador tiene más de una. |
| `--info` | Muestra líneas de tiempo, pistas y segmentos. No escribe nada. Sirve también para revisar una copia ya creada. Con `--plan` muestra la línea de tiempo **final** que deja el bloque `principal` del plan (recorte y velocidad), con el lugar original de cada clip al lado. |
| `--plan` | El archivo JSON con las capas. |
| `--nombre` | Nombre del borrador nuevo. |
| `--probar CARPETA` | Escribe la copia en `CARPETA/<nombre>` y no toca la carpeta de borradores de CapCut. Se puede usar con CapCut abierto. `CARPETA` no puede estar dentro de la carpeta de CapCut. |

Sin `--probar`, la herramienta se niega a correr si CapCut está abierto o si ya existe un borrador con ese nombre. Nunca sobrescribe.

La copia de `--probar` es para revisar: sus medios apuntan a `CARPETA`. No la muevas a mano a CapCut; para instalarla, cierra CapCut y corre lo mismo sin `--probar`.

La copia queda con **una sola línea de tiempo**: la elegida, ya con las capas. Es el mismo procedimiento de un montador anterior, cuyas copias abrieron bien en CapCut. CapCut encuentra la carpeta nueva al abrirse; no hace falta tocar `root_meta_info.json`.

## El plan

Un objeto JSON con estas listas, todas opcionales. Hay un ejemplo completo en `ejemplo-plan.json` (sus rutas de medios son de ejemplo: cámbialas por las tuyas).

Reglas comunes:

- Los tiempos van en **segundos sobre la línea de tiempo ya cortada**. Se ajustan al cuadro (30 fps: 0,033 s).
- `x` e `y` son las coordenadas de CapCut: de −1 a 1, con 0 en el centro. `y` positivo es hacia arriba.
- Los colores van como `#RRGGBB`.
- Las rutas relativas se buscan desde la carpeta del plan.
- `pista` es el nombre de la pista. Si dos elementos se pisan en la misma pista, el que empieza después queda en `<pista>_2` (o `_3`…) y la herramienta avisa. Vale también contra las pistas con nombre que ya tenga el borrador.
- Los elementos se colocan por orden de inicio, venga el plan en el orden que venga. Así se usan las pistas justas: si a lo sumo se enciman tres subtítulos a la vez, quedan `subtitulos`, `subtitulos_2` y `subtitulos_3`, y ninguna más. Probado con 250 subtítulos y 40 capas.
- Cada elemento acepta una clave `nota`, que se ignora.
- Una clave que no existe es un error (así no pasa desapercibido un error de tipeo). Si el plan tiene un error, no se escribe nada.
- Lo que pasa del final de la línea de tiempo se recorta, con aviso. La duración del video no cambia.

### `principal`: recorte, velocidad y volumen de la pista principal

```json
"principal": {"hasta": 37.8, "velocidad": 1.5, "volumen": 6.0,
              "tramos": [{"desde": 3.1, "hasta": 3.9, "volumen": 0.0}]}
"principal": {"velocidades": [1.0, 1.1, 1.0, 1.1, 1.05]}
```

| Clave | Qué es |
|---|---|
| `desde`, `hasta` | Recorte, en segundos de la línea de tiempo **original**. La copia conserva solo los clips que quedan dentro y los corre al segundo 0. |
| `velocidad` | De 0,5 a 3. Cambia la velocidad de **todos** los clips de la pista principal. Si un clip ya tenía otra velocidad, se multiplica. |
| `velocidades` | Una velocidad por clip de la pista principal, de 0,5 a 3, en orden y **contando después del recorte** (`--info --plan` muestra esos clips). La lista tiene que tener exactamente un valor por clip. No se puede usar junto con `velocidad`. Sirve para «jugar con el ritmo», por ejemplo alternando 1 y 1,1. |
| `volumen` | Multiplicador para **todos** los clips, de 0 a 10. Es el mismo número que CapCut guarda en el clip (1.0 = sin cambio; en los proyectos de la marca la voz va entre 3,6 y 7,1). |
| `tramos[]` | Opcional: `{"desde", "hasta", "volumen"}` para silenciar o bajar una parte. Gana sobre `volumen`. |

**Orden y tiempos.** Primero se aplica el recorte y después la velocidad. Todos los demás tiempos del plan (`textos`, `capas`, `sonidos`, `musica`, `flashes`, `zooms` y `principal.tramos`) van en la línea de tiempo **final**, la que queda después del recorte y la velocidad. Para ver dónde cae cada clip en esa línea: `python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" --info --plan plan.json`. Es la misma convención del bloque `principal` que escribe `transcribir_linea.py` en `palabras.json`, y los límites coinciden con los suyos a menos de un cuadro.

**Recorte.** `desde` y `hasta` tienen que caer en un límite de clip, con un cuadro de tolerancia. Si no, la herramienta falla y dice los límites más cercanos: nunca parte un clip. Los clips que quedan afuera se quitan de la copia junto con sus materiales; el original no cambia. Si el borrador trae otras pistas propias, lo que queda dentro del recorte se corre igual, lo que queda afuera se quita, y si un elemento cruza el límite la herramienta falla y lo dice. Una pista propia que queda **entera** fuera del recorte (por ejemplo B-roll estacionado después del final del video) se quita de la copia con sus materiales, y el resumen lo dice. Las pistas que siguen bajan un lugar y se renumera su orden de dibujo. Un recorte con `hasta` en el final del último clip también quita lo que sobresale después.

**Velocidad.** Vale igual para `velocidad` y para `velocidades`: cada clip dura su duración de origen dividida por (su velocidad anterior × la nueva). Un clip con velocidad nueva 1 no cambia su velocidad, solo se corre. El rango de origen de cada clip no cambia: lo que cortó el usuario sigue cortado en el mismo punto. Cada clip pasa a durar su duración de origen dividida por la velocidad y empieza donde termina el anterior. Cada límite se ajusta al cuadro sobre el tiempo acumulado exacto, así que el error no se acumula: ningún límite queda a más de medio cuadro del valor exacto. Se escribe como lo hace CapCut en `1126 (1)`, que tiene un clip con voz a 1,43: el campo `speed` del clip y el del material `speeds` al que apunta. El tono de la voz lo decide el campo `is_tone_modify` del clip: en `false`, que es como está en ese clip real y en todos los de `1202`, CapCut conserva el tono. La herramienta no lo toca, y avisa si algún clip lo trae activado.

Los fotogramas clave que un clip ya tenía no se mueven: CapCut los guarda en el tiempo del material, así que siguen cayendo sobre el mismo momento de la imagen. Los `zooms` del plan se calculan con la velocidad nueva de cada clip. Con la velocidad cambiada, los textos propios del borrador se corren y se estiran con los clips. Un elemento propio con audio o video (por ejemplo la voz en off de «chantas») no cambia de velocidad: solo se corre, y solo si en su tramo la línea no cambia de ritmo (todos los clips que abarca quedan a velocidad nueva 1). Si abarca clips con la velocidad cambiada, la herramienta falla y dice cuál es, porque quedaría desfasado.

**Volumen.** No cambia cortes ni tiempos. Un tramo tiene que empezar donde empieza un clip y terminar donde termina un clip (puede abarcar varios), en tiempos de la línea final.

### `textos[]`

| Clave | Por defecto | Qué es |
|---|---|---|
| `desde`, `hasta`, `texto` | obligatorias | Tramo y contenido. `\n` es salto de línea. |
| `pista` | `textos` | Por ejemplo `gancho`, `subtitulos`, `palabras`, `cta`. |
| `tamano` | 15 | Tamaño de fuente de CapCut. |
| `escala` | 1.0 | Escala del texto en pantalla (la marca usa tamaño 15 con escala 1,0 a 1,4). |
| `x`, `y`, `rotacion` | 0 | Posición y grados. |
| `color` | `#FFFFFF` | |
| `negrita`, `cursiva`, `subrayado` | false | |
| `fuente` | fuente del sistema de CapCut | Ruta a un `.ttf` u `.otf`. Se copia dentro de la copia. |
| `alineacion` | `centro` | `izquierda`, `centro` o `derecha`. |
| `ancho_max` | 0.82 | Ancho máximo de línea, como fracción del lienzo. |
| `caja` | — | Caja de fondo: `{"color", "alfa", "radio", "ancho", "alto"}`. `true` da una caja negra redondeada (la del gancho de la marca). |
| `contorno` | — | `{"color", "ancho"}`. `ancho` 0.08 es el valor que deja CapCut. |
| `sombra` | — | `{"color", "alfa", "distancia", "angulo", "difuminado"}`. |
| `entrada` | — | Animación de entrada: un nombre, o `{"nombre", "duracion"}`. |
| `efecto` | — | Efecto de texto: un nombre, o `{"nombre", "color", "intensidad", "rango"}`. |
| `resaltar[]` | — | Partes del mismo texto con otro estilo: `{"palabra": "X"}` (todas las veces que aparece, sin distinguir mayúsculas) o `{"desde": 0, "hasta": 5}` (posiciones de carácter), más `color`, `tamano`, `negrita`, `cursiva`, `subrayado`. |

Animaciones de `entrada` disponibles. Son las cinco que aparecen en proyectos del usuario hechos en CapCut, copiadas tal cual:

- `Aparición progresiva` (alias `fundido` o `fade`)
- `Acercamiento` (alias `zoom`)
- `Aparición hacia abajo`
- `Deslizamiento hacia arriba`
- `Deslizar hacia la derecha`

Cada una usa un recurso de la caché de CapCut de esta máquina (`~/Movies/CapCut/User Data/Cache/effect/…`). Si el recurso no está, el texto queda sin animación y la herramienta avisa.

No hay `salida` ni `bucle`: en los proyectos legibles de esta máquina no existe ninguna animación de salida ni en bucle de texto de la que copiar la forma (solo hay de entrada). Se ponen a mano en CapCut.

Efectos de `efecto` disponibles. Son los tres que el usuario usó en sus proyectos, copiados tal cual con sus recursos de la caché:

| Nombre | Alias | Qué es | Valores copiados |
|---|---|---|---|
| `DeepGlow` | `glow`, `brillo` | Brillo alrededor del texto (panel «Brillo» de CapCut) | rojo `#ff0000`, intensidad 0,37, rango 0,45 |
| `neón brillante` | `neon`, `led` | Brillo tipo neón | amarillo `#f4c70f`, intensidad 0,54, rango 0,40 |
| `ART EN ANIMATED FIRE BURNING EFFECT` | `fuego` | Efecto de texto animado de fuego | no tiene ajustes |

En los dos de brillo, `color` (`#RRGGBB`), `intensidad` y `rango` (de 0 a 1) cambian los valores copiados. Por ejemplo, un título con luz LED celeste: `"efecto": {"nombre": "glow", "color": "#00E5FF", "intensidad": 0.8}`. Si el recurso no está en la caché, el texto queda sin efecto y la herramienta avisa. Los demás efectos de texto y las plantillas de subtítulo viven en la nube de CapCut: se ponen a mano.

### `capas[]`: video o imagen encima de la toma

| Clave | Por defecto | Qué es |
|---|---|---|
| `archivo`, `desde` | obligatorias | Video o imagen (`.png`, `.jpg`, `.webp`…). |
| `hasta` | lo que dure el video | Obligatoria en imágenes. Si el video no alcanza, se acorta con aviso. |
| `inicio_fuente` | 0 | Desde qué segundo del archivo arranca. |
| `ajuste` | `encajar` | `encajar`: el medio entra completo en el lienzo (la escala 1,0 de CapCut). `cubrir`: se agranda lo justo para llenar todo el lienzo, sin franjas. |
| `escala` | 1 | Multiplica sobre el resultado de `ajuste`. Con `cubrir`, 1.05 es un leve acercamiento. |
| `escala_hasta` | — | Empuje lento y lineal: la escala va de `escala` a `escala_hasta` durante todo el clip (fotogramas clave de escala, como en `zooms`). También multiplica sobre `ajuste`. |
| `x`, `y`, `rotacion`, `opacidad` | 0, 0, 0, 1 | |
| `pista` | `capas` | |
| `volumen` | 0 | |
| `entrada_pop` | — | Entrada con rebote por fotogramas clave de escala: un número (duración en segundos) o `{"duracion": 0.2, "desde_escala": 0.6, "rebote": 1.08}`. |
| `fundido_entrada`, `fundido_salida` | 0 | Segundos de fundido desde y hacia transparente, con fotogramas clave de opacidad (`KFTypeAlpha`, la misma forma que la tarjeta del flash). Llegan hasta `opacidad`. Se combinan con `escala_hasta` y `entrada_pop`. Si suman más que la capa, se acortan en proporción, con aviso. |

**Fundido encadenado entre dos tomas de B-roll.** Encima las tomas un tiempo igual al fundido y dale `fundido_entrada` a la que entra. Una capa con `fundido_entrada` va siempre en una pista **más arriba** que todo lo que tiene debajo en su familia (`broll`, `broll_2`…) durante su tramo; así el fundido se ve sobre la toma anterior. No le des `fundido_salida` a la toma de abajo en el tramo encimado: las dos se volverían transparentes a la vez y se vería la toma principal por debajo. Para que la última toma vuelva a la persona, sí lleva `fundido_salida`.

Ejemplo: `{"desde": 1, "hasta": 3, "fundido_entrada": 0.3}`, `{"desde": 2.5, "hasta": 4.5, "fundido_entrada": 0.5}`, `{"desde": 4, "hasta": 6, "fundido_entrada": 0.5, "fundido_salida": 0.4}`, todas en `broll`.

Costo: una cadena de tomas encimadas con fundido usa una pista más por cada toma encimada con la anterior (`broll`, `broll_2`, `broll_3`…), porque cada una tiene que quedar sobre la anterior. Cuando hay un hueco sin B-roll, la siguiente vuelve a `broll`. Sin fundido de entrada, el reparto es el compacto de siempre (dos tomas encimadas a la vez usan dos pistas).

No hay `x_hasta` ni `y_hasta` (paneo): en los borradores legibles de esta máquina no hay fotogramas clave de posición escritos por CapCut en un `draft_info.json`. Solo aparecen `KFTypePositionX`/`KFTypePositionY` en un archivo interno de `1127` (`attachment/patch/mini_draft.json`), con otra forma. El movimiento se hace con `escala_hasta` y `zooms`.

No hay `borde`: el formato de CapCut solo tiene trazo para máscaras, no para un clip. Si la tarjeta lleva borde, tiene que venir dibujado en la imagen o el video.

No hay `entrada` con animaciones de CapCut para capas: en los proyectos legibles de esta máquina ningún clip de video tiene una animación puesta (sus listas de animación están vacías), así que no hay forma real que copiar. Para la entrada está `entrada_pop`; las animaciones de clip de CapCut se ponen a mano.

**Cómo calcula `cubrir`.** Mide el archivo con `ffprobe` y respeta su rotación: un video de teléfono grabado vertical cuenta como vertical aunque esté guardado acostado. Con `entrada_pop` y `escala_hasta` juntos, primero entra con rebote y después empuja hasta el final.

**Clips horizontales en lienzo vertical.** Un 16:9 en el lienzo 9:16 se agranda 3,16 veces: se ve solo la franja central, un 32 % del ancho del clip, y pierde nitidez (de un 1920×1080 se usan unos 608×1080 píxeles para llenar 1080×1920). `x` mueve el encuadre hacia los lados; el clip sigue cubriendo mientras `x` esté entre −2,16 y 2,16 (con `escala` 1). Si la escala, la posición o la rotación dejan franjas, la herramienta avisa y dice el margen. Para B-roll a pantalla completa conviene material vertical; un clip vertical 9:16 cubre con escala 1.

### `sonidos[]`

| Clave | Por defecto | Qué es |
|---|---|---|
| `archivo`, `en` | obligatorias | `en` es el segundo donde suena. |
| `volumen` | 1.0 | Los SFX de memes van bien a 0,45. |
| `pista` | `sfx` | Los que se pisan quedan solos en `sfx_2`, `sfx_3`… |
| `desde_fuente`, `duracion` | 0, todo | Para usar solo una parte del archivo. |

Cómo buscar y elegir sonidos: [sonidos.md](sonidos.md). El kit de `armar_plan.py` está en `sonidos/KIT.md`.

### `musica`: un objeto, o una lista si hay varios tramos

| Clave | Por defecto | Qué es |
|---|---|---|
| `archivo` | obligatoria | |
| `desde_fuente` | 0 | Desde qué segundo de la canción arranca. |
| `volumen` | 1.0 | |
| `fundido_entrada`, `fundido_salida` | 0 | En segundos. |
| `desde`, `hasta` | 0, final | Tramo de la línea de tiempo. Se recorta al largo del video. |
| `pista` | `musica` | |

Si la canción es más corta que el tramo, termina antes y la herramienta avisa. No se repite.

### `flashes[]`

| Clave | Por defecto | Qué es |
|---|---|---|
| `en` | obligatoria | Segundo del flash. |
| `modo` | `auto` | `auto`, `transicion` o `capa`. |
| `duracion` | 2 cuadros (transición), 0,2 s (tarjeta) | |
| `opacidad` | 0.9 | Solo para la tarjeta. |
| `pista` | `flashes` | Solo para la tarjeta. |

Hay dos construcciones, y `auto` elige:

1. **Transición «Flash blanco»**, si hay un corte de la pista principal a 2 cuadros o menos de `en`. Es la misma transición de 0,07 s que el usuario usa en sus proyectos (copiada de `1122 (1)`). Queda en ese corte, como cualquier transición de CapCut, y se cambia o se borra desde ahí. No mueve los cortes.
2. **Tarjeta blanca** a pantalla completa que se apaga, si no hay un corte cerca. Es una imagen blanca en la pista `flashes`, con dos fotogramas clave de opacidad.

Si el corte ya tiene una transición puesta por el usuario, no se agrega nada y se avisa.

### `color`: ajuste «Ajustar» de CapCut en cada clip

```json
"color": {"look": {"contrast": 0.35, "saturation": 0.2, "temperature": -0.05, "sharpen": 0.1},
          "compensar": true, "pistas": ["principal", "broll"]}
```

| Clave | Por defecto | Qué es |
|---|---|---|
| `look` | todo en 0 | Valores del panel «Ajustar», de −1 a 1. Son los valores del JSON: el «+35» de la pantalla de CapCut es 0.35. Claves: `brightness`, `contrast`, `saturation`, `highlight`, `shadow`, `white`, `black`, `sharpen`, `light_sensation`, `temperature`, `tone`, `fade`, `vignetting`. Las que faltan quedan en 0. |
| `compensar` | false | Suma a cada clip una compensación de exposición y balance de blancos medida en un cuadro del medio de ese clip, para que las tomas se parezcan entre sí. |
| `pistas` | `["principal"]` | `principal` es la pista principal del corte (después del recorte). `broll` son todas las capas de video o imagen del plan cuya `pista` no es `flashes`. |

Cada clip recibe su propio ajuste, con la forma copiada de `1122 LOOK 00 Base equilibrada`: 16 materiales en `materials.effects` (los 13 de arriba más `clear`, `lut` y `smart_color_adjust`, que quedan como en la muestra) y sus referencias en el clip, después de velocidad y marcador y antes del lienzo. La herramienta no toca un clip que ya trae un ajuste hecho en CapCut, y avisa.

**Compensación.** Usa `medir()` y `compensacion()` de un generador de looks externo (`generar_looks.py`), copiadas dentro de la herramienta: lee con ffmpeg un cuadro del medio del rango de origen de cada clip, corrige brillo (y sombras si es oscuro, luces y blancos si está quemado) y lleva la temperatura y el matiz de cada clip hacia la mediana de todos los clips medidos. El valor final es look + compensación, acotado a −1..1.

**Material de teléfono.** Las tomas principales son iPhone SDR (Rec.709). Si un clip es HDR HLG (`color_transfer` `arib-std-b67`, como parte del B-roll), no se compensa: lleva solo el look y la herramienta lo avisa con el nombre del archivo. Si no se puede leer un cuadro de un clip (medio que falta), también lleva solo el look, con aviso.

### `quitar_textos`: textos de relleno del borrador

```json
"quitar_textos": ["Texto predeterminado"]
```

Lista de textos exactos. Cada texto de la línea de tiempo cuyo contenido es exactamente uno de ellos se quita de la copia junto con sus materiales (el texto y su animación). No se toca nada más: la pista queda, vacía si era lo único que tenía. Se aplica antes que todo lo demás. El resumen dice cuántos se quitaron, y la herramienta avisa si un texto de la lista no estaba.

### `zooms[]`: sobre los clips de la pista principal

| Clave | Qué es |
|---|---|
| `desde`, `hasta` | Tramo del zoom. |
| `escala_desde`, `escala_hasta` | Factores sobre la escala que el clip ya tiene (1.0 = como está). |

Son fotogramas clave lineales de escala uniforme, con la forma medida en proyectos reales de la marca. Un zoom que cruza un corte se reparte entre los clips. Antes del primer fotograma clave y después del último, CapCut mantiene la escala: si un zoom termina a mitad de un clip, el clip sigue en `escala_hasta` hasta el corte. Para volver, agrega otro zoom. Un clip que ya tiene fotogramas clave de escala hechos en CapCut no se toca.

## Qué toca de la pista principal

Sin `principal`, los cortes no cambian: mismos clips, mismos tiempos y misma velocidad. El rango de origen de cada clip no cambia nunca. Solo esto escribe en la pista principal, y todo es opcional:

- `principal` puede quitar los clips de afuera de un recorte, cambiar la velocidad (global o por clip) y cambiar el volumen;
- `color` agrega a cada clip las referencias a su ajuste y deja `enable_adjust` en true;
- un flash en modo transición agrega la transición al clip que termina en ese corte;
- un zoom agrega fotogramas clave de escala a los clips que abarca.

Con un plan sin `principal`, sin `zooms`, sin `color` sobre `principal` y con los flashes en `"modo": "capa"`, la pista principal queda idéntica a la del origen. Las pistas propias de audio (por ejemplo una voz en off) se copian sin cambios mientras el plan no recorte ni cambie la velocidad; `quitar_textos` no las toca.

## Orden de las pistas

Las pistas nuevas van después de las que ya tiene el borrador, en este orden: capas, flashes, textos, sonidos, música. Los textos siempre se dibujan encima del video.

El nombre de cada pista queda guardado en el proyecto. Para ver qué pista es cuál en una copia ya creada: `python3 capas_capcut.py --origen "<nombre de la copia>" --info`.

## Comprobación sin abrir CapCut

Antes de escribir y después de escribir, la herramienta revisa que cada segmento tenga su material, que ninguna pista tenga segmentos que se pisen y que los medios del plan estén en la copia. Si algo falla por culpa del plan, no deja nada escrito. Al terminar muestra cuántos elementos quedaron en cada pista y los avisos.

Dentro de la copia quedan `assets/capas/plan.json` (el plan usado) y `.generado_capas` (de qué borrador y línea de tiempo salió).

## Pruebas

```sh
cd <carpeta de la skill>/scripts
python3 -m unittest -v
```

Necesitan un borrador de muestra propio, de una sola línea de tiempo «Línea de tiempo 01» y lienzo 1080×1920 (variable `CAPAS_ORIGEN_PRUEBA`; por defecto el borrador «1202» de la carpeta de CapCut). Sin él, todo `test_capas_capcut.py` se salta. Arman tres copias de ese borrador en una carpeta temporal con `--probar`, con medios mínimos generados con ffmpeg, y comprueban: que los JSON se leen; que cada segmento tiene sus materiales; que no hay segmentos pisados; que los medios existen dentro de la copia; que están las pistas del plan con la cantidad esperada; que los archivos del origen tienen la misma huella antes y después; y que los cortes del usuario quedan iguales (la pista principal idéntica cuando el plan no lleva `principal`, zooms ni transiciones; la diferencia de volumen solo se acepta cuando el plan trae `principal`).

Hay además pruebas de recorte y velocidad: en la muestra, quitar los dos últimos clips y pasar todo a 1,5. Comprueban que quedan los clips del recorte con su rango de origen intacto y sin los materiales de los que se fueron; que la velocidad queda en el clip y en su material; que los clips quedan seguidos, sin huecos ni solapes, y cada límite a un cuadro o menos del exacto; que el resto del plan cae en la línea final (textos, sonidos, tramos de volumen, flash en el corte y fotogramas clave del zoom en el tiempo del material); que los fotogramas clave que un clip ya tenía no se mueven; que `--info --plan` muestra los límites finales; y qué pasa con las otras pistas de un borrador que ya las trae. Esas diferencias con el origen solo se aceptan cuando el plan las pide.

La tercera copia prueba el volumen de la voz con un tramo en silencio, `cubrir` con un clip horizontal y con el mismo clip marcado como girado, el empuje con `escala_hasta`, los tres efectos de texto y un plan cargado: 200 textos encimados de a tres, en orden revuelto, que tienen que quedar en exactamente tres pistas, y 30 capas encimadas de a dos.

También prueban el modo sin `--probar`, pero con una carpeta de CapCut de mentira (cambian `HOME` y reemplazan `pgrep`): que se niega si CapCut está abierto, que crea la copia si está cerrado y que no sobrescribe una que ya existe. La carpeta real de CapCut no se toca en ninguna prueba.

Con un segundo borrador de muestra (variable `CAPAS_ORIGEN_1203`, y el nombre de cada línea en `CAPAS_LINEA_VARIOS_CLIPS`, `CAPAS_LINEA_VOZ_EN_OFF`, `CAPAS_LINEA_BROLL_ESTACIONADO`, `CAPAS_LINEA_EMPIEZA_TARDE` y `CAPAS_LINEA_CON_HUECOS`) se prueba: en la línea de varios clips, `velocidades` alternando 1 y 1,1 (duración = Σ duración de origen / velocidad, a un cuadro por clip; clips seguidos; rangos de origen intactos; zooms en el tiempo del material; `--info --plan`), el color con compensación en los 9 clips y en el B-roll, un clip HLG que queda sin compensar, y tres tomas de B-roll encadenadas con fundidos, cada una en una pista más arriba que la anterior; en la de voz en off, que la voz en off queda idéntica, que `quitar_textos` quita «Texto predeterminado» con sus materiales y nada más, y que `velocidades` falla por la voz en off; en la de B-roll estacionado, que el recorte quita la pista de B-roll estacionada después del video, con sus materiales. Sin ese borrador o sin la variable de una línea, esas pruebas se saltan con un aviso.

Como CapCut puede estar guardando la muestra mientras corre la prueba, primero se copia el borrador a la carpeta temporal y la herramienta trabaja sobre esa copia. Con `CAPAS_ORIGEN_PRUEBA=/ruta` se usa otro borrador de muestra; con `CAPAS_CONSERVAR=1` no se borra la carpeta temporal.

## De dónde sale cada forma de JSON

Las formas no se inventaron: están copiadas de borradores reales hechos en CapCut y guardadas dentro de `capas_capcut.py` (`PLANTILLAS`).

| Elemento | Copiado de | Hecho en |
|---|---|---|
| Clip de video encima, su material y sus materiales auxiliares; pista | `1202` | CapCut 10.0.0-beta3 |
| Texto: segmento, material, caja, negrita; animaciones de entrada | `1125` | CapCut 9.9.5-beta1 |
| Contorno de texto | `1126 (1)` | CapCut 9.9.5-beta1 |
| Audio: segmento, material y auxiliares | `1125` | CapCut 9.9.5-beta1 |
| Fundido de audio; transición «Flash blanco» | `1122 (1)` | CapCut 9.9.5-beta1 |
| Fotogramas clave de escala | `1125` | CapCut 9.9.5-beta1 |
| Velocidad de un clip (`speed` en el clip y en su material `speeds`, `is_tone_modify` en `false`) | `1126 (1)` | CapCut 9.9.5-beta1 |
| Efectos de texto de brillo («DeepGlow», «neón brillante») | `1125`, `1126 (1)` | CapCut 9.9.5-beta1 |
| Efecto de texto «ART EN ANIMATED FIRE BURNING EFFECT» | `1125` | CapCut 9.9.5-beta1 |
| Ajuste de color «Ajustar» (16 materiales `effects`, orden de las referencias) | `.recycle_bin/1122 LOOK 00 Base equilibrada`: un borrador que hizo CapCut y al que `generar_looks.py` solo le cambió valores | CapCut 9.9.0-beta5, formato 195.0.0 |

En esos proyectos, CapCut guarda el momento de cada fotograma clave en el tiempo del **material** (el clip de origen), no en el de la línea de tiempo. La herramienta hace lo mismo.

## Qué se comprobó en CapCut y qué falta mirar

**Comprobado.** Se abrió en CapCut 10.0.0-beta3 una copia, hecha con esta herramienta, y la pudo evaluar. CapCut la volvió a guardar conservando las pistas con sus nombres y, tal como se escribieron: textos con caja, contorno, sombra, negrita, rotación y `resaltar`; las animaciones de entrada; tarjetas de video con `entrada_pop`; efectos de sonido; flashes como transición «Flash blanco»; y un zoom en la pista principal. Los campos de texto, audio y video que escribe la herramienta son exactamente los que escribe CapCut 10 (se compararon contra esa copia).

**Sin mirar todavía.** Ninguna de estas formas estuvo en esa copia, y ninguna salió de un proyecto hecho en CapCut 10. De más a menos dudosa:

1. **Tarjeta blanca del flash** (`"modo": "capa"`): los fotogramas clave de opacidad (`KFTypeAlpha`) solo se vieron en un archivo interno de CapCut, no en un `draft_info.json`. Después, el usuario abrió en CapCut 10 copias con esos flashes y los aprobó: esa forma se ve bien.
2. **Imágenes en `capas`** (material de tipo `photo`): la forma viene de un proyecto armado con VectCut que CapCut 9.9.5 volvió a guardar.
3. **`ajuste: cubrir`**: no sale de un proyecto. Supone que la escala 1,0 de CapCut es «el medio entra completo en el lienzo», que es lo que se ve en los proyectos reales. El margen de `x` e `y` que se informa en el aviso es un cálculo, no una medición.
4. **`efecto` con `color`, `intensidad` o `rango` distintos de los copiados**: los campos son reales, pero solo se vieron con los valores de cada muestra. Los dos brillos traen además una dirección (`dir_x`, `dir_y`) que se deja como en la muestra.
5. **Efecto de fuego junto con `resaltar`**: en la muestra real el texto tiene un solo estilo. Con varios estilos, la herramienta repite la referencia al efecto en cada uno.
6. **Efectos de texto en CapCut 10**: las tres formas vienen de proyectos de CapCut 9.9.5; no hay ningún texto con efecto hecho en CapCut 10 con qué compararlas.
7. **`principal.volumen` sobre clips con mejora de voz**: los valores (0, y de 3,6 a 10) son los que guardan los proyectos reales, pero no se comprobó cómo suena sobre clips que tienen la mejora de voz de CapCut aplicada.
8. **`cursiva`, `subrayado`, `musica` con fundidos y `fuente` propia**: no estuvieron en la copia que se abrió. El fundido de audio sí está copiado de un proyecto real.
9. **Fotogramas clave en clips con velocidad distinta de 1**: no hay ningún proyecto real que tenga las dos cosas a la vez. La herramienta sigue lo que se ve a velocidad 1: el fotograma clave va en el tiempo del material. Es lo primero que conviene mirar en una copia con `velocidad` y `zooms`.
10. **Duración de origen y de línea con `velocidad`**: CapCut, al cambiar la velocidad, ajusta la duración de origen a la de la línea por la velocidad (en `1126 (1)` coinciden exacto). Acá el rango de origen no se toca y la duración en la línea se ajusta al cuadro, así que pueden diferir en menos de un cuadro por clip. Puede verse como un cuadro de más o de menos al final de un clip.
11. **`velocidad` con la mejora de voz de CapCut**: esos clips llevan audio ya procesado por CapCut para su rango de origen. No se sabe si CapCut lo acelera o vuelve a procesarlo.
12. **Recorte**: quitar clips y sus materiales es una operación nueva. La estructura que queda pasa las comprobaciones, pero no se abrió ninguna copia recortada en CapCut. Quitar una pista propia entera (B-roll estacionado) renumera el orden de dibujo de las pistas que siguen; tampoco se abrió.

**Qué mirar primero al abrir una copia con color, fundidos o velocidad por clip.** Ninguna de estas formas tiene una muestra hecha en CapCut 10:

1. **`color`**: la forma viene de un borrador de CapCut 9.9.0 (formato 195.0.0); no hay un ajuste de color hecho en CapCut 10 con qué compararla. Mirar en el panel «Ajustar» de un clip que los valores coincidan con el plan (0.35 = «+35») y que el video cambie. La muestra traía además un material `hsl` neutro entre `lut` y `smart_color_adjust`, que no se copió. `smart_color_adjust` queda con el valor de la muestra y apagado (`enable_smart_color_adjust` en false).
2. **Compensación**: los números salen de `generar_looks.py`, que se vio en CapCut 9.9; con «white» fuerte en el look más la compensación de blancos (−0,25 en tomas quemadas), el valor se acota a −1. Conviene mirar las tomas más claras.
3. **`fundido_entrada` y `fundido_salida` en capas de video**: la forma `KFTypeAlpha` se aprobó en la tarjeta blanca del flash (una imagen), no en un clip de video con fotogramas en el tiempo del material. Mirar que el fundido empiece en el primer cuadro de la toma y que, en una cadena, la toma que entra se vea encima.
4. **`velocidades` por clip**: es la misma escritura de `velocidad`, clip a clip. Mirar los límites de los clips a 1,1 y que la voz no cambie de tono.
5. **Pista de texto vacía**: `quitar_textos` deja la pista del texto quitado sin segmentos. Ningún borrador de esta máquina tiene una pista vacía; CapCut debería ignorarla o quitarla al guardar.

## Límites

- Un borrador cifrado no se puede leer (CapCut cifra algunos). La herramienta lo dice y no hace nada.
- No pone plantillas de subtítulo, efectos de texto con nombre, transiciones distintas de «Flash blanco», cambios de voz, filtros ni LUT: viven en la nube de CapCut y se aplican a mano. El color es solo el panel «Ajustar» (`color`).
- No hace paneos (`x_hasta`, `y_hasta`): no hay muestra de fotogramas clave de posición.
- No transcribe. Los tiempos de los subtítulos los trae el plan.
- No agrega los medios a la lista de medios importados del proyecto; aparecen en la línea de tiempo.
- No escribe el registro de fuentes de la pieza: el origen y los derechos de cada recurso se anotan aparte.
