# Riset, celah, dan Jendela lahar

Disusun 13 Desember 2026. Ringkasan riset yang mendasari perbaikan pada branch `version1` dan fitur Jendela lahar.

## 1. Sistem sejenis yang sudah matang

| Sistem | Yang dilakukan | Pelajaran untuk VULKARA |
|---|---|---|
| PHIVOLCS (Filipina), *Lahar Advisory* Mayon dan Kanlaon | Advisori lahar terbit saat ada sistem cuaca yang membawa hujan lebat, menyebut **alur sungai tertentu** yang menyimpan endapan erupsi, dan meminta pemda bersiap. | Lahar dikelola per alur sungai dan dipicu hujan, bukan oleh perubahan tingkat aktivitas. |
| USGS Volcano Notification Service | Langganan notifikasi per gunung; *Volcano Activity Notice* mencakup bahaya lahar. | Pengguna lapangan butuh penanda yang datang ke mereka, bukan hanya halaman status. |
| Jepang (MLIT), informasi darurat bencana sedimen pascaerupsi | Setelah erupsi yang meningkatkan risiko aliran debris, pemerintah pusat melakukan survei darurat dan memberi pemda informasi **wilayah dan waktu** ancaman untuk keputusan evakuasi. | Keputusan tetap di pemda; informasi pusat dibawa ke keputusan setempat. |
| BMKG, data prakiraan cuaca terbuka | Prakiraan 3 hari per desa (kode adm4), slot 3 jam dengan curah hujan `tp` (mm). Wajib atribusi "Sumber: BMKG", tidak boleh mengubah data. | Sumber hujan resmi Indonesia per desa, bisa dibandingkan dengan ambang milik BPBD. |
| Riset ambang hujan lahar Merapi (UGM, Kobe Univ.) | Lahar Merapi umumnya dipicu hujan rata-rata sekitar 40 mm dalam 2 jam; ambang berbeda per sungai dan berubah setelah erupsi. | VULKARA tidak boleh menetapkan ambang sendiri. Ambang adalah keputusan BPBD dengan sumber yang jelas. |
| Laporan aktivitas PVMBG (VAR) | Pos pengamatan mencatat **"gempa Getaran Banjir"**, rekaman seismograf aliran banjir/lahar, di laporan 6 atau 24 jam. Contoh: Semeru, 13 Des 2026 06:00–12:00 WIB, "1 kali gempa Getaran Banjir … lama gempa 3317.0 detik". | Ada sinyal lahar **resmi** di API MAGMA yang belum dipakai siapa pun untuk memicu tindakan. |

## 2. Celah pada branch `version1` dan yang diperbaiki

| Celah | Dampak | Perbaikan |
|---|---|---|
| Antrean tinjau hanya bergerak saat teks rekomendasi berubah. | Bahaya lahar naik saat teks **tidak** berubah (rekomendasi Semeru sama berbulan-bulan; banjir lahar Marapi Mei 2024 terjadi saat Level II tetap). Objek di alur sungai tidak pernah ditinjau pada saat paling penting. | **Jendela lahar** (`backend/app/lahar.py`). |
| Waktu terbit laporan 6 jam salah 6 jam. `noticenumber` 0600 berarti periode 06:00–12:00, tetapi dibaca sebagai akhir periode. | Untuk gunung Level III/IV (Merapi, Semeru, Awu per 13 Des 2026), "Dipublikasikan" tampil lebih awal dari seharusnya. Aturan 8.1 mewajibkan waktu terbit yang benar. | Waktu diambil dari kalimat periode resmi di `share.description` (`periode_laporan`). |
| Tidak ada tautan ke laporan asli. | Pembaca dan panitia tidak bisa langsung mencocokkan tampilan dengan MAGMA (aturan 8.6). | Halaman publik menautkan laporan asli dan menampilkan kalimat periodenya. |
| Jawaban 429 tidak ditahan. | Berisiko mengulang permintaan sebelum `Retry-After` lewat. | Klien menyimpan `Retry-After` dan menahan permintaan berikutnya. |

## 3. Batas yang sengaja dijaga

- Tidak memprediksi lahar dan tidak menghitung zona. Pemicu otomatis resmi hanya kalimat *Getaran Banjir* dari laporan
  PVMBG. Prakiraan hujan berasal dari BMKG dan hanya membuka jendela bila **BPBD** sudah menetapkan ambang beserta
  sumbernya.
- Tidak pernah menyatakan aman. Jendela yang berakhir ditulis "bukan pernyataan aman", dan objek yang tidak ditandai
  ditulis "bukan berarti aman".
- Teks dari MAGMA dan BMKG ditampilkan apa adanya. Kutipan rekomendasi adalah baris utuh dari teks asli.
- Data di luar MAGMA diberi label sumber di setiap blok. Data simulasi diberi label **DATA CONTOH**.

## 4. Verifikasi dengan data asli (13 Des 2026)

- `cli tarik` mode live: 69 gunung, 69 laporan VAR, 15 kejadian letusan. Laporan Semeru 06:00–12:00 WIB memuat
  *Getaran Banjir* dan membuka jendela untuk objek uji "jembatan di Besuk Kobokan".
- Cek lokasi (-8.155, 112.985): KRB SEMERU indga 2, "berpotensi terlanda aliran awan panas, aliran lava, guguran
  batu pijar, dan aliran lahar".
- BMKG adm4 35.08.01.2001: 9 slot prakiraan terbaca. API mengalihkan ke `www.bmkg.go.id/publik/cuaca/…` dan klien
  mengikuti pengalihan itu.

## 5. Sumber

- PHIVOLCS, Lahar Advisory for Mayon Volcano, 24 Des 2019: https://www.phivolcs.dost.gov.ph/lahar-advisory-for-mayon-volcano-24-december-2019-12-00-nn/
- GMA News, PHIVOLCS lahar advisory Mayon dan Kanlaon (2025): https://www.gmanetwork.com/news/scitech/science/967244/phivolcs-lahar-advisory-mayon-kanlaon/story
- USGS Volcano Notification Service: https://www.usgs.gov/mission-areas/natural-hazards/science/volcano-notification-service-vns
- USGS, jenis notifikasi gunung api: https://www.usgs.gov/natural-hazards/volcano-hazards/notifications
- MLIT Jepang, survei darurat dan informasi bencana sedimen pascaerupsi: https://www.mlit.go.jp/report/press/sabo01_hh_000088.html
- BMKG, data prakiraan cuaca terbuka: https://github.com/infoBMKG/data-cuaca
- BMKG, ketentuan penggunaan (atribusi "Sumber: BMKG"): https://ppsdm.bmkg.go.id/term-of-use
- Syarifuddin (2018), pemantauan lahar Merapi dengan radar X-MP, Kobe University: https://da.lib.kobe-u.ac.jp/da/kernel/D1007178/D1007178.pdf
- Hapsari dkk. (2019), ambang hujan lahar Merapi, J. Disaster Research 14(5): https://www.fujipress.jp/jdr/dr/dsstr001400050811/
- Antara, Getaran banjir lahar Semeru tercatat lebih dari tiga jam: https://www.antaranews.com/berita/5316199/getaran-banjir-lahar-hujan-semeru-tercatat-lebih-dari-tiga-jam
- CNA Indonesia, banjir lahar Sumbar Mei 2024 dan pengakuan pemerintah: https://www.cna.id/indonesia/korban-jiwa-banjir-lahar-dingin-sumbar-meroket-jadi-67-pemerintah-akui-lengah-padahal-sudah-diperingatkan-16311
- Dokumentasi resmi MAGMA - OPEN API v2: https://documenter.getpostman.com/view/8106830/2sBY4Mu1rW
