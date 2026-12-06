"""Skrip evaluasi presisi dan recall Lapis 1 terhadap tests/data_uji_lapis1.json."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from checker.rules import periksa_paragraf_lapis1


def jalankan_evaluasi(path_data: Path | None = None) -> dict[str, float | int]:
    """Hitung metrik TP, FP, FN, TN, Presisi, Recall, dan F1 pada set uji."""
    path = path_data or (_ROOT / "tests" / "data_uji_lapis1.json")
    with path.open("r", encoding="utf-8") as f:
        kasus_list = json.load(f)["kasus"]

    tp = fp = fn = tn = 0
    gagal_detail: list[str] = []
    hitung_aturan: Counter[str] = Counter()

    for kasus in kasus_list:
        temuan = periksa_paragraf_lapis1(kasus["teks"])
        id_terdeteksi = {t.id_aturan for t in temuan}
        harapan = set(kasus.get("aturan_diharapkan", []))

        if kasus["harus_terdeteksi"]:
            if harapan.issubset(id_terdeteksi) and len(temuan) > 0:
                tp += 1
                for aid in harapan:
                    hitung_aturan[aid] += 1
            else:
                fn += 1
                gagal_detail.append(
                    f"[FN] {kasus['id']}: harap={sorted(harapan)}, dapat={sorted(id_terdeteksi)} | {kasus['teks']}"
                )
        else:
            if not temuan:
                tn += 1
            else:
                fp += 1
                gagal_detail.append(
                    f"[FP] {kasus['id']}: terdeteksi={[(t.id_aturan, t.teks_asli) for t in temuan]} | {kasus['teks']}"
                )

    presisi = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * presisi * recall / (presisi + recall)) if (presisi + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0

    print("=== Evaluasi Pemeriksa Lapis 1 Cekdeh ===")
    print(f"Berkas uji   : {path}")
    print(f"Total kasus  : {len(kasus_list)} (Positif: {tp + fn}, Negatif: {tn + fp})")
    print(f"TP / FP      : {tp} / {fp}")
    print(f"TN / FN      : {tn} / {fn}")
    print(f"Presisi      : {presisi:.4f}")
    print(f"Recall       : {recall:.4f}")
    print(f"F1-Score     : {f1:.4f}")
    print(f"False Pos.   : {fpr:.4f}")
    print("\nCakupan aturan teruji:")
    for aid, jml in sorted(hitung_aturan.items()):
        print(f"  - {aid}: {jml} kasus")

    if gagal_detail:
        print("\nDetail kegagalan:")
        for baris in gagal_detail:
            print(" ", baris)

    return {
        "total": len(kasus_list),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "presisi": presisi,
        "recall": recall,
        "f1": f1,
        "fpr": fpr,
    }


if __name__ == "__main__":
    hasil = jalankan_evaluasi()
    sys.exit(0 if hasil["fp"] == 0 and hasil["fn"] == 0 else 1)
