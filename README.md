# ARTISt Converter V2

Aplikasi desktop Windows untuk mengubah data uji terbang hasil export MAGALI (`.txt`) menjadi file `.0xl`. Data bisa dipotong per rentang waktu, satu per satu atau sekaligus banyak berdasarkan TestLog.

## Instalasi

### Cara A: pakai installer (disarankan, tanpa Python)

1. Buka [halaman Release terbaru](https://github.com/azmi9115/ARTIS-CONVERTER/releases/latest) dan unduh file `ARTISt_Converter_Setup_….exe`.
2. Klik dua kali file itu. Tidak perlu hak admin. Kalau muncul "Windows protected your PC", klik **More info → Run anyway**. Peringatan ini muncul karena installer belum punya tanda tangan digital.
3. Ikuti langkahnya sampai selesai, lalu buka dari Start Menu.

Untuk memperbarui, jalankan installer versi baru. Pengaturan dan parameter yang sudah diubah tetap tersimpan, juga setelah uninstall.

### Cara B: jalankan dari kode sumber

Yang dibutuhkan:

- Windows 64-bit
- [Python 3.8.10](https://www.python.org/downloads/release/python-3810/). Saat instalasi, centang **Add Python 3.8 to PATH**. Versi 3.9 ke atas tidak didukung.
- Koneksi internet saat instalasi

Langkahnya:

1. Unduh kode lewat tombol **Code → Download ZIP** lalu ekstrak, atau:

   ```
   git clone https://github.com/azmi9115/ARTIS-CONVERTER.git
   ```

2. Klik dua kali `setup.bat` dan tunggu sampai muncul **SETUP SELESAI**. Biasanya beberapa menit, tergantung koneksi.
3. Klik dua kali `test_install.bat` untuk memastikan semuanya terpasang.
4. Klik dua kali `run.bat` untuk membuka aplikasi.

Setup cukup sekali. Berikutnya langsung `run.bat`.

## Menyiapkan data

Susun folder seperti ini supaya file terbaca otomatis:

```
Folder Data\                            <- folder yang dipilih di aplikasi
└── OPS123_FN045_01012026\              <- OPSxxx_FNxxx_DDMMYYYY
    ├── 04 TestLog\
    │   └── testlog.csv
    └── 05 Export Data\
        ├── OPS123_FN045_01012026_10.txt
        └── Nama Subfolder\
            └── OPS123_FN045_01012026_Merge_128.txt
```

**Nama file MAGALI** harus `OPSxxx_FNxxx_DDMMYYYY_rate.txt`, boleh dengan keterangan tambahan sebelum rate. Rate yang didukung: `10`, `64`, dan `128`.

**TestLog** berupa CSV dengan pemisah koma atau titik koma:

```csv
No,Start Time,End Time,Description
1,09:05:00,09:06:30,Trim check
2,09:10:00,09:12:00,Flap extension
```

Jam boleh ditulis `09:05:00`, `09:05`, atau `09.05.00`. Deskripsi menjadi bagian nama file, jadi jangan memakai `/` atau `\`.

## Cara pakai

### 1. Pilih file

1. Buka tab **Converter**.
2. Pilih pesawat di **AIRCRAFT**. Database parameternya ikut berganti. Untuk memakai database lain, pilih **Load external...** di bagian **DATABASE**.
3. Di **FILE BROWSER**, klik **Browse** dan pilih folder data.
4. Klik file MAGALI yang mau dikonversi.

### 2. Pilih mode lalu konversi

**Manual**, untuk satu potongan data:

1. Isi **START TIME**, **END TIME**, dan **DESCRIPTION**. Centang **Full Time** kalau mau seluruh isi file.
2. Klik **Convert**.

**TestLog**, untuk banyak potongan sekaligus:

1. Klik folder operasinya supaya TestLog dimuat otomatis, atau pakai **Import CSV**. Kalau ada beberapa file TestLog, yang dimuat adalah yang pertama menurut abjad.
2. Pilih baris yang mau dikonversi, atau **Select All**.
3. Klik **Convert**. Setiap baris menjadi satu file.

Rentang waktu boleh melewati tengah malam, asalkan datanya memang melewati tengah malam.

### 3. Pilihan tambahan

| Pilihan | Fungsi |
|---|---|
| Space / Colon | Pemisah jam di hasil: `09 05 00.000` atau `09:05:00.000` |
| Full Time | Konversi seluruh isi file (hanya mode Manual) |
| Flutter Format | Header satu baris dan minimal 3 angka desimal. Otomatis aktif untuk data 128 Hz |
| Original Filename | Nama hasil tidak memakai deskripsi |

### 4. Ambil hasilnya

Hasil tersimpan **di folder yang sama dengan file sumber**, dengan nama seperti `PD1_OPS123_FN045_01012026_Trim check_10.0xl`. Folder hasil bisa diganti di **Settings**.

Riwayat konversi dicatat di `TIMELOG.csv` di folder yang sama. Kalau file itu sedang dibuka di Excel, catatannya masuk ke `TIMELOG_2.csv`.

Perhatikan peringatan di **EVENT STREAM**, misalnya baris yang terpotong atau jumlah kolom yang tidak cocok.

### Tab lain

- **TestLog**: buka, ubah, periksa (**Validate**), dan gabungkan (**Merge**) file TestLog.
- **Parameters**: lihat dan ubah database parameter (`.art`). Isi tiap baris: `key,symbol,nomor parameter,unit`.

  > **Save** di tab ini hanya menyimpan 4 kolom tersebut dan membuang baris yang tidak lengkap. Cadangkan file `.art` dulu sebelum mengubahnya.

### Pintasan keyboard

| Tombol | Fungsi |
|---|---|
| `Ctrl+1` / `Ctrl+2` / `Ctrl+3` | Tab Converter / TestLog / Parameters |
| `Ctrl+S` | Simpan |
| `Ctrl+,` | Settings |
| `F1` | About |

## Membuat `.exe` dan installer

1. Setelah `setup.bat` selesai, jalankan `build.bat`. Hasilnya ada di `dist\ARTISt_Converter\`. Folder ini bisa langsung dipakai tanpa installer, asal disalin utuh.
2. Untuk membuat installer, pasang [Inno Setup 6](https://jrsoftware.org/isinfo.php), buka `installer.iss`, lalu klik **Compile**. Hasilnya ada di folder `installer\`.

> `build.bat` **menghapus folder `dist` lama**, termasuk pengaturan di dalamnya. Salin dulu folder `config`-nya kalau masih dipakai.

## Kalau ada masalah

| Masalah | Solusi |
|---|---|
| `Python tidak ditemukan di PATH` | Instal ulang Python 3.8.10 dan centang **Add Python 3.8 to PATH** |
| Setup gagal mengunduh | Jalankan `setup.bat` lagi. Skrip mencoba beberapa server unduhan bergantian |
| Aplikasi tidak muncul | Jalankan `run_debug.bat` untuk melihat pesan errornya, atau cek folder `logs` |
| Pesan folder tidak bisa ditulis | Pindahkan aplikasi ke folder lain, misalnya di `D:\` |
| File tidak muncul di daftar | Cek nama file dan susunan foldernya, lalu klik **Scan Ulang** |
| Hasil 0 baris | Rentang waktu tidak ada di dalam data. Cek jam awal dan akhir file |

## Pengujian

```
.venv\Scripts\python.exe -m unittest discover -s tests -t .
```
