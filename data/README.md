# Data uji PillMeter

| Berkas | Isi |
| --- | --- |
| [Hitungan acuan](acuan-foto.csv) | 131 foto unik, jumlah manual untuk tiap jenis, dan SHA-256 berkas. |
| [Hasil penghitungan](hasil-penghitungan.csv) | Prediksi metode awal dan akhir untuk 1.189 kondisi. |
| [Hasil geometri](hasil-geometri.csv) | Tiga metode pada 665 kondisi, dengan total 1.995 baris. |
| [Rekap Excel](hasil-uji.xlsx) | Ringkasan dan tabel yang bisa disaring berdasarkan foto atau variasi. |

Kode A adalah kapsul merah muda, B tablet hijau, C tablet jingga, dan D kapsul hijau. Pada kolom ketepatan, `1` berarti hitungan sesuai dengan acuan, dan `0` berarti ada selisih. Ketepatan per jenis memeriksa keempat jumlah sekaligus.

[Folder Dataset PillMeter](https://drive.google.com/drive/folders/1tO86fGLCICQETwBoOVOs0n6tdkhIMOoS) memuat foto sumber yang bisa dibuka satu per satu. Skrip pengujian membuat kembali variasi digital dari foto tersebut.
