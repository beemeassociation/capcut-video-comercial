# Reglas de edición por defecto para videos comerciales

Son las reglas que aprobó una marca de ropa deportiva después de revisar varios pilotos editados con estas herramientas (reels y TikTok orgánicos, a cámara, 1080×1920 a 30 fps). Valen como punto de partida para cualquier video comercial de producto. **Las pide la persona o el brief; si dicen otra cosa, gana lo que digan.**

Cada regla lleva su motivo. «**Corrección**» marca las que salieron de una corrección explícita sobre una copia editada. Donde una regla cambió, vale la última y se deja la anterior tachada para que no se vuelva a proponer.

## Lo que lleva un video

| Regla | Por qué | Origen |
|---|---|---|
| **B-roll a pantalla completa en ~70 % del video**; la cara de quien habla en el ~30 % restante, con su voz de fondo mientras se ve el B-roll (`objetivo_broll: 0.7`). | La ropa en uso vende más que la cara hablando; la voz sigue dando el hilo. | Corrección |
| ~~Tarjetas de B-roll flotantes, chicas, en las esquinas~~. | Se veían baratas y tapaban la cara. | Corrección (descartado) |
| **Planos de B-roll de 1,0 a 1,5 s**, y la imagen cambia todo el tiempo. | Ritmo de reel: un plano largo se siente lento. | Brief |
| **Un mismo archivo de B-roll aparece como mucho dos veces por video** (`usos_por_archivo: 2`). | «Repites los mismos un montón»: la repetición se nota en seguida. | Corrección |
| **El B-roll sale de los bancos de material de la marca**, nunca de los clips que la persona dejó en sus líneas de tiempo. | Esos clips ya son parte del corte; repetirlos como B-roll se nota. | Corrección |
| **El plano de detalle muestra el producto exacto que se nombra** (si habla de un modelo de short, no sirve el plano de otro modelo). | Un detalle de otra prenda confunde y se ve como error. | Corrección |
| **Sonido en cada cambio**: un clic en cada cambio de plano que no lleve otro sonido; obturador al aparecer un producto; soplido en las transiciones; clic múltiple en los trazos rojos (`clics: "muchos"`). | Los cortes «pegan» y el ritmo se oye. Se pidieron «más clics». | Corrección |
| **Efectos de sonido reales, nunca sintetizados.** Se desarma el sonido de los reels de referencia y se buscan parecidos en MyInstants o en la biblioteca de CapCut (ver [sonidos.md](sonidos.md)). | Los sintetizados con ffmpeg se rechazaron: «malos efectos de sonido». | Corrección |
| **Flash** al entrar y al salir del B-roll y en los cambios de toma a la vista (`flashes: "auto"`): la transición «Flash blanco» de 0,07 s si hay un corte, o una tarjeta blanca que se apaga. | Marca el golpe del corte sin recargar. | Brief |
| **Zooms a la cara** en reacciones, miradas a cámara y momentos graciosos (`zooms_cara`). | Le da vida a la parte a cámara. | Brief |
| **Círculo o subrayado rojo dibujado a mano** sobre 2 o 3 planos de detalle, con su clic múltiple (`trazos: "auto"`). | Dirige la mirada al detalle que se nombra. Es un recurso de los reels de referencia. | Pedido |
| **Velocidad entre 1,0 y 1,1 por clip**, jugando con el ritmo: más lento en el gancho, al mostrar la prenda y en el llamado a la acción; más rápido en explicaciones y listas (`principal.velocidades`). | Ritmo sin que la voz suene acelerada. | Pedido (reemplaza el 1,5 de antes) |
| ~~Velocidad 1,5 en todo el video~~. | Valió para un video; se cambió por 1,0–1,1 por clip. | Corrección (reemplazada) |
| **Voz subida y pareja**, a unos −16 LUFS (`voz: {"objetivo_lufs": -16, "tope": 8.0}`). | Las tomas de celular vienen muy bajas (−32 a −37 LUFS); con la voz baja, cualquier efecto la tapa. | Medición |

## Textos

| Regla | Por qué | Origen |
|---|---|---|
| **Solo dos textos: subtítulos abajo y el llamado a la acción.** Nada en la parte de arriba: ni título de gancho, ni palabras grandes, ni cajas. | «Ya no usemos ese tipo de texto, no me gustan»; «me refiero a todos los textos que van por ahí arriba». | Corrección (la última) |
| ~~Título del gancho con brillo; palabras clave grandes con un resaltador (caja blanca, texto negro)~~. | Se probaron y se quitaron. Siguen en las herramientas por si otra marca las quiere. | Corrección (descartado) |
| ~~Palabras grandes giradas o con animación de entrada (acercamiento, deslizamiento)~~. | No gustaron; si vuelven, van derechas, entran de golpe y ocupan 70–85 % del ancho. | Corrección (descartado) |
| **Subtítulos siempre abajo y quietos**, en grupos de 1 a 3 palabras (`subtitulos: "abajo"`). | Cambiando de lugar «no se veían bien». | Corrección |
| ~~Subtítulos palabra por palabra que cambian de lugar~~. | Se pidieron en el primer piloto y se revirtieron en el tercero. | Corrección (revertido) |
| **«HAZ CLIC ACÁ 👇» abajo, en caja roja, con su clic** (`cta`). | Llamado a la acción claro y en la zona que se toca. | Pedido |
| **Tipografías con licencia abierta** (Collletttivo, Google Fonts), nunca la fuente por defecto de CapCut. Subtítulos en Apfel Grotezk Fett, llamado a la acción en Apfel Grotezk Satt. | La fuente por defecto se ve genérica. | Corrección |
| **Los textos usan las palabras que dice quien habla**, más el llamado a la acción. | El subtítulo que no coincide con la voz distrae. | Brief |

## Color y música

| Regla | Por qué | Origen |
|---|---|---|
| **Sin color grading** (la guía no lleva `color`). | «No le metas color grading»: el material de la marca ya viene con su look. | Corrección (la última) |
| ~~Color «normal» o colores más vivos o fríos según el contexto~~. | Se pidió un día y se descartó después. Las opciones siguen en la herramienta. | Corrección (descartado) |
| **Sin música, salvo que la persona la pida.** Si va, va en su propia pista, 14 dB bajo la voz, para poder quitarla. | Con mucha voz, la música compite. Se pidió música en un piloto y se quitó en el siguiente. | Corrección |
| Si se pide música, que sea acorde al video; probar otra si no convence. | Una canción conocida pero fuera de tono se rechazó. | Corrección |

## Estructura

| Regla | Por qué | Origen |
|---|---|---|
| **Videos de lanzamiento: la prenda terminada se guarda para más adelante.** Primero B-roll del proceso (fábrica, moldes, corte, costura), después planos de cuerpo completo limpios, y pocos primeros planos de bolsillos. | Revelar el producto al final sostiene la atención. | Corrección |
| **El video termina en el primer «haz clic acá»**; lo que sigue no se usa. | Lo que viene después del llamado a la acción baja la retención. | Corrección |
| **Dura un minuto o menos.** | Formato de reel. | Brief |
| **El producto es el protagonista**, aunque el video sea gracioso o personal. | Es un video comercial. | Brief |

## Modo calmo, para piezas personales

Para videos más personales (una historia, un detrás de escena con voz en off y música de piano u orquesta): `estilo: "calmo"`. Pedido: «otro tipo de contenido, más personal, buenos B-rolls, edición más calmada, buenos efectos de sonido», «armonioso».

- B-roll de marca (fábrica, pedidos, sesiones de fotos) en todo lo que no es la cara.
- Planos de 2 a 3,5 s, con empuje lento y fundido encadenado.
- Subtítulos chicos, abajo, en serif cursiva, con fundido.
- Como mucho dos palabras grandes, sin caja.
- Sin clics, pops ni flashes. Pocos sonidos suaves.
- Música por debajo de la voz, que crece hacia el cierre.
- Color más cálido y suave (aquí sí, salvo que la persona diga lo contrario).

## Destino y derechos

Los videos de estas reglas eran **orgánicos, no pauta**. Por eso se podían usar canciones conocidas y sonidos de MyInstants. **Si un video se va a pautar, antes se cambian la música y esos sonidos** por otros con licencia comercial (ver [sonidos.md](sonidos.md)).

## Registro de correcciones

Cada vez que la persona corrige una copia editada, se anota aquí (o en las notas del proyecto) qué cambió y la regla que sale. Así la siguiente versión ya la trae.

| Fecha | Copia | Qué cambió | Regla que sale |
|---|---|---|---|
| (ejemplo) | `Mi video · capas v1` | Pidió más clics y sin música | Un clic en cada cambio de plano; sin música salvo que la pida |
