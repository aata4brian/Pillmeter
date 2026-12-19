# Evaluasi penghitungan

Dataset berisi **131 foto asli unik** dengan **1.500 objek**. Variasi digital menghasilkan 1.058 masukan tambahan, termasuk perubahan terang, perspektif, kompresi JPEG, pengaburan, dan penurunan resolusi.

## Pengaruh koreksi perspektif

Penghitung yang sama diuji dengan tiga cara menentukan area obat. Setiap baris memakai kumpulan foto yang sama.

| Masukan | ArUco | Tepi kertas A4 | Potongan tengah |
| --- | ---: | ---: | ---: |
| Foto asli | 130/131 | 130/131 | 59/131 |
| Variasi awal | 529/534 | 531/534 | 133/534 |
| **Gabungan** | **659/665** | **661/665** | **192/665** |

ArUco dan tepi A4 sama-sama tepat pada 658 kondisi. Empat kondisi memberi hasil berbeda antara kedua metode. Potongan tengah masih menyimpan kemiringan foto sehingga ukuran dan bentuk objek lebih sulit dibandingkan.

## Kesalahan yang diperbaiki

| Selisih metode awal dari jumlah acuan | Kondisi |
| --- | ---: |
| Tablet hijau kurang 1, kapsul hijau lebih 1 | 6 |
| Tablet hijau lebih 1 | 5 |
| Kapsul merah muda lebih 1 | 5 |
| Tablet hijau kurang 3, kapsul hijau lebih 2 | 1 |

Ketujuh belas kesalahan berasal dari sembilan foto sumber. Pada enam kondisi, salah klasifikasi tablet hijau dan kapsul hijau saling meniadakan saat dijumlahkan. Karena itu, pengujian memeriksa jumlah setiap jenis dan jumlah total.

Pengujian memakai empat jenis obat pada alas yang sama. Variasi digital membantu melihat pengaruh gangguan pada foto, sedangkan ketepatan pada sesi pemotretan baru belum diukur.

## Galat jumlah dan kehadiran jenis

| Jenis | Lebih hitung | Kurang hitung | FP kehadiran | FN kehadiran |
| --- | ---: | ---: | ---: | ---: |
| Kapsul merah muda | 5 | 0 | 0 | 0 |
| Tablet hijau | 5 | 9 | 4 | 0 |
| Tablet jingga | 0 | 0 | 0 | 0 |
| Kapsul hijau | 8 | 0 | 5 | 0 |
| **Total metode awal** | **18** | **9** | **9** | **0** |
| **Total metode akhir** | **0** | **0** | **0** | **0** |

Jika hanya jumlah total yang dinilai, metode awal menghasilkan 10 kelebihan dan satu kekurangan hitung. Untuk kehadiran jenis (4.756 pasangan kondisi–jenis), TP/FP/FN/TN metode awal adalah 2.332/9/0/2.415. Metode akhir menghasilkan 2.332/0/0/2.424. Sebanyak 25 kondisi alas kosong benar pada kedua metode.

FP berarti suatu jenis dilaporkan hadir padahal tidak ada; FN berarti jenis yang ada tidak dilaporkan. Angka ini bukan FP/FN deteksi objek individual karena data acuan hanya jumlah, tanpa kotak atau masker setiap objek.

```bash
python -m evaluasi.analisis_galat
```

Skrip membaca `data/hasil-penghitungan.csv` dan menghitung ulang selisih per jenis, galat jumlah total, kehadiran jenis, serta kondisi keliru per variasi.

## Variasi digital

| Perlakuan | Parameter | Jumlah |
| --- | --- | ---: |
| Gamma terang | 1,25 | 89 |
| Gradien maju dan balik | 0,67–1,03 (dua arah) | 178 |
| Warna hangat | Faktor B/G/R: 0,88/0,98/1,06 | 89 |
| Perspektif | Empat sudut digeser | 89 |
| Perspektif dan gradien balik | Gabungan | 89 |
| Gamma gelap | 0,85 | 131 |
| Blur Gaussian | Kernel 5 × 5, sigma 1,1 | 131 |
| Kompresi JPEG | Kualitas 50 | 131 |
| Penurunan resolusi | Skala 65% | 131 |

Transformasi ada pada [variasi.py](../evaluasi/variasi.py). Variasi awal diterapkan pada 89 foto; empat perlakuan tambahan diterapkan pada 131 foto. Keduanya digunakan bersama 131 foto asli. Karena variasi berasal dari foto sumber yang sama dan hasil kesalahan dipakai untuk memperbaiki aturan, ketepatan akhir merupakan hasil evaluasi retrospektif, bukan bukti generalisasi pada sesi baru.
