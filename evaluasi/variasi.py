"""Perubahan citra yang dipakai untuk menguji ketahanan penghitung."""

import cv2
import numpy as np


def gamma(foto, nilai):
    skala = np.arange(256) / 255
    tabel = np.rint(255 * skala ** nilai).astype(np.uint8)
    return cv2.LUT(foto, tabel)


def gradien(foto, kiri, kanan):
    bobot = np.linspace(kiri, kanan, foto.shape[1], dtype=np.float32)
    return np.rint(np.clip(foto * bobot[None, :, None], 0, 255)).astype(np.uint8)


def perspektif(foto):
    tinggi, lebar = foto.shape[:2]
    asal = np.float32([[0, 0], [lebar-1, 0], [lebar-1, tinggi-1], [0, tinggi-1]])
    tujuan = np.float32([[.10, .06], [.90, .10], [.97, .94], [.03, .90]])
    tujuan *= np.float32([lebar-1, tinggi-1])
    H = cv2.getPerspectiveTransform(asal, tujuan)
    return cv2.warpPerspective(foto, H, (lebar, tinggi), borderValue=(210, 210, 210))


def buat_varian(foto, kondisi):
    if kondisi == 'asli':
        return foto
    if kondisi == 'gamma_1_25':
        return gamma(foto, 1.25)
    if kondisi == 'gamma_0_85':
        return gamma(foto, .85)
    if kondisi == 'gradien_maju':
        return gradien(foto, .67, 1.03)
    if kondisi == 'gradien_balik':
        return gradien(foto, 1.03, .67)
    if kondisi == 'warna_hangat':
        skala_warna = np.array([.88, .98, 1.06], dtype=np.float32)
        return np.rint(np.clip(foto * skala_warna, 0, 255)).astype(np.uint8)
    if kondisi == 'perspektif':
        return perspektif(foto)
    if kondisi == 'perspektif_dan_gradien_balik':
        return gradien(perspektif(foto), 1.03, .67)
    if kondisi == 'blur_gaussian':
        return cv2.GaussianBlur(foto, (5, 5), 1.1)
    if kondisi == 'jpeg_50':
        berhasil, hasil = cv2.imencode('.jpg', foto, [cv2.IMWRITE_JPEG_QUALITY, 50])
        if not berhasil:
            raise ValueError('Gagal membuat variasi JPEG.')
        return cv2.imdecode(hasil, cv2.IMREAD_COLOR)
    if kondisi == 'resolusi_65':
        return cv2.resize(foto, None, fx=.65, fy=.65, interpolation=cv2.INTER_AREA)
    raise ValueError(f'Variasi tidak dikenal: {kondisi}')
