/* Tinjau satu objek: bandingkan rekomendasi, ambil keputusan, lihat riwayat. */
'use strict';

(function () {
  var konten = $('#konten');
  var id = paramUrl('objek');
  var pengguna = null;

  // Wadah status yang bertahan saat konten dimuat ulang.
  var statusGlobal = el('p', { id: 'status-global', class: 'pesan', role: 'status', 'aria-live': 'polite', tabindex: '-1', hidden: true });
  konten.parentNode.insertBefore(statusGlobal, konten);

  function sr(teks) { return el('span', { class: 'sr-only', text: teks }); }

  /* ----- Perbandingan versi ----- */
  function kolomVersi(judul, v, kelas) {
    if (!v) {
      return el('div', { class: 'kolom-versi ' + kelas }, [
        el('h3', { text: judul }),
        el('p', { class: 'kosong', text: 'Belum ada versi pembanding. Ini versi pertama yang tercatat untuk gunung ini.' })
      ]);
    }
    return el('div', { class: 'kolom-versi ' + kelas }, [
      el('h3', { text: judul + ' — versi #' + v.nomor }),
      el('p', null, levelBadge(v.level, v.level_label)),
      el('p', { class: 'kecil' }, ['Dipublikasikan ', elWaktu(v.published_at)]),
      v.diperbarui_at ? el('p', { class: 'kecil' }, ['Diperbarui ', elWaktu(v.diperbarui_at)]) : null,
      el('div', { class: 'teks-rekomendasi', text: v.teks_rekomendasi || '' })
    ]);
  }

  function renderDiff(ops) {
    var box = el('div', { class: 'diff teks-rekomendasi' });
    var prev = '';
    var berubah = false;
    (ops || []).forEach(function (op) {
      var t = op.teks || '';
      // Sisipkan spasi antar-token bila server tidak menyertakannya.
      if (prev && !/\s$/.test(prev) && !/^\s/.test(t)) box.appendChild(document.createTextNode(' '));
      if (op.op === 'hapus') {
        berubah = true;
        box.appendChild(el('del', null, [sr('[dihapus: '), t, sr(']')]));
      } else if (op.op === 'tambah') {
        berubah = true;
        box.appendChild(el('ins', null, [sr('[ditambahkan: '), t, sr(']')]));
      } else {
        box.appendChild(document.createTextNode(t));
      }
      prev = t;
    });
    return { node: box, berubah: berubah };
  }

  function bagianPerbandingan(res) {
    var baru = res.versi_terbaru, lama = res.versi_pembanding;
    var sec = el('section', { class: 'bagian', 'aria-labelledby': 'judul-banding' }, [
      el('h2', { id: 'judul-banding', text: 'Perubahan rekomendasi PVMBG' })
    ]);
    if (lama && baru && lama.level_label !== baru.level_label) {
      sec.appendChild(el('p', { class: 'perubahan-level' }, [
        el('strong', { text: 'Status berubah: ' }), levelBadge(lama.level, lama.level_label),
        el('span', { class: 'panah', text: ' → ' }), levelBadge(baru.level, baru.level_label)
      ]));
    }
    sec.appendChild(el('div', { class: 'banding' }, [
      kolomVersi('Sebelumnya', lama, 'kolom-lama'),
      kolomVersi('Terbaru', baru, 'kolom-baru')
    ]));

    var d = renderDiff(res.diff);
    sec.appendChild(el('div', { class: 'kartu blok-diff' }, [
      el('h3', { text: 'Kata yang berubah' }),
      el('p', { class: 'catatan-diff', text: 'Perbandingan hanya menandai kata yang berubah, tidak menafsirkan isi.' }),
      el('p', { class: 'legenda' }, [
        'Keterangan: ', el('del', { text: 'kata dihapus' }), ' ', el('ins', { text: 'kata ditambahkan' })
      ]),
      lama && !d.berubah ? el('p', { class: 'kosong', text: 'Teks rekomendasi tidak berubah kata per kata.' }) : null,
      d.node
    ]));
    return sec;
  }

  /* ----- Formulir keputusan ----- */
  function formKeputusan(res) {
    var v = res.versi_terbaru;
    var form = el('form', { class: 'kartu formulir form-keputusan', novalidate: true });
    var fs = el('fieldset', null, [
      el('legend', { text: 'Tindakan untuk objek ini' })
    ]);
    (res.pilihan_tindakan || []).forEach(function (p, i) {
      var rid = 'tindakan-' + p.kode;
      fs.appendChild(el('div', { class: 'pilihan' }, [
        el('input', { type: 'radio', name: 'tindakan', id: rid, value: p.kode, required: i === 0 }),
        el('label', { for: rid, text: p.label })
      ]));
    });
    var ta = el('textarea', { id: 'catatan', name: 'catatan', rows: '4', minlength: '3', maxlength: '2000', required: true, 'aria-describedby': 'catatan-bantuan hitung-catatan' });
    var hitung = el('span', { id: 'hitung-catatan', class: 'hitung-karakter', text: '0 / 2000' });
    ta.addEventListener('input', function () { hitung.textContent = ta.value.length + ' / 2000'; });
    var msg = el('p', { class: 'pesan', role: 'alert', 'aria-live': 'assertive', hidden: true });
    var tombol = el('button', { type: 'submit', class: 'tombol tombol-utama', text: 'Catat keputusan' });

    tambahAnak(form, [
      el('h2', { text: 'Keputusan untuk rekomendasi versi #' + v.nomor }),
      el('input', { type: 'hidden', name: 'versi_id', value: String(v.id) }),
      fs,
      el('div', { class: 'bidang' }, [
        el('label', { for: 'catatan', text: 'Catatan internal (tidak tampil publik)' }),
        el('p', { id: 'catatan-bantuan', class: 'bantuan', text: 'Wajib, 3–2000 karakter. Jelaskan dasar keputusan. Catatan tercatat permanen di rekam jejak.' }),
        ta, hitung
      ]),
      msg, tombol
    ]);

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var pilih = form.querySelector('input[name="tindakan"]:checked');
      var catatan = ta.value.trim();
      if (!pilih) { pesan(msg, 'Pilih salah satu tindakan.', 'galat'); fs.querySelector('input').focus(); return; }
      if (catatan.length < 3) { pesan(msg, 'Catatan wajib diisi, minimal 3 karakter.', 'galat'); ta.focus(); return; }
      if (catatan.length > 2000) { pesan(msg, 'Catatan maksimal 2000 karakter.', 'galat'); ta.focus(); return; }
      tombol.disabled = true;
      pesan(msg, 'Mencatat keputusan…', 'info');
      var versiId = Number(form.querySelector('input[name="versi_id"]').value);
      api('/api/petugas/objek/' + encodeURIComponent(id) + '/keputusan', {
        method: 'POST', body: { versi_id: versiId, tindakan: pilih.value, catatan: catatan }
      }).then(function () {
        pesan(statusGlobal, 'Keputusan tercatat di rekam jejak.', 'ok');
        muat().then(function () { statusGlobal.focus(); statusGlobal.scrollIntoView({ block: 'center' }); });
      }, function (err) {
        if (err.status === 409) {
          pesan(msg, 'Ada versi rekomendasi yang lebih baru. Halaman dimuat ulang.', 'galat');
          setTimeout(function () { location.reload(); }, 2500);
          return;
        }
        if (err.status === 401) { ke(urlMasuk()); return; }
        tombol.disabled = false;
        pesan(msg, err.detail, 'galat');
      });
    });
    return form;
  }

  /* ----- Riwayat ----- */
  function selPublik(k) {
    if (!isSupervisor(pengguna)) return el('td', { 'data-label': 'Halaman publik', text: k.tampil_publik ? 'Tampil' : 'Tidak tampil' });
    var cid = 'publik-' + k.id;
    var cb = el('input', { type: 'checkbox', id: cid, checked: !!k.tampil_publik });
    var lbl = el('label', { for: cid, class: 'label-toggle', text: 'Tampilkan di halaman publik' });
    cb.addEventListener('change', function () {
      var nilai = cb.checked;
      cb.disabled = true;
      api('/api/petugas/keputusan/' + encodeURIComponent(k.id) + '/publik', { method: 'POST', body: { tampil_publik: nilai } })
        .then(function (res) {
          cb.disabled = false;
          var akhir = res && res.keputusan && typeof res.keputusan.tampil_publik === 'boolean' ? res.keputusan.tampil_publik : nilai;
          cb.checked = akhir;
          pesan(statusGlobal, akhir ? 'Keputusan kini tampil di halaman publik.' : 'Keputusan tidak lagi tampil di halaman publik.', 'ok');
        }, function (err) {
          cb.disabled = false;
          cb.checked = !nilai;
          if (err.status === 401) { ke(urlMasuk()); return; }
          pesan(statusGlobal, err.detail, 'galat');
        });
    });
    return el('td', { 'data-label': 'Halaman publik' }, el('div', { class: 'toggle' }, [cb, lbl]));
  }

  function bagianRiwayat(res) {
    var list = res.riwayat_keputusan || [];
    var sec = el('section', { class: 'bagian', 'aria-labelledby': 'judul-riwayat' }, [
      el('h2', { id: 'judul-riwayat', text: 'Riwayat keputusan' })
    ]);
    if (!list.length) {
      sec.appendChild(el('p', { class: 'kosong', text: 'Belum ada keputusan untuk objek ini.' }));
      return sec;
    }
    var nomorBaru = res.versi_terbaru ? res.versi_terbaru.nomor : null;
    var tbody = el('tbody', null, list.map(function (k) {
      return el('tr', null, [
        el('td', { 'data-label': 'Waktu' }, elWaktu(k.diputuskan_at)),
        el('td', { 'data-label': 'Versi' }, ['#' + k.versi_nomor, k.versi_nomor === nomorBaru ? el('span', { class: 'tag', text: 'terbaru' }) : null]),
        el('td', { 'data-label': 'Tindakan' }, el('span', { class: 'tindakan tindakan-' + (k.tindakan || 'x'), text: k.tindakan_label || k.tindakan })),
        el('td', { 'data-label': 'Oleh', text: k.oleh || '—' }),
        el('td', { 'data-label': 'Catatan internal', class: 'sel-catatan', text: k.catatan || '' }),
        selPublik(k)
      ]);
    }));
    sec.appendChild(el('div', { class: 'tabel-gulir' }, el('table', { class: 'tabel tabel-responsif' }, [
      el('thead', null, el('tr', null, [
        el('th', { scope: 'col', text: 'Waktu' }),
        el('th', { scope: 'col', text: 'Versi' }),
        el('th', { scope: 'col', text: 'Tindakan' }),
        el('th', { scope: 'col', text: 'Oleh' }),
        el('th', { scope: 'col', text: 'Catatan internal (tidak tampil publik)' }),
        el('th', { scope: 'col', text: 'Halaman publik' })
      ])),
      tbody
    ])));
    if (isSupervisor(pengguna)) {
      sec.appendChild(el('p', { class: 'bantuan', text: 'Hanya tindakan, jenis dan nama objek, waktu, serta nomor versi yang tampil di halaman publik. Catatan internal tidak pernah ditampilkan.' }));
    }
    return sec;
  }

  /* ----- Halaman ----- */
  function tampil(res) {
    renderSimulasiBanner(res.meta);
    kosongkan(konten);
    var o = res.objek || {};
    var v = res.versi_terbaru;
    document.title = 'Tinjau ' + (o.nama || 'objek') + ' — VULKARA';

    konten.appendChild(el('header', { class: 'judul-objek' }, [
      el('h1', { text: o.nama || 'Objek' }),
      el('p', { class: 'objek-info' }, [
        el('span', { class: 'objek-jenis', text: o.jenis_label || o.jenis || '' }), ' · ',
        el('span', { text: (o.gunung && (o.gunung.nama || o.gunung.kode)) || '' }),
        o.perlu_ditinjau ? el('span', { class: 'tag tag-masalah', text: 'Perlu ditinjau' }) : el('span', { class: 'tag tag-selesai', text: 'Sudah diputuskan untuk versi terbaru' })
      ]),
      o.keterangan ? el('p', { class: 'keterangan', text: o.keterangan }) : null
    ]));

    if (!v) {
      konten.appendChild(el('p', { class: 'kartu kosong', text: 'Belum ada rekomendasi untuk gunung objek ini.' }));
      renderAtribusi(konten, res.meta, null, null);
      konten.appendChild(bagianRiwayat(res));
      return;
    }
    if (v.kedaluwarsa) konten.appendChild(peringatanKedaluwarsa(v.diperbarui_at));
    konten.appendChild(bagianPerbandingan(res));
    renderAtribusi(konten, res.meta, v.published_at, v.diperbarui_at);
    konten.appendChild(formKeputusan(res));
    konten.appendChild(bagianRiwayat(res));
  }

  function muat() {
    if (!id || !/^\d+$/.test(id)) {
      kosongkan(konten).appendChild(kotakGalat({ detail: 'ID objek tidak valid.' }));
      return Promise.resolve();
    }
    return api('/api/petugas/objek/' + encodeURIComponent(id)).then(tampil, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      kosongkan(konten).appendChild(kotakGalat(err, err.status === 404 || err.status === 403 ? null : muat));
    });
  }

  requireLogin().then(function (p) {
    pengguna = p;
    konten.appendChild(memuat());
    muat();
  }, function (err) {
    kosongkan(konten).appendChild(kotakGalat(err, function () { location.reload(); }));
  });
})();
