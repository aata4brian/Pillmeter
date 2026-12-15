"""Ulangi pengujian PillMeter dan bandingkan dengan rekap laporan."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from pathlib import Path

import cv2

from app import photo_count, vision
from . import geometri, penghitung_awal
from .variasi import buat_varian

DATA = Path(__file__).resolve().parents[1] / 'data'
MODE_GEOMETRI = {
    'tepi_a4': geometri.crop_paper,
    'potongan_tengah': geometri.crop_fixed,
}


def baca_csv(path):
    with path.open(encoding='utf-8', newline='') as file:
        return list(csv.DictReader(file))


def hitung(area, penghitung):
    if area is None:
        return None
    _, bagian, _ = penghitung.count_photo(area)
    return list(penghitung.summarize(bagian).values())


def kolom_jumlah(row, nama):
    isi = [row[f'{nama}_{k}'] for k in 'abcd']
    return [int(nilai) for nilai in isi] if isi[0] else None


def area_aruco(foto):
    try:
        bidang, kualitas = vision.rectify(foto, {'board_profile': 'auto'})
    except vision.VisionError:
        return None
    if kualitas['board_profile'] != 'a4_25':
        return None
    x0, y0, x1, y1 = kualitas['roi_px']
    return bidang[y0:y1, x0:x1]


def periksa(tugas):
    path, uid, fingerprint, baris, uji = tugas
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != fingerprint:
        raise ValueError(f'Isi foto berubah: {path}')

    foto = vision.decode_image(raw)
    hasil = []
    for kondisi, kasus in baris.items():
        masukan = buat_varian(foto, kondisi)
        area = area_aruco(masukan)
        if uji == 'hitung':
            row = kasus[0]
            hasil.append({
                'foto': uid,
                'varian': kondisi,
                'acuan': kolom_jumlah(row, 'acuan'),
                'perkiraan': [
                    ('awal', hitung(area, penghitung_awal), kolom_jumlah(row, 'awal')),
                    ('akhir', hitung(area, photo_count), kolom_jumlah(row, 'akhir')),
                ],
            })
        else:
            skor = []
            for row in kasus:
                mode = row['mode']
                mode_area = area if mode == 'aruco' else MODE_GEOMETRI[mode](masukan)
                skor.append((mode, hitung(mode_area, penghitung_awal), kolom_jumlah(row, 'prediksi')))
            hasil.append({
                'foto': uid,
                'varian': kondisi,
                'acuan': kolom_jumlah(kasus[0], 'acuan'),
                'perkiraan': skor,
            })
    return hasil


def siapkan_tugas(foto, uji, asli_saja):
    nama = 'hasil-penghitungan.csv' if uji == 'hitung' else 'hasil-geometri.csv'
    kelompok = defaultdict(lambda: defaultdict(list))
    for row in baca_csv(DATA / nama):
        if asli_saja and row['varian'] != 'asli':
            continue
        kelompok[row['foto']][row['varian']].append(row)

    tugas = []
    for row in baca_csv(DATA / 'acuan-foto.csv'):
        uid = row['foto']
        path = foto / Path(row['berkas']).name
        if not path.is_file():
            raise FileNotFoundError(f'Foto tidak ditemukan: {path}')
        tugas.append((path, uid, row['sha256'], dict(kelompok[uid]), uji))
    return tugas


def siapkan_proses():
    cv2.setNumThreads(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--foto', type=Path, default=DATA / 'foto')
    parser.add_argument('--uji', choices=('hitung', 'geometri'), default='hitung')
    parser.add_argument('--asli-saja', action='store_true')
    parser.add_argument('--pekerja', type=int, default=4)
    args = parser.parse_args()
    if args.pekerja < 1:
        parser.error('--pekerja minimal 1')

    tugas = siapkan_tugas(args.foto, args.uji, args.asli_saja)
    hitungan = defaultdict(lambda: [0, 0])
    perbedaan = []
    with ProcessPoolExecutor(max_workers=args.pekerja, initializer=siapkan_proses) as pool:
        for grup in pool.map(periksa, tugas):
            for row in grup:
                for mode, prediksi, laporan in row['perkiraan']:
                    jumlah = hitungan[mode]
                    jumlah[0] += int(prediksi == row['acuan'])
                    jumlah[1] += 1
                    if prediksi != laporan:
                        perbedaan.append((row['foto'], row['varian'], mode, prediksi, laporan))

    for mode, (tepat, total) in hitungan.items():
        print(f'{mode}: {tepat}/{total} komposisi sesuai acuan.')
    print(f'Perbedaan terhadap rekap laporan: {len(perbedaan)}.')
    for foto, varian, mode, prediksi, laporan in perbedaan[:12]:
        print(f'{foto}, {varian}, {mode}: didapat {prediksi}, rekap {laporan}')
    return int(bool(perbedaan))


if __name__ == '__main__':
    raise SystemExit(main())
