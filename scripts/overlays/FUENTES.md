# Fuentes de las capas de trazo rojo

Capas con transparencia para poner encima de los videos verticales en CapCut. Imitan un gesto común en reels de producto: un círculo o un subrayado rojo hecho a mano. No usan recursos de terceros: el trazo se generó desde cero.

| Archivo | Qué es | Duración | El trazo termina | Formato |
|---|---|---|---|---|
| `circulo-rojo.mov` | Elipse roja (#E0241B) dibujada a mano, centrada, de unos 620 × 380 px. Empieza a la izquierda, gira en el sentido del reloj y pasa un poco más allá del inicio. Trazo de unos 14 px, con puntas finas y un temblor leve. Se asienta con un 2 % de escala y queda fija. | 1,6 s | 0,35 s | ProRes 4444 con alfa (`yuva444p12le`), 1080 × 1920, 30 fps |
| `subrayado-rojo.mov` | Subrayado rojo (#E0241B) a mano, apenas curvo, de unos 640 px de ancho, centrado. Se dibuja de izquierda a derecha y termina con un remate hacia arriba. Queda fijo. | 1,6 s | 0,30 s | ProRes 4444 con alfa (`yuva444p12le`), 1080 × 1920, 30 fps |

No tienen salida: el editor corta la capa donde la necesite.

## Cómo se hicieron

- Proyectos de HyperFrames 0.9.99 en `circulo-rojo/` y `subrayado-rojo/`. El trazo es una cinta SVG con ancho variable, calculada en el `index.html`. Una máscara la descubre con GSAP (`power2.out`). Un filtro de turbulencia fijo le da el temblor de la mano.
- Para volver a generarlas, desde la carpeta de cada proyecto: `pnpm run check` y `pnpm run render`. Así se escribe `../<nombre>.mov`.
- El color se cambia con la variable `tinta` del proyecto.

## Derechos

Obra original, generada por código, sin recursos de terceros. Se distribuye con este repositorio bajo la misma licencia MIT (ver `LICENSE`).
