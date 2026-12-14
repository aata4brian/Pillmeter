# PillMeter

PillMeter menghitung tablet dan kapsul dari satu foto. Proyek ini dibuat untuk tugas akhir Visi Komputer, Kelompok 13 RK-A1, Teknik Robotika dan Kecerdasan Buatan, Universitas Airlangga.

Kami memakai alas A4 dengan empat penanda ArUco agar sudut pengambilan foto bisa dikoreksi sebelum obat dihitung. Hasilnya berupa jumlah per jenis, total, dan foto dengan garis di sekitar objek yang terdeteksi. Empat jenis yang dipakai adalah kapsul merah muda, tablet hijau, tablet jingga, dan kapsul hijau.

## Jalankan

Gunakan Python 3.12. Buka terminal di folder repo, lalu jalankan:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app
```

Buka [halaman PillMeter](http://127.0.0.1:8000/). Pilih **Pakai foto contoh** untuk mencoba hasilnya, atau pilih foto sendiri dalam format JPG, PNG, atau WebP. Foto diproses di komputer yang menjalankan aplikasi.

Untuk foto sendiri, cetak [alas ArUco A4](app/static/assets/alas-aruco-25mm.pdf) pada ukuran **100%**. Sisi kotak hitam harus berukuran **25 mm**. Letakkan obat di area tengah dan usahakan keempat penanda terlihat pada foto.

## Cara hitung

1. ArUco dipakai untuk meratakan perspektif foto dan memotong area obat.
2. Warna setiap piksel dibandingkan dengan warna alas di sekitarnya.
3. Tablet dihitung dari lingkaran yang sesuai dengan maskernya. Untuk warna hijau, tablet diperiksa dulu sebelum sisa area dihitung sebagai kapsul.
4. Untuk kapsul merah muda yang menempel, peta jarak dan *watershed* membantu memisahkan ujung yang masih terlihat.

Tanda `*` pada gambar menunjukkan area yang perlu dicek ulang.

## Hasil uji

| Masukan | Metode awal | Metode akhir |
| --- | ---: | ---: |
| Foto asli | 130/131 | 131/131 |
| Variasi digital awal | 529/534 | 534/534 |
| Variasi digital tambahan | 513/524 | 524/524 |
| **Semua kondisi** | **1.172/1.189** | **1.189/1.189** |

Satu kondisi dinyatakan tepat jika keempat jumlah per jenis sesuai dengan hitungan manual. Variasi digital berasal dari foto yang sama, dan beberapa kesalahan dipakai untuk menyempurnakan aturan hitung. Hasil ini berlaku pada data evaluasi proyek.

- [Ringkasan evaluasi](docs/evaluasi.md)
- [Diagram alir penghitungan](docs/diagram-alir.pdf)
