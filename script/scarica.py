"""1. Scarica le fonti in fonti/ e controlla dimensione e SHA-256."""

import hashlib
import json
import pathlib
import urllib.request

QUI = pathlib.Path(__file__).resolve().parents[1]


def main() -> None:
    cartella = QUI / "fonti"
    cartella.mkdir(exist_ok=True)
    for fonte in json.loads((QUI / "fonti.json").read_text(encoding="utf-8"))["da_scaricare"]:
        file = cartella / fonte["file"]
        if not file.exists():
            richiesta = urllib.request.Request(fonte["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(richiesta, timeout=180) as risposta:
                file.write_bytes(risposta.read())
        impronta = hashlib.sha256(file.read_bytes()).hexdigest()
        if impronta != fonte["sha256"]:
            file.unlink()
            raise SystemExit(f"{fonte['file']}: la fonte è cambiata, SHA-256 {impronta}")
        print("uguale", fonte["file"])


if __name__ == "__main__":
    main()
