/* Halaman publik: daftar gunung api. */
'use strict';

(function () {
  var daftar = $('#daftar-gunung');
  var kaki = $('#atribusi-kaki');

  function kartu(g) {
    var a = el('a', { class: 'kartu kartu-gunung lv-' + (g.level || 'x') + (g.kedaluwarsa ? ' kartu-kedaluwarsa' : ''), href: 'gunung.html?kode=' + encodeURIComponent(g.kode) }, [
      el('div', { class: 'kartu-kepala' }, [
        el('h2', { class: 'kartu-judul', text: g.nama }),
        levelBadge(g.level, g.level_label)
      ]),
      el('p', { class: 'wilayah', text: g.wilayah || '' }),
      el('dl', { class: 'waktu-daftar' }, [
        el('dt', { text: 'Dipublikasikan' }), el('dd', null, elWaktu(g.published_at)),
        el('dt', { text: 'Diperbarui' }), el('dd', null, elWaktu(g.diperbarui_at))
      ]),
      g.kedaluwarsa ? peringatanKedaluwarsa(g.diperbarui_at, true) : null,
      el('span', { class: 'kartu-aksi', text: 'Lihat rekomendasi dan keputusan →' })
    ]);
    return el('li', null, a);
  }

  function muat() {
    kosongkan(daftar).appendChild(memuat());
    api('/api/publik/gunung').then(function (res) {
      renderSimulasiBanner(res.meta);
      kosongkan(daftar);
      var items = res.items || [];
      if (!items.length) {
        daftar.appendChild(el('p', { class: 'kosong', text: 'Belum ada data gunung api.' }));
      } else {
        daftar.appendChild(el('ul', { class: 'grid-gunung' }, items.map(kartu)));
      }
      kosongkan(kaki);
      renderAtribusi(kaki, res.meta);
    }, function (err) {
      kosongkan(daftar).appendChild(kotakGalat(err, muat));
      kosongkan(kaki);
      renderAtribusi(kaki, null);
    });
  }

  muat();
})();
