/* Dasbor petugas: antrean tinjauan, ringkasan gunung, status penarik. */
'use strict';

(function () {
  var INTERVAL_MS = 60000;
  var pengguna = null;
  var sedangMuat = false;
  var terakhirMuat = 0;

  var elAntrean = $('#antrean');
  var elGunung = $('#ringkasan-gunung');
  var elPenarik = $('#penarik');
  var elAtribusi = $('#atribusi');
  var elSegar = $('#segar');
  var elSimulasi = $('#aksi-simulasi');
  var elLahar = $('#ringkas-lahar');

  // Hasil {ok, data|err} agar satu bagian gagal tidak menggagalkan yang lain.
  function hasil(p) {
    return p.then(function (d) { return { ok: true, data: d }; }, function (e) { return { ok: false, err: e }; });
  }

  /* ----- Antrean ----- */
  function itemAntrean(it) {
    var o = it.objek || {}, g = it.gunung || {}, v = it.versi_terbaru || {}, k = it.keputusan_terakhir;
    var waktuTunggu = umur(it.menunggu_sejak);
    return el('li', { class: 'masalah' }, el('a', { class: 'masalah-tautan', href: 'tinjau.html?objek=' + encodeURIComponent(o.id) }, [
      el('div', { class: 'masalah-kepala' }, [
        el('span', { class: 'masalah-judul' }, [
          el('span', { class: 'ikon-peringatan', 'aria-hidden': 'true', text: '!' }),
          el('span', { class: 'objek-nama', text: o.nama }),
          el('span', { class: 'objek-jenis', text: o.jenis_label || o.jenis || '' })
        ]),
        el('span', { class: 'menunggu' }, [
          'Menunggu sejak ', el('strong', { text: waktuTunggu || fmtWaktu(it.menunggu_sejak) })
        ])
      ]),
      el('p', { class: 'masalah-gunung' }, [
        el('span', { text: g.nama || g.kode || '' }), ' ',
        levelBadge(v.level, v.level_label),
        ' ', el('span', { class: 'versi', text: 'Rekomendasi versi #' + v.nomor })
      ]),
      el('p', { class: 'masalah-meta' }, [
        'Dipublikasikan ', elWaktu(v.published_at), ' · Diambil ', elWaktu(v.diambil_at, true)
      ]),
      el('p', { class: 'masalah-meta' }, k ? [
        'Keputusan terakhir: ', el('strong', { text: k.tindakan_label || k.tindakan }),
        ' untuk versi #' + k.versi_nomor + ' oleh ' + (k.oleh || '—') + ', ', elWaktu(k.diputuskan_at)
      ] : 'Belum pernah diputuskan.'),
      el('span', { class: 'masalah-aksi', text: 'Tinjau dan putuskan →' })
    ]));
  }

  function tampilAntrean(r) {
    kosongkan(elAntrean);
    if (!r.ok) { elAntrean.appendChild(kotakGalat(r.err, muatSemua)); return; }
    var res = r.data;
    var items = (res.items || []).slice().sort(function (a, b) {
      return new Date(a.menunggu_sejak) - new Date(b.menunggu_sejak);
    });
    var n = typeof res.jumlah_perlu_ditinjau === 'number' ? res.jumlah_perlu_ditinjau : items.length;
    if (!items.length) {
      elAntrean.appendChild(el('p', { class: 'selesai', role: 'status', text: 'Semua objek sudah diputuskan untuk versi terbaru.' }));
      return;
    }
    elAntrean.appendChild(el('p', { class: 'jumlah-masalah', role: 'status' }, [
      el('strong', { text: String(n) }), ' objek perlu ditinjau karena rekomendasi PVMBG berubah atau belum pernah diputuskan. Yang menunggu paling lama ada di atas.'
    ]));
    elAntrean.appendChild(el('ol', { class: 'daftar-masalah' }, items.map(itemAntrean)));
  }

  /* ----- Ringkasan gunung ----- */
  function tampilGunung(r) {
    kosongkan(elGunung);
    if (!r.ok) { elGunung.appendChild(kotakGalat(r.err, muatSemua)); return; }
    var items = r.data.items || [];
    if (!items.length) { elGunung.appendChild(el('p', { class: 'kosong', text: 'Tidak ada gunung dalam wewenang Anda.' })); return; }
    elGunung.appendChild(el('ul', { class: 'grid-gunung' }, items.map(function (g) {
      var perlu = g.jumlah_perlu_ditinjau || 0;
      return el('li', null, el('div', { class: 'kartu kartu-gunung' + (g.kedaluwarsa ? ' kartu-kedaluwarsa' : '') }, [
        el('div', { class: 'kartu-kepala' }, [
          el('h3', { class: 'kartu-judul', text: g.nama }),
          levelBadge(g.level, g.level_label)
        ]),
        el('p', { class: 'wilayah', text: g.wilayah || '' }),
        el('p', { class: 'hitungan' }, [
          el('span', { class: 'hitung' }, [el('strong', { text: String(g.jumlah_objek || 0) }), ' objek']),
          el('span', { class: 'hitung' + (perlu ? ' hitung-masalah' : '') }, [el('strong', { text: String(perlu) }), ' perlu ditinjau'])
        ]),
        el('dl', { class: 'waktu-daftar' }, [
          el('dt', { text: 'Dipublikasikan' }), el('dd', null, elWaktu(g.published_at)),
          el('dt', { text: 'Diperbarui' }), el('dd', null, elWaktu(g.diperbarui_at))
        ]),
        g.kedaluwarsa ? peringatanKedaluwarsa(g.diperbarui_at, true) : null,
        el('p', { class: 'kartu-tautan' }, [
          el('a', { href: 'objek.html?gunung=' + encodeURIComponent(g.kode), text: 'Lihat objek' }), ' · ',
          el('a', { href: 'gunung.html?kode=' + encodeURIComponent(g.kode), text: 'Halaman publik' })
        ])
      ]));
    })));
  }

  /* ----- Penarik ----- */
  function tampilPenarik(r) {
    kosongkan(elPenarik);
    if (!r.ok) { elPenarik.appendChild(kotakGalat(r.err, muatSemua)); return; }
    var p = r.data;
    var sim = p.mode_data === 'simulasi';
    var dl = el('dl', { class: 'dl-baris' }, [
      el('dt', { text: 'Mode data' }), el('dd', { text: sim ? 'Simulasi (data fiktif)' : 'Langsung dari MAGMA Indonesia' }),
      el('dt', { text: 'Interval penarikan' }), el('dd', { text: p.interval_detik ? Math.round(p.interval_detik / 60) + ' menit' : '—' }),
      el('dt', { text: 'Terakhir berhasil' }), el('dd', null, p.terakhir_sukses ? elWaktu(p.terakhir_sukses) : 'Belum pernah'),
      sim ? el('dt', { text: 'Langkah skenario' }) : null,
      sim ? el('dd', { text: (p.langkah_simulasi || 0) + ' dari ' + (p.jumlah_langkah_simulasi || 0) }) : null
    ]);
    var box = el('div', { class: 'kartu' }, dl);
    if (p.terakhir_galat) {
      box.appendChild(el('div', { class: 'galat galat-penarik' }, [
        el('p', null, [el('strong', { text: 'Galat penarikan terakhir: ' }), elWaktu(p.terakhir_galat.waktu)]),
        el('p', { class: 'teks-galat', text: p.terakhir_galat.pesan || '' })
      ]));
    }
    elPenarik.appendChild(box);
  }

  /* ----- Ringkas jendela lahar ----- */
  function tampilLahar(r) {
    if (!elLahar) return;
    kosongkan(elLahar);
    if (!r.ok || !r.data.jumlah_jendela_aktif) return;
    elLahar.appendChild(el('div', { class: 'catatan-lahar', role: 'status' }, [
      el('strong', { text: r.data.jumlah_jendela_aktif + ' jendela lahar aktif' }), ' · ',
      r.data.jumlah_perlu_ditinjau + ' objek di alur sungai perlu ditinjau. ',
      el('a', { href: 'lahar.html', text: 'Buka jendela lahar →' })
    ]));
  }

  /* ----- Simulasi ----- */
  function tampilSimulasi(meta) {
    kosongkan(elSimulasi);
    if (!(isSupervisor(pengguna) && meta && meta.simulasi)) return;
    var status = el('p', { class: 'pesan', role: 'status', 'aria-live': 'polite', hidden: true });
    var b = el('button', { type: 'button', class: 'tombol tombol-sim', text: 'Jalankan langkah simulasi berikutnya' });
    b.addEventListener('click', function () {
      b.disabled = true;
      pesan(status, 'Menjalankan langkah simulasi…', 'info');
      api('/api/petugas/simulasi/langkah', { method: 'POST', body: {} }).then(function (res) {
        var t = 'Langkah simulasi ' + res.langkah_simulasi + ' dijalankan. ' +
          (res.versi_baru ? res.versi_baru + ' versi rekomendasi baru masuk.' : 'Tidak ada versi rekomendasi baru.');
        return muatSemua().then(function () {
          var s2 = elSimulasi.querySelector('.pesan');
          pesan(s2, t, 'ok');
        });
      }, function (err) {
        b.disabled = false;
        pesan(status, err.detail, 'galat');
      });
    });
    elSimulasi.appendChild(el('div', { class: 'kotak-sim' }, [
      el('p', { text: 'Mode simulasi aktif. Sebagai supervisor, Anda dapat memajukan skenario latihan satu langkah untuk memicu perubahan rekomendasi fiktif.' }),
      b, status
    ]));
  }

  function tampilSegar() {
    kosongkan(elSegar);
    var b = el('button', { type: 'button', class: 'tautan-tombol', text: 'Muat ulang' });
    b.addEventListener('click', function () { muatSemua(); });
    tambahAnak(elSegar, ['Dimuat ' + fmtWaktu(new Date().toISOString()) + '. Diperbarui otomatis tiap 60 detik. ', b]);
  }

  function muatSemua() {
    if (sedangMuat) return Promise.resolve();
    sedangMuat = true;
    return Promise.all([
      hasil(api('/api/petugas/antrean')),
      hasil(api('/api/petugas/gunung')),
      hasil(api('/api/petugas/penarik')),
      hasil(api('/api/petugas/lahar'))
    ]).then(function (hs) {
      sedangMuat = false;
      terakhirMuat = Date.now();
      for (var i = 0; i < hs.length; i++) {
        if (!hs[i].ok && hs[i].err.status === 401) { ke(urlMasuk()); return; }
      }
      var meta = (hs[0].ok && hs[0].data.meta) || (hs[1].ok && hs[1].data.meta) || null;
      if (meta) renderSimulasiBanner(meta);
      else if (hs[2].ok) renderSimulasiBanner({ mode_data: hs[2].data.mode_data });
      tampilAntrean(hs[0]);
      tampilGunung(hs[1]);
      tampilPenarik(hs[2]);
      tampilSimulasi(meta);
      tampilLahar(hs[3]);
      kosongkan(elAtribusi);
      renderAtribusi(elAtribusi, meta);
      tampilSegar();
    });
  }

  requireLogin().then(function (p) {
    pengguna = p;
    elAntrean.appendChild(memuat());
    muatSemua();
    setInterval(function () {
      if (!document.hidden) muatSemua();
    }, INTERVAL_MS);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && Date.now() - terakhirMuat >= INTERVAL_MS) muatSemua();
    });
  }, function (err) {
    kosongkan(elAntrean).appendChild(kotakGalat(err, function () { location.reload(); }));
  });
})();
