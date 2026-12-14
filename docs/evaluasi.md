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
