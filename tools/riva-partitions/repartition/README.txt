riva-repartition-100M-v2 (publik, dua tahap)
=============================================

TARGET: Redmi 5A "riva" 16 GB (disk 30.535.680 sektor), GPT stok.
JANGAN flash di device lain (termasuk Redmi 2).

ZIP INI PUBLIK DAN TIDAK BERISI PARTISI UNIK HP SIAPA PUN.
Tidak ada IMEI/EFS/persist/keystore/modemst/fsg dari HP pembuat zip.
Tahap 1 membaca p26..p47 milik HP target sendiri dan menyimpannya ke
microSD sebagai backup; tahap 2 memakai GPT baru yang sama.

KEWAJIBAN
- Kartu microSD eksternal terpasang dan terbaca TWRP di /sdcard1
  (atau /external_sd), bisa ditulis, ruang kosong >= 200 MB.
  Backup berukuran 144.515.072 byte (137,8 MiB).
- Gunakan ADB sideload dari PC, atau pasang zip di SD eksternal.
  Jangan menaruh zip di userdata internal dan jangan pakai
  zip signature verification (zip unsigned).

PERINGATAN
- Flash ini mengecilkan system 3 GiB -> 100 MiB, menggeser p25..p48,
  dan memperbesar userdata menjadi 13.075 GiB.
- system, cache, cust, dan userdata akan diformat/ditimpa.
- p1..p23 TIDAK disentuh (modemst1/2, fsg, fsc, sec, devinfo, boot,
  recovery, aboot, dll). IMEI/EFS tetap.
- ZIP INI TIDAK MENYIMPAN PARTISI UNIK DI DALAM ZIP. Backup dibuat
  on-device ke microSD dan berisi data unik HP Anda. Jangan bagikan
  file backup tersebut.

TAHAP 1 (GPT stok)
1. HP di TWRP. Dari PC:
     adb sideload riva-repartition-100M-v2.zip
2. Script mengecek GPT stok dan ukuran disk, membuat backup p26..p47
   di /sdcard1/riva-ios16/riva-unique-p26-p47.bin (+ .sha256),
   menyalinnya ke offset baru, lalu menulis GPT baru.
   Output: "TAHAP 1 SELESAI".
3. Reboot ke bootloader (TWRP: Reboot -> Bootloader).
4. Dari PC:
     fastboot boot <twrp-riva.img>
   JANGAN reboot ke system di antara tahap.

TAHAP 2 (GPT baru)
5. Setelah TWRP hidup lagi, sideload zip yang sama:
     adb sideload riva-repartition-100M-v2.zip
6. Script memverifikasi GPT baru, backup microSD, dan isi p26..p47,
   lalu memformat system 100 MiB, cache 256 MiB, cust 512 MiB, dan
   userdata 13.075 GiB. Output: "TAHAP 2 SELESAI".

HASIL
- system : 100 MiB, mulai LBA 1.054.720
- cache  : 256 MiB
- p25..p48 tetap nama/tipe/ukuran, dirapatkan
- userdata: 27.421.007 sektor = 13.389,164 MiB = 13,075 GiB
- p49 mulai LBA 3.114.640

RESTORE PABRIK
Kartu microSD berisi backup wajib dipertahankan. Untuk kembali ke
pabrik, ikuti README di riva-restore-pabrik-parts-v2.zip.
