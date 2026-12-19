# PillMeter

PillMeter menghitung tablet dan kapsul dari foto. Proyek ini dibuat untuk tugas akhir Visi Komputer, Kelompok 13 RK-A1, Teknik Robotika dan Kecerdasan Buatan, Universitas Airlangga.

Kami memakai alas A4 dengan penanda ArUco untuk meratakan perspektif. Program lalu menghitung kapsul merah muda, tablet hijau, tablet jingga, dan kapsul hijau. Hasilnya bisa dilihat sebagai jumlah per jenis, total, dan foto beranotasi.

![Hasil hitung pada foto contoh](docs/contoh-hasil.jpg)

## Isi repositori

| Bagian | Berkas |
| --- | --- |
| Aplikasi | [Halaman web](app/static/pillmeter.html), [penghitung](app/photo_count.py), dan [koreksi perspektif](app/vision.py) |
| Bahan uji | [Alas ArUco A4](app/static/assets/alas-aruco-25mm.pdf), [foto contoh](app/static/assets/contoh.jpg), dan [131 foto asli di Drive](https://drive.google.com/drive/folders/1tO86fGLCICQETwBoOVOs0n6tdkhIMOoS) |
| Hasil uji | [Rekap Excel](data/hasil-uji.xlsx), [data per kondisi](data), dan [skrip evaluasi](evaluasi) |
| Dokumen | [Artikel](docs/artikel-pillmeter.pdf), [poster A2](docs/poster-a2.pdf), dan [diagram alir](docs/diagram-alir.pdf) |

## Menjalankan aplikasi

Gunakan Python 3.12. Dari folder repositori, jalankan:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app
```

Buka [PillMeter](http://127.0.0.1:8000/), lalu klik **Pakai foto contoh** atau pilih foto JPG, PNG, atau WebP. Untuk mengambil foto baru, cetak alas A4 pada ukuran **100%**. Sisi kotak penanda harus berukuran **25 mm**. Letakkan obat di tengah alas dan pastikan penandanya terlihat. Tanda `*` pada hasil menunjukkan bagian foto yang perlu dicek ulang.

## Video demonstrasi

[Video demonstrasi PillMeter](https://youtube.com/shorts/zHNMshYQKcE) memperlihatkan penggunaan kamera langsung dengan alas cetak dan penyangga. Versi aplikasi dalam repositori ini adalah versi penghitungan dari foto; hasil uji berikut tidak mengukur ketepatan kamera langsung.

## Hasil pengujian

| Masukan | Metode awal | Metode akhir |
| --- | ---: | ---: |
| Foto asli | 130/131 | 131/131 |
| Variasi digital awal | 529/534 | 534/534 |
| Variasi digital tambahan | 513/524 | 524/524 |
| **Semua kondisi** | **1.172/1.189** | **1.189/1.189** |

Satu kondisi dinilai tepat jika jumlah keempat jenis cocok dengan acuan. Pada enam kondisi, total metode awal sudah tepat meskipun tablet dan kapsul hijau tertukar. Variasi digital berasal dari foto asli yang sama, dan sebagian kesalahan dipakai untuk memperbaiki penghitung. Rincian perbandingan ArUco, tepi kertas, dan potongan tengah ada di [ringkasan evaluasi](docs/evaluasi.md).

## Mengulang evaluasi

Skrip membaca foto dari `data/foto`. Jika folder lokal itu masih kosong, salin 131 foto dari [folder dataset](https://drive.google.com/drive/folders/1tO86fGLCICQETwBoOVOs0n6tdkhIMOoS). Nama berkas sesuai dengan [tabel acuan](data/acuan-foto.csv).

```bash
python -m evaluasi.jalankan --uji hitung --asli-saja
python -m evaluasi.jalankan --uji hitung
python -m evaluasi.jalankan --uji geometri
python -m evaluasi.analisis_galat
```

Perintah pertama memeriksa foto asli. Perintah kedua mengulang penghitungan pada 1.189 kondisi. Perintah ketiga membandingkan geometri pada 665 kondisi dengan penghitung awal yang sama. Perintah terakhir menghitung kembali galat jumlah dan FP/FN pada tingkat kehadiran jenis dari rekap CSV.
