/* Rekam jejak: dibaca dari log append-only di server. Keutuhan rantai dicek server setiap kali dimuat. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var api = window.VULKARA_API;
  var el = ui.el;
  var body = document.getElementById('isi-audit');
  var status = document.getElementById('status-rantai');

  var TINDAKAN = {
    tidak_ada_perubahan: 'Tidak ada perubahan', dibatasi: 'Dibatasi', ditutup: 'Ditutup',
    perlu_info: 'Perlu informasi tambahan', tidak_terdampak: 'Tidak terdampak'
  };
  var AKSI = {
    versi_baru: 'Versi rekomendasi baru dari MAGMA', keputusan: 'Keputusan', masuk: 'Masuk',
    objek_didaftarkan: 'Objek didaftarkan', pengguna_dibuat: 'Pengguna dibuat'
  };

  function ringkas(r) {
    var d = r.detail || {};
    if (r.aksi === 'keputusan') return [TINDAKAN[d.tindakan] || d.tindakan, d.catatan || ''];
    if (r.aksi === 'versi_baru') {
      return [AKSI.versi_baru, 'Level ' + (d.level_lama === null || d.level_lama === undefined ? '-' : d.level_lama) + ' ke ' + d.level_baru];
    }
    return [AKSI[r.aksi] || r.aksi, ''];
  }

  api.get('/api/audit?limit=200').then(function (a) {
    status.className = 'notice ' + (a.rantai_valid ? '' : 'notice--warn');
    status.textContent = a.rantai_valid
      ? 'Rantai catatan utuh (' + a.jumlah + ' entri terverifikasi).'
      : 'PERINGATAN: rantai catatan tidak utuh, mulai dari entri nomor ' + a.baris_rusak + '. Catatan mungkin telah diubah.';
    if (a.baris.length === 0) {
      body.replaceChildren(el('tr', null, el('td', { colspan: 6, text: 'Belum ada catatan.' })));
      return;
    }
    body.replaceChildren.apply(body, a.baris.map(function (r) {
      var rs = ringkas(r);
      return el('tr', null,
        el('td', { text: ui.fmtWib(ui.tgl(r.waktu)) }),
        el('td', { text: r.aktor }),
        el('td', null, el('strong', { text: r.objek || '-' })),
        el('td', { text: r.versi || '-' }),
        el('td', { text: rs[0] }),
        el('td', { text: rs[1] })
      );
    }));
  }).catch(function (e) {
    status.className = 'notice notice--warn';
    status.textContent = 'Rekam jejak tidak dapat dimuat: ' + e.message;
  });
})();
