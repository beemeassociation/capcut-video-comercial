# capcut-video-comercial

Una skill para agentes de IA (Claude Code y compatibles) que **edita videos comerciales dentro de CapCut de escritorio**: anuncios, reels, TikTok, shorts y lanzamientos de producto.

Tú cortas el video en CapCut y dejas solo lo que va. El agente hace el resto **sobre una copia del proyecto**: B-roll a pantalla completa elegido según lo que se dice, subtítulos, efectos de sonido, música, flashes, zooms, círculos rojos dibujados a mano y el llamado a la acción. Cada cosa queda en su propia pista, así que puedes corregir a mano lo que quieras. Se entrega un proyecto de CapCut, no un video cerrado.

![Antes del segundo 15, el proceso de fábrica; después, el producto puesto de cuerpo completo](capturas/broll-antes-y-despues.jpg)

*B-roll elegido por la skill para un video de lanzamiento: hasta el segundo 15, el proceso sin mostrar el producto; después, el producto puesto de cuerpo completo. Ningún archivo se repite más de dos veces.*

## Qué hace

- **Lee tu proyecto de CapCut** (los borradores son JSON) y transcribe la línea de tiempo palabra por palabra con Whisper.
- **Elige el B-roll según lo que se dice.** Cuando el video nombra un detalle, como «bolsillo oculto», «bordado» o «tela de 500 gsm», pone un plano de ese detalle exacto, sacado de tu banco de material catalogado.
- **Arma un plan** con B-roll (~70 % del video), subtítulos, sonidos en cada cambio de plano, flashes, zooms, trazos rojos y llamado a la acción, más un informe con las cifras: porcentaje de B-roll, sonidos cada 10 s, volumen de la voz y planos repetidos.
- **Escribe una copia nueva del proyecto**: `Mi video · capas v1`, `v2`… Tu proyecto nunca se toca.
- **Limpia versiones viejas** mandándolas a la papelera de CapCut, que se puede deshacer.
- Trae **reglas de edición probadas** en videos reales, cada una con su porqué, y guías para **buscar sonidos**, **catalogar B-roll** y **bajar material pesado de Google Drive**.

![Esquema de la pantalla: B-roll a pantalla completa, subtítulos abajo y llamado a la acción en caja roja](capturas/esquema-de-pantalla.jpg)

## Cómo funciona

```mermaid
flowchart LR
    A[Proyecto de CapCut<br/>cortado por ti] --> B[transcribir_linea.py<br/>palabras con tiempos]
    B --> C[guia.json<br/>qué B-roll va en cada frase]
    C --> D[armar_plan.py<br/>plan + informe]
    D --> E[capas_capcut.py --probar<br/>copia de prueba fuera de CapCut]
    E --> F[capas_capcut.py<br/>copia nueva, con CapCut cerrado]
    F --> G[Abres CapCut<br/>y corriges a mano]
```

1. **Ver el borrador:** `python3 capas_capcut.py --origen "Mi video" --info`.
2. **Transcribir:** `uv run -q --with mlx-whisper python transcribir_linea.py --origen "Mi video" --linea "Línea de tiempo 01" --salida trabajo/mi-video`. Después, corrige en `palabras.json` lo mal escuchado.
3. **Escribir la guía:** dónde se ve la cara, qué B-roll va en cada frase, el llamado a la acción y el estilo. Formato en [`references/guia-y-plan.md`](references/guia-y-plan.md).
4. **Armar el plan:** `python3 armar_plan.py palabras.json guia.json plan.json --informe informe.md`.
5. **Probar:** `python3 capas_capcut.py --origen "Mi video" --linea "Línea de tiempo 01" --plan plan.json --nombre "Mi video · capas v1" --probar /tmp/prueba`. Funciona con CapCut abierto.
6. **Crear la copia:** el mismo comando sin `--probar`, **con CapCut cerrado** (Cmd+Q).
7. **Abrir CapCut:** la copia aparece en la lista de proyectos.

El flujo completo, con las comprobaciones de cada paso, está en [`references/flujo.md`](references/flujo.md).

## Instalación

Requisitos:

- macOS con **CapCut de escritorio**. Se probó con CapCut 10 (beta); los borradores cifrados no se pueden leer.
- **Python 3.10+**, **ffmpeg** y **ffprobe**.
- Para transcribir: [`uv`](https://docs.astral.sh/uv/) y un Mac con Apple Silicon (usa `mlx-whisper`).

```bash
# Claude Code: como skill personal
git clone https://github.com/beemeassociation/capcut-video-comercial ~/.claude/skills/capcut-video-comercial

# Efectos de sonido (no vienen en el repositorio por derechos)
cd ~/.claude/skills/capcut-video-comercial/scripts
python3 descargar_kit.py
```

`descargar_kit.py` baja los sonidos de MyInstants y lista los cuatro que hay que agregar a mano desde la biblioteca de CapCut.

Después, pídele a tu agente algo como *«edita la línea "Video 01" de mi proyecto "Lanzamiento" en CapCut: B-roll de la carpeta ~/Videos/broll, subtítulos abajo y un llamado a la acción»*. La skill se activa sola.

## Reglas de edición por defecto

Salen de correcciones reales sobre videos de una marca de ropa deportiva. Si tu brief dice otra cosa, gana el brief. Están completas, con su porqué, en [`references/reglas-de-edicion.md`](references/reglas-de-edicion.md).

- B-roll a pantalla completa en ~70 % del video, y ningún archivo más de dos veces.
- El plano de detalle muestra el producto exacto del que se habla.
- Solo dos textos: subtítulos abajo y «HAZ CLIC ACÁ» en caja roja. Nada arriba.
- Sin color grading: el material ya viene con su look.
- Un sonido en cada cambio de plano, flashes en las entradas al B-roll y zooms con clic.
- Velocidad entre 1,0 y 1,1, jugando con el ritmo.
- En un lanzamiento, primero el proceso y después el producto terminado.
- **Modo calmo** para piezas personales: planos largos con fundido, música de piano bajo la voz, sin clics ni flashes.

## Sonidos y B-roll

- [`references/sonidos.md`](references/sonidos.md): cómo buscar y elegir sonidos (MyInstants, la biblioteca de CapCut, bibliotecas libres), cómo imitar los de una referencia, volúmenes y qué se puede usar en orgánico y qué en pauta.
- [`references/broll.md`](references/broll.md): cómo bajar un banco de Drive con archivos grandes, catalogarlo por detalle con hojas de cuadros y lograr que cada frase tenga su plano.
- [`references/formato-borrador-capcut.md`](references/formato-borrador-capcut.md): lo que se aprendió del formato interno de los borradores de CapCut (velocidad, fundidos, transparencias, pistas, papelera).

## Pruebas

```bash
cd scripts && python3 -m unittest
```

Las pruebas de `capas_capcut.py` necesitan un borrador real de CapCut. Indica cuál con las variables `CAPAS_LINEA_*` (ver `test_capas_capcut.py`); sin ellas se saltan con un aviso.

## Licencias

- **Código** (`scripts/*.py`) y documentación: MIT, ver [`LICENSE`](LICENSE).
- **Trazos rojos** (`scripts/overlays/`): obra original generada por código, bajo MIT.
- **Tipografías** (`scripts/fuentes/`): conservan su licencia SIL Open Font License 1.1, no la MIT. Los textos de licencia están junto a ellas.
- **Sonidos y música:** no se redistribuyen. `scripts/sonidos/KIT.md` dice el origen y los derechos de cada uno. Los de MyInstants sirven solo para contenido orgánico.
- **Capturas** (`capturas/`): cuadros de material propio de la marca, solo para ilustrar este repositorio.
