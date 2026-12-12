/* Rekam jejak (audit log) berantai HMAC — khusus supervisor. */
'use strict';

(function () {
  var konten = $('#konten');

  var LABEL_AKSI = {
    keputusan_dibuat: 'Keputusan dibuat',
    keputusan_publik_diatur: 'Tampilan publik diubah',
    objek_didaftarkan: 'Objek didaftarkan',
    simulasi_langkah: 'Langkah simulasi',
    pengguna_dibuat: 'Pengguna dibuat',
    pengguna_dinonaktifkan: 'Pengguna dinonaktifkan',
    versi_baru: 'Versi rekomendasi baru',
    masuk: 'Masuk',
    keluar: 'Keluar',
    masuk_gagal: 'Gagal masuk'
  };

  function lencanaVerifikasi(v) {
    v = v || {};
    if (v.utuh) {
      return el('div', { class: 'verifikasi verifikasi-utuh', role: 'status' }, [
        el('span', { class: 'verifikasi-ikon', 'aria-hidden': 'true', text: '✓' }),
        el('span', null, [el('strong', { text: 'Rantai utuh: ' }), (v.jumlah_baris || 0) + ' baris terverifikasi'])
      ]);
    }
    return el('div', { class: 'verifikasi verifikasi-rusak', role: 'alert' }, [
      el('span', { class: 'verifikasi-ikon', 'aria-hidden': 'true', text: '✕' }),
      el('span', null, [
        el('strong', { text: 'RANTAI RUSAK di baris #' + (v.baris_rusak !== null && v.baris_rusak !== undefined ? v.baris_rusak : '?') }),
        el('span', { class: 'verifikasi-sub', text: ' Baris ini tidak cocok dengan rantai HMAC, kemungkinan telah diubah atau dihapus di luar aplikasi. Laporkan ke pengelola sistem.' })
      ])
    ]);
  }

  function pendek(h) {
    if (!h) return '—';
    return h.length > 12 ? h.slice(0, 12) + '…' : h;
  }

  function tampil(res) {
    kosongkan(konten);
    var v = res.verifikasi || {};
    konten.appendChild(lencanaVerifikasi(v));
    var items = res.items || [];
    if (!items.length) {
      konten.appendChild(el('p', { class: 'kosong', text: 'Rekam jejak masih kosong.' }));
      return;
    }
    konten.appendChild(el('p', { class: 'ringkas', text: 'Menampilkan ' + items.length + ' baris terbaru.' }));
    var rusak = v.utuh ? null : v.baris_rusak;
    var tbody = el('tbody', null, items.map(function (r) {
      var buruk = rusak !== null && rusak !== undefined && r.id === rusak;
      return el('tr', { class: buruk ? 'baris-rusak' : null }, [
        el('td', { 'data-label': 'Baris', class: 'mono', text: '#' + r.id }),
        el('td', { 'data-label': 'Waktu' }, elWaktu(r.waktu, true)),
        el('td', { 'data-label': 'Pelaku', text: r.aktor || '—' }),
        el('td', { 'data-label': 'Aksi', text: LABEL_AKSI[r.aksi] || r.aksi || '—' }),
        el('td', { 'data-label': 'Entitas', text: (r.entitas || '—') + (r.entitas_id !== null && r.entitas_id !== undefined ? ' #' + r.entitas_id : '') }),
        el('td', { 'data-label': 'HMAC', class: 'mono', title: r.hmac || '', text: pendek(r.hmac) })
      ]);
    }));
    konten.appendChild(el('div', { class: 'tabel-gulir' }, el('table', { class: 'tabel tabel-responsif' }, [
      el('caption', { class: 'sr-only', text: 'Baris rekam jejak, terbaru lebih dulu' }),
      el('thead', null, el('tr', null, [
        el('th', { scope: 'col', text: 'Baris' }),
        el('th', { scope: 'col', text: 'Waktu' }),
        el('th', { scope: 'col', text: 'Pelaku' }),
        el('th', { scope: 'col', text: 'Aksi' }),
        el('th', { scope: 'col', text: 'Entitas' }),
        el('th', { scope: 'col', text: 'HMAC' })
      ])),
      tbody
    ])));
  }

  function muat() {
    kosongkan(konten).appendChild(memuat());
    api('/api/petugas/audit?limit=100').then(tampil, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      if (err.status === 403) {
        kosongkan(konten).appendChild(el('p', { class: 'galat', role: 'alert', text: 'Hanya supervisor.' }));
        return;
      }
      kosongkan(konten).appendChild(kotakGalat(err, muat));
    });
    // Banner SIMULASI: rekam jejak tidak membawa meta, gunakan status penarik.
    api('/api/petugas/penarik').then(function (p) { renderSimulasiBanner({ mode_data: p.mode_data }); }, function () {});
  }

  requireLogin().then(muat, function (err) {
    kosongkan(konten).appendChild(kotakGalat(err, function () { location.reload(); }));
  });
})();
