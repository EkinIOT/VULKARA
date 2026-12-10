/*
  DATA CONTOH untuk kerangka tampilan.
  Semua nama gunung, wilayah, dan orang fiktif. Bukan data MAGMA dan bukan data nyata.
  Ganti dengan panggilan ke backend setelah penarik data MAGMA tersedia.
*/
(function (w) {
  'use strict';

  var now = Date.now();
  var MIN = 60000, HR = 3600000;
  function ago(ms) { return new Date(now - ms); }

  var STATUS_RANTAI = {
    belum_dibuka: { text: 'Belum dibuka', variant: 'warn' },
    diterima: { text: 'Diterima', variant: '' },
    sudah_dikabari: { text: 'Warga sudah dikabari', variant: 'done' },
    butuh_bantuan: { text: 'Butuh bantuan', variant: 'review' }
  };

  var TINDAKAN = [
    { id: 'tidak_ada_perubahan', text: 'Tidak ada perubahan' },
    { id: 'dibatasi', text: 'Dibatasi' },
    { id: 'ditutup', text: 'Ditutup' },
    { id: 'perlu_info', text: 'Perlu informasi tambahan' },
    { id: 'tidak_terdampak', text: 'Tidak terdampak' }
  ];

  var gunung = [
    {
      id: 'gc-a', nama: 'Gunung Contoh A', wilayah: 'Kabupaten Contoh 1',
      level: 3, levelNama: 'Siaga', versi: 'v13',
      publishedAt: ago(50 * MIN), fetchedAt: ago(4 * MIN),
      rekomendasi:
        '1. Masyarakat di sekitar G. Contoh A dan pengunjung/wisatawan tidak melakukan aktivitas dalam radius 5 km dari kawah aktif.\n' +
        '2. Di luar radius tersebut, masyarakat mewaspadai bahaya awan panas guguran dan lahar di sepanjang aliran sungai yang berhulu di puncak, terutama di sektor selatan-tenggara.\n' +
        '3. Masyarakat mengikuti arahan pemerintah daerah dan BPBD setempat.'
    },
    {
      id: 'gc-b', nama: 'Gunung Contoh B', wilayah: 'Kabupaten Contoh 2',
      level: 2, levelNama: 'Waspada', versi: 'v4',
      publishedAt: ago(6 * HR), fetchedAt: ago(95 * MIN),
      rekomendasi: 'Masyarakat dan pengunjung tidak mendekati kawah dalam radius 2 km.'
    },
    {
      id: 'gc-c', nama: 'Gunung Contoh C', wilayah: 'Kabupaten Contoh 3',
      level: 1, levelNama: 'Normal', versi: 'v21',
      publishedAt: ago(30 * HR), fetchedAt: ago(4 * MIN),
      rekomendasi: 'Pengunjung mengikuti rambu dan arahan petugas pos pengamatan di kawasan kawah.'
    }
  ];

  var versi = {
    'gc-a': {
      lama: 'v12', baru: 'v13',
      token: [
        { k: 'same', t: '1. Masyarakat di sekitar G. Contoh A dan pengunjung/wisatawan tidak melakukan aktivitas dalam radius ' },
        { k: 'del', t: '3 km' },
        { k: 'ins', t: '5 km' },
        { k: 'same', t: ' dari kawah aktif.\n2. Di luar radius tersebut, masyarakat mewaspadai bahaya awan panas guguran dan lahar di sepanjang aliran sungai yang berhulu di puncak' },
        { k: 'ins', t: ', terutama di sektor selatan-tenggara' },
        { k: 'same', t: '.\n3. Masyarakat mengikuti arahan pemerintah daerah dan BPBD setempat.' }
      ]
    }
  };

  var objek = [
    { id: 'o1', nama: 'Jalur Pendakian Contoh Utara', jenis: 'Jalur', gunung: 'gc-a', status: 'perlu_ditinjau', versiLama: 'v12', versiBaru: 'v13' },
    { id: 'o2', nama: 'Jalur Pendakian Contoh Selatan', jenis: 'Jalur', gunung: 'gc-a', status: 'perlu_ditinjau', versiLama: 'v12', versiBaru: 'v13' },
    { id: 'o3', nama: 'Desa Contoh Satu', jenis: 'Desa', gunung: 'gc-a', status: 'perlu_ditinjau', versiLama: 'v12', versiBaru: 'v13' },
    {
      id: 'o4', nama: 'Desa Contoh Dua', jenis: 'Desa', gunung: 'gc-a', status: 'diputuskan', versiLama: 'v12', versiBaru: 'v13',
      keputusan: { tindakan: 'tidak_terdampak', catatan: 'Berada di luar sektor yang disebut pada teks rekomendasi.', waktu: ago(20 * MIN) }
    },
    { id: 'o5', nama: 'Titik Kumpul Contoh 1', jenis: 'Titik kumpul', gunung: 'gc-a', status: 'perlu_ditinjau', versiLama: 'v12', versiBaru: 'v13' }
  ];

  var rantai = {
    nama: 'BPBD Kabupaten Contoh 1', tipe: 'BPBD', status: null,
    anak: [
      {
        nama: 'Kecamatan Contoh I', tipe: 'Kecamatan', status: 'diterima',
        anak: [
          {
            nama: 'Desa Contoh Satu', tipe: 'Desa', status: 'diterima',
            anak: [
              { nama: 'Dusun Alfa', tipe: 'Dusun', status: 'sudah_dikabari', anak: [] },
              { nama: 'Dusun Beta', tipe: 'Dusun', status: 'belum_dibuka', anak: [] },
              { nama: 'Dusun Gamma', tipe: 'Dusun', status: 'butuh_bantuan', anak: [] }
            ]
          },
          {
            nama: 'Desa Contoh Dua', tipe: 'Desa', status: 'sudah_dikabari',
            anak: [{ nama: 'Dusun Delta', tipe: 'Dusun', status: 'sudah_dikabari', anak: [] }]
          }
        ]
      },
      {
        nama: 'Kecamatan Contoh II', tipe: 'Kecamatan', status: 'belum_dibuka',
        anak: [
          {
            nama: 'Desa Contoh Tiga', tipe: 'Desa', status: 'belum_dibuka',
            anak: [{ nama: 'Dusun Epsilon', tipe: 'Dusun', status: 'belum_dibuka', anak: [] }]
          }
        ]
      }
    ]
  };

  var audit = [
    { waktu: ago(20 * MIN), pelaku: 'Petugas Contoh A', objek: 'Desa Contoh Dua', versi: 'v13', tindakan: 'Tidak terdampak', catatan: 'Berada di luar sektor yang disebut pada teks rekomendasi.' },
    { waktu: ago(3 * HR), pelaku: 'Petugas Contoh B', objek: 'Jalur Pendakian Contoh Utara', versi: 'v12', tindakan: 'Dibatasi', catatan: 'Titik balik dipindah ke pos 2.' },
    { waktu: ago(26 * HR), pelaku: 'Supervisor Contoh', objek: 'Titik Kumpul Contoh 1', versi: 'v11', tindakan: 'Tidak ada perubahan', catatan: 'Lokasi di luar radius pada rekomendasi.' }
  ];

  var keputusanPublik = {
    'gc-a': [
      { objek: 'Jalur Pendakian Contoh Utara', tindakan: 'Dibatasi', versi: 'v12', waktu: ago(3 * HR) }
    ]
  };

  w.VULKARA_DATA = {
    fetchedAt: ago(4 * MIN),
    maxAgeMs: 30 * MIN,
    gunung: gunung,
    versi: versi,
    objek: objek,
    rantai: rantai,
    audit: audit,
    keputusanPublik: keputusanPublik,
    statusRantai: STATUS_RANTAI,
    tindakan: TINDAKAN
  };
})(window);
