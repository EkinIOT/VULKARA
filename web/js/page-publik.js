/* Halaman publik: daftar gunung dengan teks rekomendasi apa adanya. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var D = window.VULKARA_DATA;
  var el = ui.el;
  var list = document.getElementById('daftar-gunung');
  var search = document.getElementById('cari');
  var empty = document.getElementById('kosong');

  function row(label, value) {
    return el('div', null, el('dt', { text: label }), el('dd', { text: value }));
  }

  function card(g) {
    var age = Date.now() - g.fetchedAt.getTime();
    var stale = age > D.maxAgeMs;
    var keputusan = D.keputusanPublik[g.id] || [];

    return el('article', { class: 'card', 'aria-labelledby': 'h-' + g.id },
      el('div', { class: 'card__head' },
        el('div', null,
          el('h2', { id: 'h-' + g.id, text: g.nama }),
          el('div', { class: 'muted', text: g.wilayah })
        ),
        ui.levelBadge(g.level, g.levelNama)
      ),
      stale && el('div', { class: 'notice notice--warn', role: 'note' },
        el('p', { text: 'Data terakhir diperbarui ' + ui.ageText(age) + '. Data ini mungkin bukan yang terbaru dan tidak boleh dibaca sebagai kondisi saat ini.' })
      ),
      el('p', { class: 'quote-label', text: 'Rekomendasi PVMBG (teks asli)' }),
      el('blockquote', { class: 'quote', text: g.rekomendasi }),
      el('dl', { class: 'meta' },
        row('Versi', g.versi),
        row('Dipublikasikan', ui.fmtWib(g.publishedAt)),
        row('Diambil', ui.fmtWib(g.fetchedAt)),
        row('Usia data', ui.ageText(age))
      ),
      keputusan.length > 0 && el('div', { class: 'section' },
        el('h3', { text: 'Keputusan pengelola atau BPBD' }),
        el('p', { class: 'muted', text: 'Bukan informasi PVMBG. Dicatat oleh petugas berwenang.' }),
        el('ul', null, keputusan.map(function (k) {
          return el('li', null,
            k.objek + ': ' + k.tindakan + ' (berdasarkan versi ' + k.versi + ', ' + ui.fmtWib(k.waktu) + ') ',
            k.versi !== g.versi && ui.chip('Versi terbaru sedang ditinjau', 'review')
          );
        }))
      )
    );
  }

  function render() {
    var q = search.value.trim().toLowerCase();
    var shown = D.gunung.filter(function (g) {
      return !q || (g.nama + ' ' + g.wilayah).toLowerCase().indexOf(q) !== -1;
    });
    list.replaceChildren.apply(list, shown.map(card));
    empty.classList.toggle('hidden', shown.length > 0);
  }

  search.addEventListener('input', render);
  render();
})();
