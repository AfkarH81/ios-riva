riva-restore-pabrik-parts-v2 (publik)
=====================================

TARGET: Redmi 5A "riva" 16 GB, GPT stok.

INI BUKAN ROM LENGKAP DAN TIDAK BERISI PARTISI UNIK HP SIAPA PUN.
ZIP ini memulihkan GPT stok live dan partisi unik dari backup yang
dibuat oleh riva-repartition-100M-v2.zip di HP yang sama.

YANG DIBUTUHKAN
- Sudah menjalankan riva-repartition-100M-v2.zip di HP ini (dua tahap),
  sehingga microSD berisi:
    /sdcard1/riva-ios16/riva-unique-p26-p47.bin
    /sdcard1/riva-ios16/riva-unique-p26-p47.bin.sha256
- MicroSD eksternal terpasang di TWRP (/sdcard1 atau /external_sd).
- Sudah flash firmware stok lewat fastboot memakai
  flash_all_except_data_storage.sh (JANGAN flash_all.sh dan JANGAN
  flash/format userdata sebelum restore selesai).

YANG DILAKUKAN ZIP INI
- menulis GPT stok live (userdata penuh, GUID asli);
- mengembalikan p26..p33, p35..p36, p45..p47 dari backup microSD
  (persist, misc, keystore, config, oem, limits, mota, dip, syscfg,
  mcfg, apdp, msadp, dpo);
- mengosongkan p34/mdtp seperti stock flash;
- memformat userdata bila kernel sudah melihat ukuran penuh.

YANG TIDAK DILAKUKAN
- Tidak mem-flash system, cust, cache, boot, recovery, modem, atau
  p37..p44. Itu tugas firmware stok lewat fastboot.
- Tidak menyentuh p1..p23 (IMEI/EFS/modemst/fsg/fsc/sec/devinfo).
- Tidak mengubah/menghapus backup di microSD.

URUTAN RESTORE PABRIK
1. Dari PC, di fastboot, jalankan firmware stok:
     flash_all_except_data_storage.sh
2. Boot TWRP via fastboot:
     fastboot boot <twrp-riva.img>
3. Sideload zip ini:
     adb sideload riva-restore-pabrik-parts-v2.zip
4. Script mengecek system harus 3 GiB dan memverifikasi backup
   microSD. Jika backup tidak ada atau hash-nya salah, script berhenti
   tanpa menulis partisi.
5. Jika output berkata kernel masih memakai ukuran userdata lama:
   reboot, boot TWRP lagi, sideload zip ini SEKALI LAGI. Percobaan
   kedua akan memformat userdata.

CATATAN
- Zip unsigned; matikan zip signature verification di TWRP.
- Jangan salah pakai zip Redmi 2.
- Jangan menghapus kartu microSD sebelum restore selesai.
- File backup berisi data unik HP Anda. Jangan dibagikan.
