/* Halaman masuk petugas. */
'use strict';

(function () {
  var form = $('#form-masuk');
  var noHp = $('#no_hp');
  var pin = $('#pin');
  var kotak = $('#pesan-masuk');
  var tombol = form.querySelector('button[type="submit"]');

  // Hanya izinkan kembali ke halaman staf di situs ini (cegah open redirect).
  function tujuan() {
    var l = paramUrl('lanjut');
    if (l && /^(petugas|tinjau|objek|audit)\.html(\?[A-Za-z0-9_=&%-]*)?$/.test(l)) return l;
    return 'petugas.html';
  }

  // Bila sesi masih aktif, langsung ke dasbor.
  api('/api/auth/saya').then(function () { ke(tujuan()); }, function () { /* belum masuk */ });

  // Ketahui mode data untuk banner SIMULASI.
  api('/api/publik/gunung').then(function (res) { renderSimulasiBanner(res.meta); }, function () {});

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var hp = noHp.value.replace(/[\s-]/g, '');
    var p = pin.value.trim();
    if (!hp) { pesan(kotak, 'Isi nomor HP.', 'galat'); noHp.focus(); return; }
    if (!/^\+?[0-9]{8,15}$/.test(hp)) { pesan(kotak, 'Nomor HP hanya boleh berisi angka (8–15 digit).', 'galat'); noHp.focus(); return; }
    if (!p) { pesan(kotak, 'Isi PIN.', 'galat'); pin.focus(); return; }
    if (!/^[0-9]+$/.test(p)) { pesan(kotak, 'PIN hanya berisi angka.', 'galat'); pin.focus(); return; }

    tombol.disabled = true;
    pesan(kotak, 'Memeriksa…', 'info');
    api('/api/auth/masuk', { method: 'POST', body: { no_hp: hp, pin: p } }).then(function () {
      pesan(kotak, 'Berhasil masuk. Mengalihkan…', 'ok');
      ke(tujuan());
    }, function (err) {
      tombol.disabled = false;
      pin.value = '';
      var t;
      if (err.status === 401) t = 'Nomor HP atau PIN salah.';
      else if (err.status === 429) t = 'Terlalu banyak percobaan gagal. Untuk melindungi akun, tunggu 15 menit lalu coba lagi.';
      else t = err.detail;
      pesan(kotak, t, 'galat');
      pin.focus();
    });
  });
})();
