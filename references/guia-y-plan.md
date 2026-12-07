# Guía y plan: armar_plan.py

Arma el plan completo que `capas_capcut.py` aplica sobre una copia del borrador. Parte de dos archivos: las palabras con sus tiempos (`palabras.json`, de `transcribir_linea.py`) y una guía corta escrita a mano. Reemplaza a `plan_desde_palabras.py`, el generador del primer piloto.

Sale de las correcciones de una marca de ropa deportiva sobre sus pilotos (ver [reglas-de-edicion.md](reglas-de-edicion.md)) y de un brief de Navidad. Las rutas de este documento son relativas a `scripts/`. Lo que hace:

- B-roll a pantalla completa en el 70 % del video, en planos de menos de 1,5 s.
- Subtítulos abajo y quietos, en grupos cortos (el modo disperso, palabra por palabra, sigue disponible).
- Palabras clave en grande con un solo resaltador (pedido del 2026-12-04; después se quitaron todos los textos de arriba, ver `reglas-de-edicion.md`). Las tres voces tipográficas de antes siguen disponibles. Título con brillo desde el segundo 0. Llamado a la acción en caja roja, abajo .
- Tipografías propias (pedido del 2026-12-02, después de ver la copia): palabras grandes derechas, sin animación de entrada y con más presencia.
- Efectos de sonido del kit (`sonidos/kit`, medidas en `sonidos/KIT.md`), música y volumen de la voz.
- Flashes al entrar y al salir del B-roll, y en los cambios de toma que quedan a la vista.
- Desde el 2026-12-04: trazos rojos dibujados a mano como en los reels de referencia, color, velocidad por clip, «movimiento»: «mucho» y un **modo calmo** para videos personales con música de piano u órgano (ver «Modo calmo»).

No toca los cortes de la pista principal. Solo usa la biblioteca estándar de Python, más `ffmpeg` y `ffprobe`.

## Uso

```sh
cd <carpeta de la skill>/scripts

# 1. Armar el plan y su informe.
python3 armar_plan.py <carpeta>/palabras.json <carpeta>/guia.json <carpeta>/plan.json --informe <carpeta>/informe.md

# 2. Probarlo sin tocar CapCut.
python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" \
    --plan <carpeta>/plan.json --nombre "Mi video · capas v1" --probar /ruta/a/una/carpeta
```

Al terminar muestra una línea con las cifras y los avisos. Si la guía tiene un error (una clave que no existe, un dato que falta), lo dice y no escribe nada. El mismo par de archivos da siempre el mismo plan.

## La guía

Un objeto JSON. Hay un ejemplo completo en `ejemplo-guia.json` (sus tiempos, palabras y archivos son de ejemplo). Todas las claves son opcionales; lo que falta no se pone y, si el brief lo pide, queda como aviso en el informe.

- Los tiempos van en segundos sobre la línea de tiempo ya cortada.
- Cada objeto acepta una clave `nota`, que se ignora.
- Una clave que no existe es un error.
- Los textos en pantalla usan palabras que dice quien habla, más el llamado a la acción. No se inventan ofertas, precios ni datos.

| Clave | Qué es |
|---|---|
| `titulo` | `{"texto", "hasta", "efecto", "resaltar"}`. El título grande, desde el segundo 0 hasta `hasta`. `texto` lleva los saltos de línea (`\n`) y los emojis. `efecto` es `glow` (por defecto) o `led`, o un objeto de efecto de `capas_capcut.py`. `resaltar` es una palabra del título que va en dorado. |
| `gancho_hasta` | El segundo donde termina el gancho. Ordena el clic, la subida y el soplido. |
| `claves[]` | `{"palabra", "en", "palabras", "texto"}`. La palabra que se agranda y el segundo aproximado donde se dice (se toma la más cercana). `palabras` es cuántas palabras seguidas abarca (1 por defecto). `texto` reemplaza lo que se muestra; sin él, van las palabras en mayúsculas. |
| `principal[]` | `{"desde", "hasta"}`. Ventanas donde el video principal **tiene que verse**: la cara al empezar, cuando muestra el producto, el llamado a la acción. Todo lo demás es terreno del B-roll. |
| `objetivo_broll` | Parte del video que va con B-roll. `0.70` por defecto. |
| `broll[]` | El banco de planos. Cada uno: `archivo`, `desde` (segundo del archivo donde empieza lo que sirve, 0 por defecto), `hasta` (hasta dónde sirve; sin él, hasta el final), `tema` (una palabra), `cuando` (`[desde, hasta]` de la línea de tiempo donde calza mejor) y `sonido`. |
| `carpeta_broll` | Carpeta donde se buscan los `archivo` de `broll`. Sin ella, se buscan junto a la guía. |
| `temas[]` | `{"desde", "hasta", "tema"}`. Marca un tramo de la línea de tiempo con un tema, para los planos que lo tengan. No hace falta si la palabra del tema se dice en ese momento. |
| `cta` | `{"texto", "desde", "hasta", "campana"}`. El llamado a la acción. Siempre lleva un clic; `campana: true` agrega una campana 0,4 s después. |
| `musica` | `{"archivo", "desde_fuente", "volumen", "fundido_entrada", "fundido_salida"}`. Una sola pista, por debajo de la voz. **Opcional:** sin la clave (o con `null`) el plan no lleva música, y el informe lo dice sin marcarlo como falta. |
| `subtitulos` | `"abajo"` (por defecto) o `"dispersos"`. |
| `clics` | `"muchos"` (por defecto), `"normal"` o `"no"`. |
| `voz` | `{"objetivo_lufs", "tope"}`. Mide la voz y calcula el volumen de la pista principal. `−16` y `8.0` por defecto. Sin esta clave, el plan no toca el volumen. |
| `zooms_cara[]` | Momentos donde se quiere un acercamiento a la cara: un número, o `{"en", "escala"}` (1,12 por defecto). |
| `flashes` | `"auto"` (por defecto), `"no"`, o una lista de segundos. |
| `fuentes` | `{"subtitulos", "titulo", "cta", "claves"}`. Rutas de las fuentes de cada tipo de texto; `claves` es una lista de hasta tres (voces A, B y C) y solo vale con `"claves_estilo": "voces"`. Sin la clave, van las de `fuentes/`. |
| `entrada_claves` | Animación de entrada de las palabras grandes. `"ninguna"` por defecto; vale cualquiera de las cinco de `capas_capcut.py`. |
| `cara` | `{"x0", "x1", "y0", "y1"}`. Dónde está la cara en el video principal, en fracciones del lienzo desde arriba a la izquierda. Por defecto, una persona centrada con la cara en el tercio de arriba. |
| `semilla` | Cambia el desorden de los subtítulos (sangrías y saltitos). 7 por defecto. |
| `estilo` | `"normal"` (por defecto) o `"calmo"`. Ver «Modo calmo». |
| `claves_estilo` | Estilo de las palabras grandes: `"resaltador"` (por defecto desde el 2026-12-04) o `"voces"` (las tres voces A, B y C que se turnan). |
| `resaltador` | `{"fuente", "color_texto", "color_caja"}`. Cambia la fuente (Anton por defecto) y los colores (`#000000` sobre `#FFFFFF` por defecto) del resaltador. Los colores van como `#RRGGBB`. |
| `trazos` | `"auto"` o una lista de `{"en", "tipo", "x", "y", "escala"}`. Trazos rojos dibujados a mano. Ver «Trazos rojos». |
| `color` | `"normal"`, `"calido"`, `"vivo"`, `"frio"`, un look propio `{"look": {parámetro: valor entre −1 y 1}, "compensar", "pistas"}` o `null`. El ajuste de color del plan. Sin la clave, no hay color (en modo calmo, `"calido"`). `"vivo"` (más saturación y contraste) va para producto sobre fondo claro; `"frio"` (temperatura −0,12) para cuartos oscuros, fábrica, noche o un video de cine. Los dos se sumaron el 2026-12-04 por pedido del usuario: «más vivos o más fríos según el contexto». |
| `usos_por_archivo` | Entero desde 1, u omitido. Cuántas veces puede aparecer un mismo archivo de B-roll en el video mientras queden otros archivos; cada uso anterior le resta puntos. Si ya no quedan otros, se repite para no dejar huecos y el informe lo avisa. Sin la clave, se elige como antes. Se sumó el 2026-12-04 porque el usuario dijo: «en los brolls … repites los mismos un montón. no pones variedad». |
| `quitar_textos` | Lista con el contenido exacto de textos del borrador que `capas_capcut.py` quita (por ejemplo un título de prueba). Pasa tal cual al plan. |
| `movimiento` | `"normal"` (por defecto) o `"mucho"`. Ver «Movimiento». |
| `campana_final` | Solo en modo calmo: `"navidad-campana-golpe"` o `"campana-ding"`, bajita, al final. |

Un plano del banco acepta además `etiquetas`, una lista de palabras (por ejemplo `["logo", "detalle"]`) que usa `"trazos": "auto"`.

`sonido` de un plano del banco:

| Valor | Qué hace |
|---|---|
| (sin la clave) | El generador decide: soplido si el plano abre un tramo de B-roll, y en uno de cada dos cambios dentro del tramo. |
| `producto` | Obturador de cámara al entrar. |
| `entrada` | Soplido al entrar, aunque no abra un tramo. |
| `ninguno` | Ese plano entra mudo. |

## Qué hace con el B-roll

1. El terreno del B-roll es todo lo que no es ventana de `principal`.
2. Si ese terreno pasa del objetivo, devuelve al video principal respiros de 1 a 1,5 s en el medio de los tramos más largos, hasta quedar en el objetivo. Si no alcanza, lo avisa: hay que achicar las ventanas.
3. Parte cada tramo en planos seguidos de 1,0 a 1,43 s (43 cuadros). Un corte se corre al inicio de una palabra si cae a 0,2 s o menos y los dos planos siguen de medida. Un tramo que no se llena justo con planos de esa medida se acorta por el final: uno de 1,8 s lleva un plano de 1,43 s y el resto queda con el video principal; un hueco de menos de 1 s queda sin B-roll.
4. Para cada plano elige del banco el que mejor calza: primero el que tiene `cuando` en ese momento, después el que tiene el `tema` que se dice ahí (o que marca `temas`), y evita repetir el archivo del plano anterior. Un plano con `cuando` se guarda para su momento mientras haya otros.
5. Ningún plano del banco se repite mientras queden sin usar, y ninguno se usa más de dos veces (la segunda, con otro pedazo del archivo si alcanza). Si el banco no llega, esos huecos quedan con el video principal y el informe dice cuántos segundos faltan.
6. Cada plano va a pantalla completa (`ajuste: cubrir`), sin sonido, con un empuje leve (escala de 1,00 a 1,07), en la pista `broll`.

Avisa si un archivo del banco no existe, si tiene menos de 0,5 s de material o si es horizontal (a pantalla completa se ve solo su franja central).

## Qué hace con los textos

- **Subtítulos abajo** (`"subtitulos": "abajo"`, por defecto desde el 2026-12-02: «los subtitulos vamos a mantenerlos abajo»). Grupos de 1 a 3 palabras, que se cortan en la puntuación, en las pausas de más de 0,35 s y donde hay una palabra grande. Centrados, siempre en el mismo lugar, en la franja baja del cuadro, justo por encima del 18 % de abajo. Un grupo reemplaza al anterior: no se acumulan. Sin animación de entrada. Blancos con contorno negro fino y sombra, en Apfel Grotezk Fett. El tamaño es uno solo para todo el video: parte de 12 y baja solo si el grupo más ancho pasa del 80 % del ancho seguro (el informe avisa cuál fue). Las palabras que van en grande no se repiten abajo. Esa franja queda reservada: ni las palabras grandes ni el llamado a la acción caen ahí. Pista `subtitulos`.
- **Subtítulos dispersos** (`"subtitulos": "dispersos"`, el modo anterior, como en los reels de referencia). Cada palabra es un texto chico aparte, que aparece cuando se dice y se queda hasta que termina su bloque. Un bloque es una frase: se corta en la puntuación, en las pausas de más de 0,35 s y cada 7 palabras como máximo. Va en hasta 3 líneas sueltas, con sangrías y saltitos al azar. Cada bloque cae en un ancla distinta de la anterior; se saltan las anclas que pisan la cara, otra palabra grande, el título o el llamado a la acción. La animación de entrada cambia en cada bloque. En Apfel Grotezk Fett, a tamaño 10 (se achican de a 5 % si un bloque no entra). Pistas `sub 1`, `sub 2`…
- **Palabras clave.** En grande, siempre derechas (giro 0), centradas, sin brillo y **sin animación de entrada**: aparecen de golpe con su sonido.
  - **Resaltador** (por defecto desde el 2026-12-04, voz R): todas iguales, en mayúsculas, texto negro en Anton sobre una caja blanca llena (alfa 1, esquinas apenas redondeadas). La guía cambia la fuente y los dos colores con `resaltador`. El tamaño se calcula igual que antes (abajo).
  - Con `"claves_estilo": "voces"` se turnan tres voces tipográficas, y nunca sale la misma dos veces seguidas:
    - **A**, sans pesada (Mattone Black): mayúsculas, blanco con contorno negro grueso y sombra.
    - **B**, condensada en caja (Anton): mayúsculas sobre caja de color lleno, que alterna rojo, verde y dorado (texto blanco, o negro sobre el dorado).
    - **C**, serif cursiva (Mazius Display): minúsculas, con la inicial como viene en la transcripción («Navidad», «Marca»), blanca con sombra marcada. Es la voz elegante: sale una de cada tres.
  - **Tamaño.** Se calcula con las medidas de esa fuente para que el ancho ocupe el 78 % del ancho seguro (entre 70 % y 85 %), sin pasar del 20 % del alto del cuadro. Si la frase tiene varias palabras, se compara en una línea y en dos, y queda la más grande que llegue al 70 %. Si con la voz que toca una palabra corta no llega al 70 %, se prueba con las otras voces; si con ninguna, va lo más grande que permite el alto y se avisa.
  - **Lugar.** En la franja central del cuadro (45 %, 50 % o 55 % del alto, turnándose) durante el B-roll; justo por debajo de la cara mientras se ve el video principal.
  - En pantalla 1,1 s como mínimo. Nunca hay dos a la vez: la anterior se corta cuando empieza la siguiente. Pista `palabras`.
  - `entrada_claves` en la guía pone una animación de entrada a todas, si después se quiere una.
- **Título.** Arriba, centrado, en Mattone Black, blanco con contorno oscuro y el brillo pedido. Se agranda hasta el máximo que cabe entre el borde seguro y la cara (Mattone es muy ancha: las líneas cortas dan un título más grande). No lleva animación de entrada, para estar entero en el primer cuadro. Pista `titulo`.
- **Llamado a la acción.** En Apfel Grotezk Satt, blanco en caja roja (`#D7263D`), centrado, **abajo**: justo por encima de la franja de los subtítulos (12 px de aire). Lleva su clic. Un grupo de subtítulos que lo pisaría no se pone, y el informe lo avisa. Pista `cta`.

### Fuentes

Las fuentes por defecto están en `fuentes/` (todas con licencia OFL). El bloque `fuentes` de la guía las cambia: `{"subtitulos": ruta, "titulo": ruta, "cta": ruta, "claves": [voz A, voz B, voz C]}`. Las rutas relativas se buscan desde la carpeta de la guía. Si un archivo no existe o no se puede leer, se avisa y esos textos van con la fuente de CapCut, en negrita.

En el plan, cada texto lleva la clave `fuente` con la ruta. `capas_capcut.py` copia el archivo dentro de la copia (`assets/capas/`) y escribe esa ruta en el `font_path` del texto y en el `font.path` de cada estilo. **Una fuente propia nunca estuvo en una copia abierta en CapCut** (`LEEME.md`, «Sin mirar todavía»): es lo primero que hay que mirar, y el informe lo pone primero.

### Medidas

**Las medidas son estimaciones.** El ancho de cada texto sale de sumar el avance de cada letra, leído del archivo de su fuente (tablas `hmtx` y `cmap`; sirve para TTF y para OTF). Para los textos sin fuente propia hay una tabla de la fuente del sistema de CapCut (Metropolis Medium) dentro del archivo. La escala se calibró con una copia abierta en CapCut 10 y con la fuente de CapCut: «Hola» a tamaño 10 mide 126 px de ancho, o sea 6,1 px de cuadratín por punto. Se suma un 6 % de margen. Falta comprobar que CapCut escale igual una fuente propia; si las palabras grandes se ven más chicas o más grandes que lo buscado, se ajusta `PX_POR_TAMANO`.

Zona segura: fuera del 12 % de arriba, del 18 % de abajo, del 6 % de la izquierda y del 13 % de la derecha (los botones de la app) de un lienzo de 1080×1920.

## Qué hace con el sonido

Todos los archivos salen de `sonidos/kit`. Cada uno empieza en `momento − «pico a»`, para que el golpe caiga justo, y usa el volumen de la columna «voz a −16 LUFS» de `KIT.md`.

| Momento | Sonido |
|---|---|
| Segundo 0 | `gancho-clic` |
| Con el título | `navidad-campana` (cascabeles), desde 0,1 s |
| Durante el gancho | `gancho-riser`, que termina justo en `gancho_hasta`; si el gancho dura menos que el archivo, se le corta el principio |
| Fin del gancho | `gancho-whoosh` |
| Plano con `sonido: producto` | `producto-obturador-1` y `-2`, turnándose |
| Empieza un tramo de B-roll | `transicion-1`, `entrada-broll-1`, `entrada-broll-3`, turnándose |
| Uno de cada dos cambios de plano | `entrada-broll-2`, `-3`, `-1`, turnándose |
| Más o menos la mitad de las palabras grandes | `palabra-grande-1` y `-2` |
| Llamado a la acción | `cta-clic` (y `campana-ding` si se pide) |
| Con `clics: muchos`: cada cambio de plano y cada palabra grande que quedó sin sonido | `texto-tic`, `gancho-clic`, `cta-clic`, turnándose |

Reglas de densidad, en ese orden de prioridad:

- Nunca dos golpes a menos de 0,3 s (el pedido es 0,25 s; se deja margen por el ajuste al cuadro).
- A lo sumo 6 golpes en cualquier ventana de 10 s, sin contar los clics de `muchos`. La referencia lleva de 1 a 3; el brief pide más.
- Un pop no va si hay un soplido a menos de 0,4 s, y nada suena encima de los primeros 0,3 s de un pop.
- El mismo soplido no suena dos veces seguidas.
- La subida del gancho no cuenta como golpe: es una rampa que termina donde pega el soplido.

`clics` (pedido del 2026-12-02: «hacen falta mas sonidos de click»):

- `"muchos"`, por defecto: a todo lo anterior se le suma un clic corto en cada cambio de plano de B-roll que no lleve ya un soplido o un obturador, y en cada palabra grande que no lleve pop. Los tres clics se turnan y nunca suena el mismo dos veces seguidas. Siguen los 0,3 s entre golpes; el tope sube a 12 cada 10 s. Un plano con `sonido: ninguno` sigue mudo.
- `"normal"`: lo de antes. Solo el clic del segundo 0 y el del llamado a la acción.
- `"no"`: ningún clic, tampoco esos dos. El informe marca «no cumple» en los puntos 3 y 10 del brief.

Con `normal` y `no` no hay un sonido en cada cambio de plano. El informe dice cuántos planos entran con sonido.

Los efectos van en `sfx`, `sfx 2`… (los que se pisan por su largo), la subida en `sfx gancho` y la música en `musica`, con fundido de entrada de 0,4 s y de salida de 1,5 s.

## Qué hace con la voz

Con `voz` en la guía, mide con `ffmpeg` (filtro `ebur128`) el tramo de la fuente que usa cada clip de la pista principal y calcula el volumen para llevar la voz a −16 LUFS, con tope en 8,0.

La ganancia se elige **por toma** (archivo de origen), midiendo juntos todos los tramos que se usan de ese archivo: así el volumen no salta dentro de una misma toma. La medida de cada clip suelto va en el informe como control; en clips de menos de 3 s no es fiable. En el plan queda `principal.volumen` (la ganancia que más segundos cubre) y un `tramos` por cada grupo de clips seguidos con otra ganancia.

Si los clips tienen aplicada la mejora de voz de CapCut, eso, que no se puede medir desde afuera. La ganancia es un punto de partida: se ajusta de oído.

## Recorte y velocidad de la pista principal

Si `palabras.json` trae en la raíz un bloque `"principal": {"desde", "hasta", "velocidad"}` o `{"desde", "hasta", "velocidades"}` (lo escribe `transcribir_linea.py`), sus cortes y palabras ya vienen en la línea de tiempo **final**: recortada y a esa velocidad. `velocidades` lleva una velocidad por clip de la pista principal ya recortada («juega con el ritmo entre 1 y 1,1»); el generador no las elige: vienen de `transcribir_linea.py --velocidades`, y tiene que haber una por clip. El generador trabaja en ese tiempo sin convertir nada, y copia el bloque al `principal` del plan, junto con el volumen de la voz, para que `capas_capcut.py` haga el recorte y el cambio de velocidad. Sin el bloque, el plan sale como siempre.

- La voz se mide con el tramo de origen de cada corte (`fuente_desde` y `fuente_dura`), que no depende de la velocidad.
- Los planos de B-roll siguen de 1,0 a 1,43 s en tiempo final.
- A velocidad 1,5 las palabras grandes quedan más juntas. Nunca se pisan: la anterior se corta cuando empieza la siguiente. Si por eso una queda menos de 0,6 s en pantalla, el informe avisa.

## Voz en pistas de audio

`transcribir_linea.py` toma la voz también de las pistas de audio de la línea (por ejemplo, un clip a cámara y el resto voz en off). Mezcla cada elemento con su volumen (0 lo silencia; si la mezcla se pasa del máximo, la baja entera) y escribe en `palabras.json`:

- `"audios"`: los elementos de audio en tiempo final (`desde`, `hasta`, `archivo`, `fuente_desde`, `fuente_dura`, `velocidad`, `volumen`, `nivel_lufs`);
- `"voz_en_audio": true` si alguno suena;
- `nivel_lufs` en cada corte de la pista principal (la sonoridad de su tramo de origen, sin el volumen del clip);
- `duracion` hasta el último elemento que suena, aunque la pista principal termine antes.

Con pistas de audio propias no se puede cambiar la velocidad (`--velocidad` o `--velocidades` distintas de 1): esas pistas no se pueden reacomodar, y `transcribir_linea.py` lo dice y no escribe nada. Con `--desde` o `--hasta`, los elementos de audio se corren igual que los clips; uno que cruza el recorte es un error, como en `capas_capcut.py`.

## Trazos rojos

Como en los reels de referencia: un círculo o un subrayado rojo que se dibuja a mano. Cada trazo es una capa de video con transparencia de `overlays/` (`circulo-rojo.mov` o `subrayado-rojo.mov`, 1080×1920, con la forma en el centro y el trazo dibujado en los primeros 0,35 s), en la pista `trazos`, encima del B-roll, con `ajuste: encajar`. Suena con `trazo-clic-multiple` del kit, con el pico en `en`.

- Con una lista: `{"en", "tipo": "circulo" | "subrayado", "x", "y", "escala"}`. `x` e `y` son el centro de la forma en fracciones del lienzo desde arriba a la izquierda (0,5 y 0,5 por defecto); `escala`, 1 por defecto.
- Con `"auto"`: elige 2 o 3 planos de B-roll ya puestos cuyo banco dice «logo» o «detalle» en su `nota`, `tema` o `etiquetas`, y centra un círculo sobre cada uno.
- Reglas: a lo sumo 3 por video, nunca dos a menos de 5 s, y nunca mientras se ve la cara de quien habla (el trazo entero, 1,6 s, tiene que caer sobre B-roll). Lo que no entra queda en los avisos.
- Si falta el archivo de `overlays/`, el trazo no se pone y se avisa. En modo calmo no hay trazos.

## Color

`"color": "normal"` pone el ajuste medido en los proyectos de la marca a media intensidad: contraste 0,175, saturación 0,13, luces −0,08, sombras 0,04, blancos 0,03, negros −0,04, nitidez 0,025, sensación de luz 0,085. `"calido"` es más suave y más cálido: contraste 0,08, saturación 0,06, temperatura 0,12, desvanecido 0,06, luces −0,1, sombras 0,06, sensación de luz 0,06. Los dos salen como `"color": {"look", "compensar": true, "pistas": ["principal", "broll"]}`, que aplica `capas_capcut.py`.

## Movimiento

`"movimiento": "mucho"` (pedido del 2026-12-04: «muchos click zooms y movimientos junto con mucho brolls en 70% y 30%»):

- **Zoom en cada clip a la vista:** cada clip de la pista principal que cae en una ventana de `principal`, no queda tapado entero por el B-roll y dura 1 s o más lleva un zoom sobre el clip entero. Se turnan hacia adentro (de 1,00 a 1,12, 1,15 o 1,18) y hacia afuera (de 1,15 a 1,00). Los de `zooms_cara` se respetan.
- **Un clic en cada zoom:** donde empieza, turnando `texto-tic`, `gancho-clic` y `cta-clic`, con los mismos 0,3 s entre golpes y el tope de 12 cada 10 s. Con `"clics": "no"`, no.
- **Planos que se mueven:** cada plano de B-roll se acerca (1,00 a 1,08) o se aleja (1,08 a 1,00), turnándose: nunca el mismo dos veces seguidas. El paneo lateral queda para cuando `capas_capcut.py` tenga `x_hasta` e `y_hasta`.
- El reparto sigue en el 70 %. El informe trae la sección «Movimiento»: zooms, movimientos por tipo y clics cada 10 s.

## Modo calmo

`"estilo": "calmo"` es otro tipo de video: personal, calmo y armonioso, con un tema de cine de piano u órgano debajo («tiene que ser ya otro tipo de contenido, mas personal, buenos brolls edicion mas calmada buenos efectos de sonido», «es importante que sea armonioso»).

- **B-roll:** cubre todo lo que no es ventana de `principal`; no hay objetivo de reparto (`objetivo_broll` no se usa). Con la voz en una pista de audio (`voz_en_audio`) y sin `principal` en la guía, las ventanas son los clips de la pista principal (por ejemplo, solo el primero, de 0 a 3,7 s). Un momento sin clip principal nunca cuenta como ventana: no hay imagen.
- **Planos:** de 2,0 a 3,5 s, con acercamiento lento (1,00 a 1,06 sobre `cubrir`). Cada plano se monta 0,4 s sobre el anterior con un fundido encadenado; el medio del fundido se corre a un inicio de palabra o a un final de frase si cae a 0,6 s o menos. El primero después de quien habla entra fundido. Ningún plano del banco se repite, y los de un mismo `tema` van juntos (con `cuando` y `temas`, como siempre).
- **Fundidos y pistas:** los planos se turnan entre las pistas `broll` y `broll 2`. CapCut dibuja encima la pista de más arriba, así que el fundido lo lleva siempre el plano de `broll 2`: `fundido_entrada` si entra después, `fundido_salida` si sale antes. Así cada par seguido se ve como un fundido.
- **Subtítulos:** abajo y quietos, chicos (tamaño 9 o menos), en minúsculas, en Instrument Serif Italic, blancos con sombra suave, en grupos de hasta 4 palabras, con «Aparición progresiva» de 0,3 s.
- **Palabras grandes:** a lo sumo 2, de las `claves` de la guía (las primeras que se dicen), en Mazius Display, blancas con sombra suave, sin caja ni animación de entrada.
- **Sin** clics, pops, obturadores, flashes, subidas, trazos, brillo en el título ni llamado a la acción (salvo que la guía traiga `cta`: entonces va la caja, sin clic).
- **Sonidos:** solo suaves. `entrada-broll-1` («Whoosh Wind» de MyInstants) en los cambios de tema que marca `temas`, a lo sumo uno cada 8 s, en el medio del fundido más cercano; y, si se pide con `campana_final`, una campana a la mitad del volumen del kit al final.
- **Música:** `musica` con `archivo`, `desde_fuente` y, si se quiere, `volumen`. Fundido de entrada de 2 s y de salida de 3 s. Sin `volumen`, se calcula para que la música quede 14 dB bajo la voz: la voz se mide con los elementos de las pistas de audio, cada uno con su volumen (un volumen 10 de CapCut son +20 dB; el usuario dejó 10 en varios). La herramienta **no puede subir la música hacia el final** (no hay fotogramas clave de volumen): el informe lo dice; esa subida se hace en CapCut.
- **Color:** `calido` por defecto.
- **Informe:** sección «Modo calmo» con el largo de cada plano, los fundidos, la cobertura, los efectos cada 10 s y el nivel de la música. Los puntos de la lista de control que no van (título con brillo, sonido del inicio, Navidad, planos de 1,5 s, sonido en cada plano, zooms, clic del llamado a la acción) quedan como «no aplica: modo calmo».

## Qué hace con los zooms

`capas_capcut.py` no parte clips. Por eso cada momento de `zooms_cara` se convierte en un empuje sobre **el clip entero** de la pista principal que lo contiene (de 1,00 a la escala pedida, un cuadro adentro de cada borde). El informe dice qué clip tocó. Avisa si en ese momento hay B-roll encima o si el momento no está en una ventana de `principal`. Para un golpe de zoom más corto, el corte se hace en CapCut.

## Qué hace con los flashes

Con `"flashes": "auto"` (o sin la clave) propone, en este orden de prioridad:

1. uno al **entrar** a cada tramo de B-roll (no en cada plano), empezando por los tramos más largos;
2. uno al **volver** al video principal;
3. uno donde se tocan dos clips de la pista principal de tomas distintas, si ese corte queda a la vista y dentro de una ventana de `principal`.

Tope: a lo sumo un flash cada 3 s. Si sobran, se quedan los de entrada a los tramos de B-roll más largos. Con una lista de segundos, van esos tal cual, sin tope. Con `"no"`, ninguno.

Cada flash sale con el `modo` de `capas_capcut.py` que le corresponde:

- `transicion` («Flash blanco», la de CapCut) si cae a 2 cuadros o menos de un corte de la pista principal que se ve de los dos lados;
- `capa` (tarjeta blanca que se apaga en 0,2 s) en los demás. Al entrar o salir del B-roll siempre es tarjeta: de un lado hay B-roll encima, y una transición en la pista principal quedaría tapada.

La tarjeta va en la pista `flashes`. `capas_capcut.py` crea las pistas nuevas en el orden capas, flashes, textos: la tarjeta queda por encima del B-roll y por debajo de los textos (la prueba contra el borrador de muestra lo comprueba).

El flash no agrega sonido. El de entrada cae en el mismo instante que el pico del soplido de ese tramo, cuando las reglas de densidad dejaron ponerlo; el informe dice cuáles coinciden con un sonido.

**El flash como tarjeta blanca no salió de un proyecto hecho en CapCut: es lo primero que hay que mirar.** El informe lo repite.

## El informe

Con `--informe` escribe un Markdown con:

- las cifras: reparto entre B-roll y video principal, cantidad de planos y su duración promedio, efectos cada 10 s, textos y pistas;
- los 12 puntos de la lista de control del brief, cada uno con `cumple`, `no cumple` o `a revisar a mano` y el número que lo respalda;
- qué mirar primero al abrir la copia (las fuentes propias van primero);
- la tabla de las palabras grandes: voz, fuente, tamaño, ancho en píxeles y parte del ancho seguro;
- todos los avisos: banco chico, palabra clave que no está, archivo o fuente que falta, texto achicado;
- la tabla de la voz, los zooms, los flashes (cuántos, de qué modo cada uno y sobre qué imagen) y el reparto de la imagen tramo por tramo.

`a revisar a mano` es lo que el generador no puede saber: si los planos muestran ropa en uso, si la voz se entiende, si recarga.

## Constantes

Están al principio de `armar_plan.py`, con su comentario: zona segura, zona de la cara, medida de los textos, fuentes por defecto, estilo y anclas de los subtítulos, voces de las palabras grandes, duración de los planos, medidas del kit de sonido, reglas de densidad, música, voz, zooms y flashes.

## Pruebas

```sh
cd <carpeta de la skill>/scripts
python3 -m unittest -v test_armar_plan
```

Usan palabras y cortes inventados y clips mínimos generados con ffmpeg en una carpeta temporal (también los trazos de prueba: no usan los de `overlays/`). Comprueban, además de lo de abajo: que todas las palabras grandes llevan el mismo resaltador y que la guía lo cambia; que el llamado a la acción va rojo, abajo, sobre la franja de subtítulos y sin chocar con ninguno; que `principal.velocidades` se copia y que la voz se mide por clip; las reglas de los trazos (tope, 5 s, la cara) y su clic; los dos ajustes de color y `quitar_textos`; con `movimiento: mucho`, un zoom alternado en cada clip a la vista con su clic y planos que nunca repiten el movimiento; y el modo calmo (planos de 2 a 3,5 s que se montan 0,4 s con el fundido en la pista de arriba, cobertura de todo lo que no es quien habla, sin clics ni flashes, un efecto cada 10 s o menos, subtítulos en Instrument Serif con su entrada, dos palabras grandes a lo sumo y música 14 dB bajo la voz con sus fundidos).

`test_transcribir_linea.py` arma un borrador mínimo con clips de ffmpeg y un modelo de transcripción falso: comprueba la mezcla de la voz de una pista de audio con sus volúmenes (0 silencia, la mezcla no se recorta), lo que queda en `palabras.json`, `--velocidades` (cada clip dura `fuente_dura / (velocidad que tenía × la nueva)`, seguidos), que no va junto con `--velocidad`, el error con pistas de audio y velocidad distinta de 1, el recorte con pistas de audio y que sin pistas de audio todo sigue como antes.

```sh
python3 -m unittest test_armar_plan test_transcribir_linea
```

Las de `armar_plan.py` comprueban: que ningún plano dura más de 1,5 s ni pisa una ventana de `principal`; que el reparto queda a 5 puntos o menos del objetivo cuando el banco alcanza, y que se informa lo que falta cuando no; que no hay dos efectos a menos de 0,25 s, ni más de 6 en 10 s con `clics: normal`, ni más de 12 con `muchos`; que con `muchos` cada plano y cada palabra grande tienen su sonido y los clics se turnan; que los subtítulos de abajo están quietos, no se acumulan y no se enciman con las palabras grandes; que sin `musica` no hay música; que el bloque `principal` de `palabras.json` se copia al plan (con velocidad 1,5 y con recorte); que la subida termina en `gancho_hasta`; que cada palabra aparece una sola vez cuando se dice; que todos los textos quedan en la zona segura; que no hay dos palabras grandes a la vez; que las palabras grandes van derechas, sin entrada, con el ancho entre 70 % y 85 % del ancho seguro (o en dos líneas), con las tres voces y sin repetir voz; que todos los textos llevan una `fuente` que existe y que el lector de anchos sirve para TTF y OTF; la ganancia de la voz y los zooms; que en `auto` no hay dos flashes a menos de 3 s, que con `"no"` no hay ninguno y que una lista se respeta tal cual; y los avisos.

La última prueba aplica dos planes (subtítulos abajo sin música, y dispersos con música) con `capas_capcut.py --probar` sobre una foto del borrador de muestra en la carpeta temporal y revisa que ningún elemento haya tenido que cambiar de pista y que la pista `flashes` quede por encima de `broll`. Nunca escribe en la carpeta de CapCut. Con `ARMAR_CONSERVAR=1` no se borra la carpeta temporal.

## Límites

- El flash al entrar o salir del B-roll es una tarjeta blanca con opacidad, una forma que todavía nadie miró en CapCut (ver `herramientas.md`, «Sin mirar todavía»).
- No hay animación de salida ni en bucle para los textos: `capas_capcut.py` no las tiene.
- El recorte y la velocidad dependen de que `capas_capcut.py` entienda `principal.desde`, `principal.hasta`, `principal.velocidad` y `principal.velocidades`. El generador solo copia el bloque.
- El color, `quitar_textos` y los fundidos de `capas` los aplica `capas_capcut.py`; ninguno se miró todavía en una copia abierta en CapCut.
- Los trazos dependen de los archivos de `overlays/`; su tamaño real en pantalla depende de cómo estén dibujados.
- La música del modo calmo no sube hacia el final: no hay fotogramas clave de volumen.
- Sin paneo lateral en los planos de `movimiento: mucho` hasta que `capas_capcut.py` tenga `x_hasta` e `y_hasta`.
- El zoom es un empuje sobre el clip entero, no un golpe en un momento.
- No elige los planos mirando la imagen: usa `tema` y `cuando` de la guía. Que el banco muestre ropa en uso es trabajo de quien arma la guía.
- No mide la mejora de voz de CapCut ni el ruido.
- Las medidas de texto son estimadas (ver arriba): no se sabe todavía si CapCut carga una fuente propia desde una ruta ni si la escala igual que la suya.
- Los emojis no están en estas fuentes: los dibuja la fuente de emojis del sistema y su ancho es una estimación gruesa.
- El brillo va solo en el título. Sus colores (`glow` rojo, `led` amarillo) son los copiados de proyectos reales; cambiarlos está sin probar en CapCut 10 (ver `herramientas.md`).
