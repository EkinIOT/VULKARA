/* Antrean tinjau petugas, tersambung ke API. Teks dari server dimasukkan lewat textContent saja. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var api = window.VULKARA_API;
  var el = ui.el;

  var items = [];
  var ringkasan = null;
  var tindakanList = [];
  var peran = null;
  var filter = 'semua';
  var elTiles = document.getElementById('ringkasan');
  var elBody = document.getElementById('isi-antrean');
  var elPanel = document.getElementById('panel');
  var elStatus = document.getElementById('status-simpan');
  var filterBtns = document.querySelectorAll('[data-filter]');

  function tile(value, label, alert) {
    return el('div', { class: 'stat' + (alert ? ' stat--alert' : '') },
      el('div', { class: 'stat__value', text: String(value) }),
      el('div', { class: 'stat__label', text: label })
    );
  }

  function versiText(o) {
    if (!o.versi_baru) return 'belum ada data';
    return (o.versi_lama ? o.versi_lama.label + ' → ' : '') + o.versi_baru.label;
  }

  function renderTiles() {
    if (!ringkasan) return;
    var cek = ui.tgl(ringkasan.dicek_terakhir);
    elTiles.replaceChildren(
      tile(ringkasan.perlu_ditinjau, 'Objek perlu ditinjau', ringkasan.perlu_ditinjau > 0),
      tile(ringkasan.sudah_diputuskan, 'Objek sudah diputuskan', false),
      tile(ringkasan.total, 'Objek terdaftar', false),
      tile(cek ? ui.ageText(Date.now() - cek.getTime()) : 'belum ada', 'Data MAGMA terakhir dicek', false)
    );
  }

  function statusChip(o) {
    if (o.status === 'perlu_ditinjau') return ui.chip('Perlu ditinjau', 'review');
    if (o.status === 'sudah_diputuskan') return ui.chip('Sudah diputuskan', 'done');
    return ui.chip('Belum ada data', 'warn');
  }

  function renderTable() {
    var rows = items.filter(function (o) { return filter === 'semua' || o.status === filter; });
    if (rows.length === 0) {
      var teks = items.length === 0
        ? 'Belum ada objek terdaftar. Supervisor dapat mendaftarkan jalur, desa, atau titik kumpul di bagian Pengelolaan.'
        : 'Tidak ada objek pada filter ini.';
      elBody.replaceChildren(el('tr', null, el('td', { colspan: 6, text: teks })));
      return;
    }
    elBody.replaceChildren.apply(elBody, rows.map(function (o) {
      var needs = o.status === 'perlu_ditinjau';
      return el('tr', null,
        el('td', null, el('strong', { text: o.nama })),
        el('td', { text: o.jenis_teks }),
        el('td', { text: o.gunung.nama }),
        el('td', { text: versiText(o) }),
        el('td', null, statusChip(o)),
        el('td', null, o.versi_baru && el('button', {
          type: 'button', class: 'btn btn--ghost btn--small',
          'aria-label': (needs ? 'Tinjau ' : 'Lihat ') + o.nama,
          text: needs ? 'Tinjau' : 'Lihat',
          onclick: function () { openPanel(o.id); }
        }))
      );
    }));
  }

  function muat() {
    return api.get('/api/antrean').then(function (a) {
      items = a.objek;
      ringkasan = a.ringkasan;
      renderTiles();
      renderTable();
    }).catch(function (e) {
      elBody.replaceChildren(el('tr', null, el('td', { colspan: 6, text: 'Antrean tidak dapat dimuat: ' + e.message })));
    });
  }

  function diffBlock(d) {
    function col(title, keep) {
      var parts = d.token.filter(function (t) { return t.k === 'same' || t.k === keep; }).map(function (t) {
        return t.k === 'same' ? document.createTextNode(t.t) : el(t.k, { text: t.t });
      });
      return el('div', { class: 'diff__col' }, el('h4', { text: title }), el('p', { class: 'diff__text' }, parts));
    }
    if (!d.lama) {
      return el('div', null,
        el('div', { class: 'diff' }, col('Versi pertama (' + d.baru.label + ')', 'ins')),
        el('p', { class: 'hint', text: 'Ini versi pertama yang tercatat, jadi belum ada pembanding.' })
      );
    }
    var naik = d.baru.level !== d.lama.level;
    return el('div', null,
      naik && el('p', null, el('strong', { text: 'Status berubah: ' }), d.lama.level_nama + ' (Level ' + d.lama.level + ') ke ' + d.baru.level_nama + ' (Level ' + d.baru.level + ')'),
      el('div', { class: 'diff' }, col('Versi lama (' + d.lama.label + ')', 'del'), col('Versi baru (' + d.baru.label + ')', 'ins')),
      el('p', { class: 'hint', text: 'Teks rekomendasi PVMBG ditampilkan apa adanya. Sorotan hanya menandai bagian yang berbeda, bukan penilaian dampak.' })
    );
  }

  function decisionSummary(k) {
    return el('dl', { class: 'meta' },
      el('div', null, el('dt', { text: 'Tindakan' }), el('dd', { text: k.tindakan_teks })),
      el('div', null, el('dt', { text: 'Catatan' }), el('dd', { text: k.catatan })),
      el('div', null, el('dt', { text: 'Oleh' }), el('dd', { text: k.oleh })),
      el('div', null, el('dt', { text: 'Waktu' }), el('dd', { text: ui.fmtWib(ui.tgl(k.waktu)) })),
      el('div', null, el('dt', { text: 'Di halaman publik' }), el('dd', { text: k.tampil_publik ? 'Ya' : 'Tidak' }))
    );
  }

  function decisionForm(o, ulang) {
    var err = el('p', { id: 'err-form', class: 'error', role: 'alert' });
    var tombol = el('button', { type: 'submit', class: 'btn btn--primary', text: 'Simpan keputusan' });
    var form = el('form', { novalidate: true, class: 'section' },
      ulang && el('h3', { text: 'Catat keputusan baru' }),
      ulang && el('p', { class: 'hint', text: 'Menggantikan keputusan di atas. Riwayat keputusan lama tetap ada di rekam jejak.' }),
      el('fieldset', null,
        el('legend', { text: 'Tindakan' }),
        tindakanList.map(function (t) {
          return el('div', { class: 'radio' },
            el('input', { type: 'radio', name: 'tindakan', id: 't-' + t.id, value: t.id }),
            el('label', { for: 't-' + t.id, text: t.text })
          );
        })
      ),
      el('div', { class: 'field' },
        el('label', { for: 'catatan', text: 'Catatan (wajib)' }),
        el('textarea', { id: 'catatan', name: 'catatan', rows: 3, maxlength: 2000, required: true, 'aria-describedby': 'err-form' }),
        el('p', { class: 'hint', text: 'Tulis dasar keputusan, misalnya alasan sebuah objek dinyatakan tidak terdampak.' })
      ),
      peran === 'supervisor' && el('div', { class: 'radio' },
        el('input', { type: 'checkbox', name: 'publik', id: 'publik' }),
        el('label', { for: 'publik', text: 'Tampilkan tindakan ini di halaman publik (tanpa catatan)' })
      ),
      err,
      tombol
    );
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var tindakan = form.elements['tindakan'].value;
      var catatan = form.elements['catatan'].value.trim();
      if (!tindakan || !catatan) {
        err.textContent = 'Pilih tindakan dan isi catatan.';
        return;
      }
      err.textContent = '';
      tombol.disabled = true;
      var pub = form.elements['publik'] ? form.elements['publik'].checked : false;
      api.post('/api/objek/' + o.id + '/keputusan', { tindakan: tindakan, catatan: catatan, tampil_publik: pub })
        .then(function () {
          elStatus.textContent = 'Keputusan untuk ' + o.nama + ' tersimpan dan dicatat di rekam jejak.';
          elStatus.classList.remove('hidden');
          return muat().then(function () { openPanel(o.id); });
        })
        .catch(function (e2) { err.textContent = e2.message; tombol.disabled = false; });
    });
    return form;
  }

  function openPanel(id) {
    var o = items.find(function (x) { return x.id === id; });
    if (!o) return;
    api.get('/api/objek/' + id + '/diff').then(function (d) {
      var done = !!d.keputusan;
      var isi = [
        el('div', { class: 'panel__head' },
          el('div', null,
            el('h2', { id: 'judul-panel', text: (done ? 'Keputusan: ' : 'Tinjau: ') + o.nama }),
            el('p', { class: 'muted', text: o.jenis_teks + ', ' + o.gunung.nama + ', versi ' + versiText(o) })
          ),
          el('button', { type: 'button', class: 'btn btn--ghost btn--small', text: 'Tutup', onclick: closePanel })
        ),
        diffBlock(d),
        done && decisionSummary(d.keputusan),
        decisionForm(o, done)
      ];
      elPanel.replaceChildren.apply(elPanel, isi.filter(Boolean));
      elPanel.classList.remove('hidden');
      elPanel.setAttribute('tabindex', '-1');
      elPanel.focus();
    }).catch(function (e) {
      elStatus.textContent = 'Tidak dapat memuat perbandingan: ' + e.message;
      elStatus.classList.remove('hidden');
    });
  }

  function closePanel() {
    elPanel.classList.add('hidden');
    elPanel.replaceChildren();
  }

  function siapkanAdmin() {
    var admin = document.getElementById('admin');
    admin.classList.remove('hidden');
    var selGunung = document.getElementById('objek-gunung');
    api.get('/api/gunung').then(function (gs) {
      selGunung.replaceChildren.apply(selGunung, gs.map(function (g) { return el('option', { value: g.id, text: g.nama }); }));
    });
    var form = document.getElementById('form-objek');
    var err = document.getElementById('err-objek');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var nama = form.elements['nama'].value.trim();
      if (nama.length < 2 || !selGunung.value) { err.textContent = 'Isi nama objek (minimal 2 huruf) dan pilih gunung.'; return; }
      err.textContent = '';
      api.post('/api/objek', { nama: nama, jenis: form.elements['jenis'].value, gunung_id: Number(selGunung.value) })
        .then(function () { form.reset(); return muat(); })
        .catch(function (e2) { err.textContent = e2.message; });
    });

    function tampilSimulasi(mode) {
      if (mode !== 'mock') return;
      var blok = document.getElementById('blok-simulasi');
      blok.classList.remove('hidden');
      var info = document.getElementById('info-maju');
      document.getElementById('btn-maju').addEventListener('click', function () {
        info.textContent = '';
        api.post('/api/dev/maju').then(function (r) {
          info.textContent = r.versi_baru.length ? 'Versi baru untuk: ' + r.versi_baru.join(', ') + '.' : 'Tidak ada perubahan.';
          return muat();
        }).catch(function (e3) { info.textContent = e3.message; });
      });
    }
    if (document.body.dataset.mode) tampilSimulasi(document.body.dataset.mode);
    else document.addEventListener('vulkara:meta', function (ev) { tampilSimulasi(ev.detail.mode); });
  }

  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      filter = btn.dataset.filter;
      filterBtns.forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
      renderTable();
    });
  });

  api.get('/api/me').then(function (me) {
    peran = me.peran;
    if (peran === 'supervisor') siapkanAdmin();
    return api.get('/api/tindakan');
  }).then(function (t) {
    tindakanList = t;
    return muat();
  }).catch(function () { /* 401 dialihkan oleh api.js */ });
})();
