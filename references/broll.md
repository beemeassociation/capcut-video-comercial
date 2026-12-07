# B-roll: bajar el banco, catalogarlo y elegir planos

El B-roll es ~70 % de la imagen de un video comercial (ver [reglas-de-edicion.md](reglas-de-edicion.md)). Sale de los **bancos de material de la marca** (sesiones de fotos, fábrica, pedidos, productos), nunca de los clips del corte. Para elegir bien hay que saber qué muestra cada toma, segundo a segundo.

## 1. Bajar un banco de Google Drive

Los bancos suelen estar en un Drive compartido: decenas de videos de 50–500 MB, a veces varios GB en total.

- **Antes de bajar, revisa el espacio libre:** deja al menos 10 GB libres después de la descarga (`df -h ~`). Los proyectos de CapCut y sus cachés también crecen.
- **Archivos grandes:** usa un conector de Drive que **guarde el archivo directo en disco** (por ejemplo una herramienta tipo `download_file_content` que escribe en una ruta local) en vez de uno que devuelva el contenido al chat, que no sirve para videos. Si no hay conector, que la persona baje la carpeta desde el navegador.
- Usa la cuenta y la carpeta que indique la persona. No pidas contraseñas por el chat.

### El manifiesto

Antes de bajar, lista la carpeta (nombre, id, tipo, tamaño) y escribe un `MANIFIESTO.tsv` en la carpeta local del banco, con estas columnas separadas por tabulador:

```
ruta_local	id_drive	nombre_original	mime	bytes_drive	bytes_local	estado
fabrica/IMG_0001.MOV	<id del archivo>	IMG_0001.MOV	video/quicktime	312456789		
```

`ruta_local` es relativa a la carpeta del manifiesto. Después, `colocar_descarga.py` lleva la cuenta:

```sh
python3 colocar_descarga.py banco/MANIFIESTO.tsv pendientes                  # lo que falta, del más chico al más grande
python3 colocar_descarga.py banco/MANIFIESTO.tsv ok <id_drive> <archivo_bajado>  # lo mueve a su ruta y lo marca
python3 colocar_descarga.py banco/MANIFIESTO.tsv fallo <id_drive> "<motivo>"
python3 colocar_descarga.py banco/MANIFIESTO.tsv resumen
```

`ok` comprueba que el tamaño coincida con el de Drive antes de mover y nunca sobrescribe un archivo distinto. Así una descarga cortada se nota y se puede retomar.

## 2. Catalogar por detalle

Un catálogo dice, para cada **detalle de producto que se puede nombrar** (tela, bordado, etiqueta, bolsillo, cordones, fit, colores, proceso de fábrica…), qué tomas lo muestran, desde qué segundo y por cuánto.

### Hojas de contacto

Una hoja de contacto es una imagen con cuadros del video en cuadrícula, con su segundo. Se mira la hoja en vez del video:

```sh
# un cuadro cada 0,5 s (clips cortos o primeros planos); usa fps=1 para clips largos
ffmpeg -v error -i IMG_0001.MOV -vf "fps=2,scale=270:-1,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.6,tile=6x5" -frames:v 1 hoja-IMG_0001.jpg
```

(Si `drawtext` falla por la fuente, agrega `fontfile=/ruta/a/una/fuente.ttf`.) El margen de cada tiempo es la mitad del intervalo de muestreo. Para un clip largo, saca varias hojas (`-frames:v 3` con `tile`).

Para reels ya editados dentro del banco, encuentra sus cortes internos y usa solo tramos entre dos cortes:

```sh
ffmpeg -i reel.mp4 -vf "select='gt(scene,0.25)',showinfo" -f null - 2>&1 | grep -o 'pts_time:[0-9.]*'
```

### Formato del catálogo

Un Markdown por banco o por proyecto. Arriba, cómo leerlo (intervalo de muestreo, qué significan «parece», «no se distingue», la estrella). Después, un índice por detalle:

```markdown
## Índice por detalle

#### bordado-logo

Se nombra en: video-a 9,0–10,6 s; video-b 4,8–6,0 s.

| Archivo | Desde (s) | Dura (s) | Qué se ve exactamente | Calidad |
|---|---|---|---|---|
| ⭐ `banco/productos/IMG_0001.MOV` | 1,0 | 2,5 | Primer plano del logo bordado en la pierna izquierda del short negro, puesto | Alta. Foco fijo |
| `banco/productos/IMG_0007.MOV` | 0,4 | 1,4 | Logo bordado de lado, la mano lo señala | Media. Algo movido |
```

Reglas del catálogo:

- **«Qué se ve exactamente»** nombra la prenda y su color. El plano de detalle tiene que mostrar el producto exacto que se nombra: un detalle parecido de otra prenda no sirve.
- «Dura» es un tramo usable de 1,0 a 3,5 s. Si el tramo bueno es más largo, se da la mejor ventana.
- ⭐ marca los planos más fuertes; «Baja» en calidad los saca de la elección automática.
- Anota lo que pesa: caras reconocibles, texto espejado, HDR (HLG, que puede necesitar ajuste), tomas horizontales, logos de otras marcas.
- Una sección «No usar» con los archivos descartados y por qué.

Para un banco grande sin detalles de producto (fábrica, sesiones), una lista por etapa con etiquetas sirve igual:

```markdown
## Para B-roll corto

Formato: `ruta relativa | desde (s) | dura (s) | qué muestra | prenda y color | etiquetas`.

- ⭐ `fabrica/clip_01.MOV` | 2,0 | 1,5 | Molde de papel sobre la tela, la tiza traza el contorno | sin prenda | moldes, tendido
- `fabrica/clip_02.MOV` | 0,5 | 1,2 | Cortadora vertical entra en el tendido | sin prenda | corte
```

## 3. Elegir planos por lo que se dice

La guía de cada video lleva el banco de planos (`broll`) y, para los detalles que se nombran, la ventana en la que deben aparecer (`cuando`). Así el plano del bordado sale cuando la voz dice «bordado»:

1. Transcribe el video (`palabras.json`) y marca en qué segundos se nombra cada detalle.
2. Para cada tramo, toma del catálogo los planos de ese detalle: primero los ⭐, sin los de calidad «Baja», cortados en piezas de 1,0 a 1,5 s.
3. Descarta las piezas que pisan un clip del corte (mismo archivo y mismo tramo de origen).
4. Agrega planos generales sin ventana (fit, colores, proceso) para que el planificador tenga otros archivos antes de repetir uno.
5. Deja que `armar_plan.py` reparta: respeta las ventanas `cuando`, cubre hasta el `objetivo_broll` y no repite un archivo más de `usos_por_archivo` veces mientras haya otros.

En un lanzamiento, los planos del proceso van antes y la prenda terminada después (ver «Estructura» en las reglas).

Cuando hay varios videos del mismo proyecto, estos pasos van en un script: [guia-por-proyecto.md](guia-por-proyecto.md).
