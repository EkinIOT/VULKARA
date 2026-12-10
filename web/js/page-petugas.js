/* Antrean tinjau petugas. Perubahan hanya disimpan di memori halaman (kerangka, belum ada backend). */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var D = window.VULKARA_DATA;
  var el = ui.el;

  var items = D.objek;
  var filter = 'semua';
  var elTiles = document.getElementById('ringkasan');
  var elBody = document.getElementById('isi-antrean');
  var elPanel = document.getElementById('panel');
  var elStatus = document.getElementById('status-simpan');
  var filterBtns = document.querySelectorAll('[data-filter]');

  function countDusun(node, status) {
    var n = node.tipe === 'Dusun' && node.status === status ? 1 : 0;
    node.anak.forEach(function (c) { n += countDusun(c, status); });
    return n;
  }
  function gunungName(id) {
    var g = D.gunung.find(function (x) { return x.id === id; });
    return g ? g.nama : id;
  }

  function tile(value, label, alert) {
    return el('div', { class: 'stat' + (alert ? ' stat--alert' : '') },
      el('div', { class: 'stat__value', text: String(value) }),
      el('div', { class: 'stat__label', text: label })
    );
  }

  function renderTiles() {
    var perlu = items.filter(function (o) { return o.status === 'perlu_ditinjau'; }).length;
    var belum = countDusun(D.rantai, 'belum_dibuka');
    elTiles.replaceChildren(
      tile(perlu, 'Objek perlu ditinjau', perlu > 0),
      tile(items.length - perlu, 'Objek sudah diputuskan', false),
      tile(belum, 'Dusun belum terkonfirmasi', belum > 0),
      tile(ui.ageText(Date.now() - D.fetchedAt.getTime()), 'Data MAGMA terakhir diambil', false)
    );
  }

  function renderTable() {
    var rows = items.filter(function (o) { return filter === 'semua' || o.status === filter; });
    if (rows.length === 0) {
      elBody.replaceChildren(el('tr', null, el('td', { colspan: 6, text: 'Tidak ada objek pada filter ini.' })));
      return;
    }
    elBody.replaceChildren.apply(elBody, rows.map(function (o) {
      var needs = o.status === 'perlu_ditinjau';
      return el('tr', null,
        el('td', null, el('strong', { text: o.nama })),
        el('td', { text: o.jenis }),
        el('td', { text: gunungName(o.gunung) }),
        el('td', { text: o.versiLama + ' → ' + o.versiBaru }),
        el('td', null, needs ? ui.chip('Perlu ditinjau', 'review') : ui.chip('Sudah diputuskan', 'done')),
        el('td', null, el('button', {
          type: 'button', class: 'btn btn--ghost btn--small',
          'aria-label': (needs ? 'Tinjau ' : 'Lihat ') + o.nama,
          text: needs ? 'Tinjau' : 'Lihat',
          onclick: function () { openPanel(o.id); }
        }))
      );
    }));
  }

  function diffBlock(v) {
    if (!v) {
      return el('div', { class: 'notice' }, el('p', { text: 'Belum ada perbandingan versi untuk gunung ini (data contoh).' }));
    }
    function col(title, keep) {
      var parts = v.token.filter(function (t) { return t.k === 'same' || t.k === keep; }).map(function (t) {
        return t.k === 'same' ? document.createTextNode(t.t) : el(t.k, { text: t.t });
      });
      return el('div', { class: 'diff__col' }, el('h4', { text: title }), el('p', { class: 'diff__text' }, parts));
    }
    return el('div', null,
      el('div', { class: 'diff' }, col('Versi lama (' + v.lama + ')', 'del'), col('Versi baru (' + v.baru + ')', 'ins')),
      el('p', { class: 'hint', text: 'Teks rekomendasi PVMBG ditampilkan apa adanya. Sorotan hanya menandai bagian yang berubah.' })
    );
  }

  function decisionSummary(o) {
    var t = D.tindakan.find(function (x) { return x.id === o.keputusan.tindakan; });
    return el('dl', { class: 'meta' },
      el('div', null, el('dt', { text: 'Tindakan' }), el('dd', { text: t ? t.text : o.keputusan.tindakan })),
      el('div', null, el('dt', { text: 'Catatan' }), el('dd', { text: o.keputusan.catatan })),
      el('div', null, el('dt', { text: 'Waktu' }), el('dd', { text: ui.fmtWib(o.keputusan.waktu) }))
    );
  }

  function decisionForm(o) {
    var err = el('p', { id: 'err-form', class: 'error', role: 'alert' });
    var form = el('form', { novalidate: true, class: 'section' },
      el('fieldset', null,
        el('legend', { text: 'Tindakan' }),
        D.tindakan.map(function (t) {
          return el('div', { class: 'radio' },
            el('input', { type: 'radio', name: 'tindakan', id: 't-' + t.id, value: t.id }),
            el('label', { for: 't-' + t.id, text: t.text })
          );
        })
      ),
      el('div', { class: 'field' },
        el('label', { for: 'catatan', text: 'Catatan (wajib)' }),
        el('textarea', { id: 'catatan', name: 'catatan', rows: 3, required: true, 'aria-describedby': 'err-form' }),
        el('p', { class: 'hint', text: 'Tulis dasar keputusan, misalnya alasan sebuah objek dinyatakan tidak terdampak.' })
      ),
      err,
      el('button', { type: 'submit', class: 'btn btn--primary', text: 'Simpan keputusan' })
    );
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var tindakan = form.elements['tindakan'].value;
      var catatan = form.elements['catatan'].value.trim();
      if (!tindakan || !catatan) {
        err.textContent = 'Pilih tindakan dan isi catatan.';
        return;
      }
      save(o, tindakan, catatan);
    });
    return form;
  }

  function save(o, tindakan, catatan) {
    var t = D.tindakan.find(function (x) { return x.id === tindakan; });
    o.status = 'diputuskan';
    o.keputusan = { tindakan: tindakan, catatan: catatan, waktu: new Date() };
    D.audit.unshift({
      waktu: o.keputusan.waktu, pelaku: 'Petugas Contoh', objek: o.nama,
      versi: o.versiBaru, tindakan: t.text, catatan: catatan
    });
    renderTiles();
    renderTable();
    openPanel(o.id);
    elStatus.textContent = 'Keputusan untuk ' + o.nama + ' dicatat di halaman ini. Kerangka belum tersambung ke server, jadi data hilang saat halaman dimuat ulang.';
    elStatus.classList.remove('hidden');
  }

  function openPanel(id) {
    var o = items.find(function (x) { return x.id === id; });
    var g = D.gunung.find(function (x) { return x.id === o.gunung; });
    var done = o.status === 'diputuskan';
    elPanel.replaceChildren(
      el('div', { class: 'panel__head' },
        el('div', null,
          el('h2', { id: 'judul-panel', text: (done ? 'Keputusan: ' : 'Tinjau: ') + o.nama }),
          el('p', { class: 'muted', text: o.jenis + ', ' + g.nama + ', versi ' + o.versiLama + ' ke ' + o.versiBaru })
        ),
        el('button', { type: 'button', class: 'btn btn--ghost btn--small', text: 'Tutup', onclick: closePanel })
      ),
      diffBlock(D.versi[o.gunung]),
      done ? decisionSummary(o) : decisionForm(o)
    );
    elPanel.classList.remove('hidden');
    elPanel.setAttribute('tabindex', '-1');
    elPanel.focus();
  }

  function closePanel() {
    elPanel.classList.add('hidden');
    elPanel.replaceChildren();
  }

  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      filter = btn.dataset.filter;
      filterBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
      renderTable();
    });
  });

  renderTiles();
  renderTable();
})();
