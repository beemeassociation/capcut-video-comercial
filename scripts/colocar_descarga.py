"""Place a downloaded Drive file where its manifest row says and mark the row.

Usage:
    python3 colocar_descarga.py <MANIFIESTO.tsv> pendientes            # list rows still missing: id, bytes, path
    python3 colocar_descarga.py <MANIFIESTO.tsv> ok <id_drive> <saved_path>
    python3 colocar_descarga.py <MANIFIESTO.tsv> fallo <id_drive> "<reason>"
    python3 colocar_descarga.py <MANIFIESTO.tsv> resumen

Columns: ruta_local, id_drive, nombre_original, mime, bytes_drive, bytes_local, estado.
`ruta_local` is relative to the manifest's folder unless it is absolute.
"""
import csv
import shutil
import sys
from pathlib import Path


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    return rows[0], rows[1:]


def save(path, header, rows):
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    tmp.replace(path)


def main():
    manifest, action = Path(sys.argv[1]), sys.argv[2]
    header, rows = load(manifest)
    col = {name: i for i, name in enumerate(header)}
    base = manifest.parent

    def dest_of(row):
        p = Path(row[col["ruta_local"]])
        return p if p.is_absolute() else base / p

    if action == "pendientes":
        todo = [r for r in rows if r[col["estado"]] != "ok"]
        todo.sort(key=lambda r: int(r[col["bytes_drive"]] or 0))
        for r in todo:
            print(f"{r[col['id_drive']]}\t{r[col['bytes_drive']]}\t{r[col['ruta_local']]}")
        print(f"# {len(todo)} pendientes", file=sys.stderr)
        return
    if action == "resumen":
        ok = [r for r in rows if r[col["estado"]] == "ok"]
        gb = sum(int(r[col["bytes_local"]] or 0) for r in ok) / 1e9
        print(f"{len(ok)} ok de {len(rows)} · {gb:.2f} GB en disco · {len(rows) - len(ok)} sin bajar")
        return

    file_id = sys.argv[3]
    matches = [r for r in rows if r[col["id_drive"]] == file_id]
    if len(matches) != 1:
        sys.exit(f"ERROR: {len(matches)} filas con id {file_id}")
    row = matches[0]
    if action == "fallo":
        row[col["estado"]] = "fallo: " + sys.argv[4].replace("\t", " ").replace("\n", " ")[:160]
        save(manifest, header, rows)
        print("anotado fallo", row[col["ruta_local"]])
        return
    if action == "ok":
        src, dest = Path(sys.argv[4]), dest_of(row)
        if not src.is_file():
            sys.exit(f"ERROR: no existe {src}")
        size, expected = src.stat().st_size, int(row[col["bytes_drive"]] or 0)
        if expected and size != expected:
            sys.exit(f"ERROR: tamaño {size} distinto del de Drive {expected}; no se movió")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.stat().st_size != size:
            sys.exit(f"ERROR: ya existe {dest} con otro tamaño; no se sobrescribe")
        shutil.move(str(src), str(dest))
        row[col["bytes_local"]], row[col["estado"]] = str(size), "ok"
        save(manifest, header, rows)
        print("ok", row[col["ruta_local"]], size)
        return
    sys.exit("acción desconocida")


if __name__ == "__main__":
    main()
