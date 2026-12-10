/*
  DATA CONTOH hanya untuk halaman Rantai kabar (fitur tambahan, belum dibangun).
  Semua nama gunung, wilayah, dan orang fiktif. Bukan data MAGMA dan bukan data nyata.
  Ganti dengan panggilan ke backend setelah penarik data MAGMA tersedia.
*/
(function (w) {
  'use strict';

  var STATUS_RANTAI = {
    belum_dibuka: { text: 'Belum dibuka', variant: 'warn' },
    diterima: { text: 'Diterima', variant: '' },
    sudah_dikabari: { text: 'Warga sudah dikabari', variant: 'done' },
    butuh_bantuan: { text: 'Butuh bantuan', variant: 'review' }
  };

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

  w.VULKARA_DATA = {
    rantai: rantai,
    statusRantai: STATUS_RANTAI
  };
})(window);
