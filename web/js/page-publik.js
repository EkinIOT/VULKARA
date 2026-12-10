/* Halaman publik: daftar gunung dengan teks rekomendasi apa adanya, dibaca dari cache server. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var api = window.VULKARA_API;
  var el = ui.el;
  var list = document.getElementById('daftar-gunung');
  var search = document.getElementById('cari');
  var empty = document.getElementById('kosong');
  var galat = document.getElementById('galat-muat');
  var data = [];

  function row(label, value) {
    return el('div', null, el('dt', { text: label }), el('dd', { text: value }));
  }

  function card(g) {
    var diambil = ui.tgl(g.diambil_pada);
    var dicek = ui.tgl(g.dicek_pada);
    var umur = Date.now() - dicek.getTime();
    var pub = ui.tgl(g.dipublikasikan_pada);

    return el('article', { class: 'card', 'aria-labelledby': 'h-' + g.id },
      el('div', { class: 'card__head' },
        el('div', null,
          el('h2', { id: 'h-' + g.id, text: g.nama }),
          el('div', { class: 'muted', text: g.wilayah })
        ),
        ui.levelBadge(g.level, g.level_nama)
      ),
      g.usang && el('div', { class: 'notice notice--warn', role: 'note' },
        el('p', { text: 'Data terakhir dicek ' + ui.ageText(umur) + '. Data ini mungkin bukan yang terbaru dan tidak boleh dibaca sebagai kondisi saat ini.' })
      ),
      el('p', { class: 'quote-label', text: 'Rekomendasi PVMBG (teks asli)' }),
      el('blockquote', { class: 'quote', text: g.rekomendasi }),
      el('dl', { class: 'meta' },
        row('Versi', g.versi),
        row('Dipublikasikan', pub ? ui.fmtWib(pub) : 'tidak tersedia'),
        row('Diambil', ui.fmtWib(diambil)),
        row('Terakhir dicek', ui.fmtWib(dicek) + ' (' + ui.ageText(umur) + ')')
      ),
      g.keputusan_publik.length > 0 && el('div', { class: 'section' },
        el('h3', { text: 'Keputusan pengelola atau BPBD' }),
        el('p', { class: 'muted', text: 'Bukan informasi PVMBG. Dicatat oleh petugas berwenang.' }),
        el('ul', null, g.keputusan_publik.map(function (k) {
          return el('li', { text: k.objek + ': ' + k.tindakan + ' (berdasarkan versi ' + k.versi + ', ' + ui.fmtWib(ui.tgl(k.waktu)) + ')' });
        }))
      )
    );
  }

  function render() {
    var q = search.value.trim().toLowerCase();
    var shown = data.filter(function (g) {
      return !q || (g.nama + ' ' + g.wilayah).toLowerCase().indexOf(q) !== -1;
    });
    list.replaceChildren.apply(list, shown.map(card));
    empty.classList.toggle('hidden', shown.length > 0 || data.length === 0);
  }

  function muat() {
    api.get('/api/publik/gunung').then(function (d) {
      data = d;
      galat.classList.add('hidden');
      if (d.length === 0) {
        empty.textContent = 'Belum ada data. Data akan muncul setelah penarikan pertama dari MAGMA berhasil.';
        empty.classList.remove('hidden');
      } else {
        empty.textContent = 'Tidak ada gunung yang cocok dengan pencarian.';
      }
      render();
    }).catch(function (e) {
      galat.textContent = 'Data tidak dapat dimuat: ' + e.message + ' Tampilan di bawah (jika ada) bisa sudah usang.';
      galat.classList.remove('hidden');
    });
  }

  search.addEventListener('input', render);
  muat();
  setInterval(muat, 60000);
})();
