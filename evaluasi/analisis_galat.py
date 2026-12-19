"""Rekap galat jumlah dan kehadiran jenis dari hasil penghitungan."""

import argparse
import csv
from collections import Counter
from pathlib import Path

JENIS = ("a", "b", "c", "d")
NAMA = ("Kapsul merah muda", "Tablet hijau", "Tablet jingga", "Kapsul hijau")


def rangkum(rows, metode):
    per_jenis = [Counter() for _ in JENIS]
    total = Counter()
    per_varian = {}
    for row in rows:
        acuan = [int(row[f"acuan_{j}"]) for j in JENIS]
        hasil = [int(row[f"{metode}_{j}"]) for j in JENIS]
        varian = per_varian.setdefault(row["varian"], Counter())
        varian["n"] += 1
        varian["keliru"] += hasil != acuan
        total["tepat_jenis"] += hasil == acuan
        total["tepat_total"] += sum(hasil) == sum(acuan)
        total["lebih"] += max(0, sum(hasil) - sum(acuan))
        total["kurang"] += max(0, sum(acuan) - sum(hasil))
        if not any(acuan):
            total["kosong"] += 1
            total["kosong_tepat"] += not any(hasil)

        for hitung, benar, prediksi in zip(per_jenis, acuan, hasil):
            hitung["lebih"] += max(0, prediksi - benar)
            hitung["kurang"] += max(0, benar - prediksi)
            # Kehadiran jenis, bukan deteksi satu per satu.
            if benar > 0:
                hitung["TP" if prediksi > 0 else "FN"] += 1
            else:
                hitung["FP" if prediksi > 0 else "TN"] += 1
    return per_jenis, total, per_varian


def tampilkan(rows, metode):
    per_jenis, total, varian = rangkum(rows, metode)
    print(f"\nMetode {metode} ({len(rows)} kondisi)")
    print(f"Komposisi tepat: {total['tepat_jenis']}/{len(rows)}")
    print(f"Jumlah total tepat: {total['tepat_total']}/{len(rows)}")
    print(f"Galat jumlah total: +{total['lebih']} / -{total['kurang']}")
    print(f"Alas kosong tepat: {total['kosong_tepat']}/{total['kosong']}")
    print("\nJenis                   Lebih Kurang     TP    FP    FN    TN")
    kolom = ("lebih", "kurang", "TP", "FP", "FN", "TN")
    gabung = sum(per_jenis, Counter())
    for nama, hitung in zip((*NAMA, "Total"), (*per_jenis, gabung)):
        print(f"{nama:24}" + "".join(f"{hitung[k]:6}" for k in kolom))

    tp, fp, fn = (gabung[k] for k in ("TP", "FP", "FN"))
    presisi = f"{100 * tp / (tp + fp):.2f}%" if tp + fp else "-"
    recall = f"{100 * tp / (tp + fn):.2f}%" if tp + fn else "-"
    print(f"Presisi kehadiran: {presisi}, recall kehadiran: {recall}")
    print("\nKondisi keliru per variasi:")
    for nama, jumlah in sorted(varian.items()):
        print(f"{nama:24} {jumlah['keliru']:3}/{jumlah['n']:<3}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sumber = Path(__file__).resolve().parents[1] / "data" / "hasil-penghitungan.csv"
    parser.add_argument("--csv", type=Path, default=sumber)
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for metode in ("awal", "akhir"):
        tampilkan(rows, metode)


if __name__ == "__main__":
    main()
