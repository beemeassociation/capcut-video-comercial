# Kit de sonidos

**Los archivos no vienen en el repositorio.** Son de terceros y no tienen licencia de redistribución. `python3 descargar_kit.py` (en `scripts/`) baja los de MyInstants desde la URL de esta tabla, los recorta y los normaliza igual que el kit original, y lista los que hay que agregar a mano desde la biblioteca de CapCut.

**Uso previsto: contenido orgánico.** Los sonidos de MyInstants los suben usuarios y no declaran licencia. Si un video se pauta, cambia esos sonidos y la música por otros con licencia comercial (ver `references/sonidos.md`).

`armar_plan.py` busca cada sonido en `kit/<nombre>.mp3`. Si cambias un sonido por otro, conserva el nombre de archivo y vuelve a medir su «pico a».

El kit se eligió por parecido con los sonidos medidos en reels de referencia de una marca de ropa deportiva, y por los ocho tipos que pedía el brief (Whoosh, Swoosh, Click, Pop, Riser, Camera Shutter, Bell y una campana navideña). Son sonidos reales, ninguno sintetizado.

Cada archivo del kit es una copia procesada: sin el silencio del principio ni de la cola y con el pico a −3 dBFS.

## Antes de usar los volúmenes

Los volúmenes salen de la referencia, donde el pico de un efecto queda entre 9 y 22 dB por debajo de los picos de la voz. Por eso dependen de qué tan fuerte esté la voz:

- **Recomendado:** subir la voz a unos −16 LUFS (en CapCut con la función de normalizar el volumen, o con el volumen del clip; `armar_plan.py` lo hace con la clave `voz`) y usar la columna «voz a −16 LUFS».
- **Si la voz se deja como está grabada** y quedó muy baja (por ejemplo −35 LUFS), usar la columna «con la voz como está grabada»: son los mismos valores multiplicados por 0,107, es decir 19,4 dB menos.
- **«Techo»** es el volumen que iguala al efecto más fuerte medido en la referencia (9 dB bajo los picos de la voz). Por encima, el efecto compite con la voz.
- **«Pico a»** es el segundo, dentro del archivo, donde está el golpe. Para que caiga justo: `inicio del sonido = momento del cambio − «pico a»`.
- En el plan de `capas_capcut.py`, el volumen va en la clave `volumen` de cada elemento de `sonidos[]`.

Fórmula, por si cambia el nivel de la voz: `volumen = 10^((P95_voz + diferencia − pico_del_archivo) / 20)`. `P95_voz` es el percentil 95 de la RMS de la voz en ventanas de 20 ms (−10 dBFS con la voz a −16 LUFS). `diferencia` es la columna «De dónde sale el volumen».

## Sonidos

| Archivo | Para qué evento | Origen | Duración | Pico a | Volumen sugerido en CapCut (0–1), voz a −16 LUFS | Techo | Con la voz como está grabada | De dónde sale el volumen | Derechos |
|---|---|---|---|---|---|---|---|---|---|
| `gancho-clic.mp3` | Clic del segundo 0 (inicio del gancho) | MyInstants · «mouse click by ek6» · <https://www.myinstants.com/media/sounds/mouse-click-by-ek6_VR0O6PL.mp3> | 0,19 s | 0,02 s | **0,43** | 1,00 | 0,046 | −18 dB (clic doble) | MyInstants: subido por usuarios, sin licencia declarada |
| `gancho-riser.mp3` | Subida durante el gancho. Termina en su pico: el final del archivo va donde termina el gancho; si el gancho dura menos, se recorta el principio | MyInstants · «Riser - Reveal Sound Effect» · <https://www.myinstants.com/media/sounds/riser-reveal-sound-effect_aOQs8d9.mp3> | 4,88 s | 4,76 s | **0,35** | 0,62 | 0,037 | −14 dB (sin equivalente en la referencia) | MyInstants: subido por usuarios, sin licencia declarada |
| `gancho-whoosh.mp3` | Soplido al terminar el gancho, hacia el desarrollo | MyInstants · «Fast whoosh» · <https://www.myinstants.com/media/sounds/fast-whoosh.mp3> | 0,98 s | 0,42 s | **0,25** | 0,44 | 0,027 | −14 dB (soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `subida-riser-corta.mp3` | Subida corta (1,8 s) antes de mostrar un producto o un precio | MyInstants · «Popular Riser metallic sound effect» · <https://www.myinstants.com/media/sounds/popular-riser-metallic-sound-effect.mp3> | 1,84 s | 1,70 s | **0,29** | 0,51 | 0,031 | −14 dB (sin equivalente en la referencia) | MyInstants: subido por usuarios, sin licencia declarada |
| `entrada-broll-1.mp3` | Entrada de un B-roll (variante 1, la más parecida al soplido de la referencia) | MyInstants · «Whoosh Wind» · <https://www.myinstants.com/media/sounds/whoosh-wind.mp3> | 0,45 s | 0,08 s | **0,25** | 0,45 | 0,027 | −14 dB (soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `entrada-broll-2.mp3` | Entrada de un B-roll (variante 2, muy corta) | Biblioteca de CapCut · «Swoosh(1094921)» | 0,18 s | 0,03 s | **0,31** | 0,55 | 0,033 | −14 dB (soplido) | Biblioteca de CapCut: con licencia dentro de CapCut; condiciones no verificadas |
| `entrada-broll-3.mp3` | Entrada de un B-roll (variante 3) | MyInstants · «whoosh sfx» · <https://www.myinstants.com/media/sounds/whoosh-sfx.mp3> | 0,40 s | 0,13 s | **0,27** | 0,47 | 0,029 | −14 dB (soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `transicion-1.mp3` | Cambio de escena o de persona (soplido de casi 1 s) | MyInstants · «Fast swoosh» · <https://www.myinstants.com/media/sounds/fast-swoosh.mp3> | 0,94 s | 0,12 s | **0,29** | 0,51 | 0,031 | −14 dB (soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `producto-obturador-1.mp3` | Aparece un producto o una foto: tres golpes secos, el más parecido al clic múltiple de la referencia | MyInstants · «camera shutter dslrr» · <https://www.myinstants.com/media/sounds/camera-shutter-dslrr.mp3> | 0,15 s | 0,06 s | **0,55** | 1,00 | 0,059 | −17 dB (clic múltiple) | MyInstants: subido por usuarios, sin licencia declarada |
| `producto-obturador-2.mp3` | Aparece un producto (variante con más cuerpo) | Biblioteca de CapCut · «StingerCameraShut SDT012501» | 0,70 s | 0,08 s | **0,14** | 0,34 | 0,014 | −17 dB (clic múltiple) | Biblioteca de CapCut: con licencia dentro de CapCut; condiciones no verificadas |
| `palabra-grande-1.mp3` | Entra una palabra grande o un texto (pop, variante 1) | MyInstants · «Pop SFX» · <https://www.myinstants.com/media/sounds/pop_7e9Is8L.mp3> | 0,25 s | 0,04 s | **0,17** | 0,30 | 0,018 | −14 dB (sin pops en la referencia; se usa el nivel del soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `palabra-grande-2.mp3` | Entra una palabra grande o un texto (pop, variante 2, más corto) | MyInstants · «Pop Sound Effect» · <https://www.myinstants.com/media/sounds/pop-sound-effect_AsEdnw2.mp3> | 0,13 s | 0,02 s | **0,27** | 0,48 | 0,029 | −14 dB (sin pops en la referencia; se usa el nivel del soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `texto-tic.mp3` | Tic para un elemento chico: un dato, un ícono, un paso de un gráfico | Sin origen registrado: reemplázalo por un tic corto de CapCut o de MyInstants | 0,11 s | 0,04 s | **0,21** | 0,93 | 0,022 | −22 dB (tic) | Origen sin registrar |
| `trazo-clic-multiple.mp3` | Círculo, subrayado o tachado que se dibuja: cuatro clics en 0,25 s | MyInstants · «double mouse click sound» · <https://www.myinstants.com/media/sounds/double-mouse-click-sound.mp3> | 0,40 s | 0,31 s | **0,49** | 1,00 | 0,052 | −17 dB (clic múltiple) | MyInstants: subido por usuarios, sin licencia declarada |
| `cta-clic.mp3` | Clic del llamado a la acción. El golpe fuerte está a 0,21 s: el archivo empieza 0,2 s antes de que aparezca el botón | Biblioteca de CapCut · «Mouse single click 2» | 0,30 s | 0,21 s | **0,42** | 1,00 | 0,045 | −18 dB (clic doble) | Biblioteca de CapCut: con licencia dentro de CapCut; condiciones no verificadas |
| `navidad-campana.mp3` | Cascabeles cortos (cuatro sacudidas): título del inicio, regalo, cierre | MyInstants · «Sleigh bells» · <https://www.myinstants.com/media/sounds/sleigh-bell-sound-effects.mp3> | 1,38 s | 0,85 s | **0,36** | 0,65 | 0,039 | −14 dB (sin campanas en la referencia; se usa el nivel del soplido) | MyInstants: subido por usuarios, sin licencia declarada |
| `navidad-campana-larga.mp3` | Cascabeles sostenidos (5 s) bajo el título del gancho | MyInstants · «Sleigh Bells [1]» · <https://www.myinstants.com/media/sounds/sleigh-bells-1.mp3> | 5,09 s | 1,81 s | **0,25** | 0,45 | 0,027 | −14 dB (sin campanas en la referencia) | MyInstants: subido por usuarios, sin licencia declarada |
| `navidad-campana-golpe.mp3` | Un solo golpe de cascabel con cola: acento navideño sobre un producto | MyInstants · «Single Sleigh Bell Ring» · <https://www.myinstants.com/media/sounds/single-sleigh-bell-ring.mp3> | 1,60 s | 0,11 s | **0,29** | 0,52 | 0,032 | −14 dB (sin campanas en la referencia) | MyInstants: subido por usuarios, sin licencia declarada |
| `campana-ding.mp3` | Campana de una nota: precio, oferta o dato que se confirma | MyInstants · «correct (ding)» · <https://www.myinstants.com/media/sounds/ding-sound-effect_1.mp3> | 1,50 s | 0,08 s | **0,22** | 0,38 | 0,023 | −14 dB (sin campanas en la referencia) | MyInstants: subido por usuarios, sin licencia declarada |

Notas:

- La referencia no tiene pops, campanas ni subidas. Para esos tipos el volumen usa el nivel del efecto más presente de la referencia (el soplido, 14 dB bajo los picos de la voz). Es una propuesta, no una medición.
- `gancho-riser.mp3` es una grabación baja en su origen (pico de −18,8 dBFS) y se subió 12,3 dB: puede traer algo de ruido de fondo al principio.
- El MP3 agrega unos milisegundos de relleno al inicio. La columna «Pico a» se midió sobre el archivo final; si bajas el kit de nuevo, compruébala (`descargar_kit.py` la mide y la muestra).
- Los tres de la biblioteca de CapCut (`entrada-broll-2`, `producto-obturador-2`, `cta-clic`) se buscan por su nombre en «Audio → Efectos de sonido» de CapCut. Una forma de tenerlos como archivo: ponerlos en un proyecto cualquiera, cerrar CapCut y buscar en `Cache/music/` de la carpeta de datos de CapCut el `.mp3` de esa duración. Su licencia vale dentro de CapCut; las condiciones fuera de CapCut no se verificaron.
- `texto-tic.mp3` no tiene origen registrado: reemplázalo por cualquier tic corto (0,1 s) de CapCut o de MyInstants.

## Qué pide cada momento

- Inicio: `gancho-clic` en el segundo 0, `gancho-riser` durante el gancho y `gancho-whoosh` al terminarlo.
- Planos de B-roll de menos de 1,5 s: tres variantes de soplido (`entrada-broll-1` a `3`) y dos de pop (`palabra-grande-1` y `2`) para rotar.
- Producto o foto que aparece: `producto-obturador-1` o `2`.
- Círculo o subrayado rojo que se dibuja: `trazo-clic-multiple`.
- Llamado a la acción: `cta-clic`.
- Campañas de Navidad: tres cascabeles y una campana, con moderación.
- Modo calmo: solo `entrada-broll-1` y las campanas suaves.

## Música

El kit no trae música. `armar_plan.py` la pone solo si la guía trae `musica` con un archivo. Cómo elegirla y a qué volumen: `references/sonidos.md`.
