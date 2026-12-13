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
    elAntrean.appendChild(el('div', { class: 'kelompok-antrean' }, kelompokkan(items).map(kelompokGunung)));
  }

  /* Satu kepala per gunung (level, versi, waktu tercantum sekali), lalu baris objek yang ringkas. */
  function kelompokkan(items) {
    var peta = {}, urut = [];
    items.forEach(function (it) {
      var g = it.gunung || {};
      var kunci = g.kode || g.nama || '?';
      if (!peta[kunci]) { peta[kunci] = { gunung: g, versi: it.versi_terbaru || {}, items: [] }; urut.push(kunci); }
      peta[kunci].items.push(it);
    });
    return urut.map(function (k) { return peta[k]; });
  }

  function kelompokGunung(k) {
    var g = k.gunung, v = k.versi;
    return el('section', { class: 'kelompok lv-' + (v.level || 'x') }, [
      el('header', { class: 'kelompok-kepala' }, [
        el('div', null, [
          el('h3', { class: 'kelompok-judul', text: g.nama || g.kode || '' }),
          el('p', { class: 'kelompok-meta' }, [
            'Rekomendasi versi #' + v.nomor + ' · dipublikasikan ', elWaktu(v.published_at), ' · diambil ', elWaktu(v.diambil_at, true)
          ])
        ]),
        el('div', { class: 'kelompok-kanan' }, [
          levelBadge(v.level, v.level_label),
          el('span', { class: 'jumlah-chip', text: k.items.length + ' perlu ditinjau' })
        ])
      ]),
      el('ul', { class: 'baris-objek' }, k.items.map(barisObjek))
    ]);
  }

  function barisObjek(it) {
    var o = it.objek || {}, kp = it.keputusan_terakhir;
    return el('li', null, el('a', { class: 'baris-tautan', href: 'tinjau.html?objek=' + encodeURIComponent(o.id) }, [
      el('span', { class: 'baris-utama' }, [
        el('span', { class: 'objek-nama', text: o.nama }),
        el('span', { class: 'objek-jenis', text: o.jenis_label || o.jenis || '' })
      ]),
      el('span', { class: 'baris-sub' }, kp
        ? ['Terakhir: ', el('strong', { text: kp.tindakan_label || kp.tindakan }), ' untuk versi #' + kp.versi_nomor + ' oleh ' + (kp.oleh || '—')]
        : 'Belum pernah diputuskan'),
      el('span', { class: 'baris-tunggu' }, ['Menunggu ', el('strong', { text: umur(it.menunggu_sejak) || fmtWaktu(it.menunggu_sejak) })]),
      el('span', { class: 'baris-aksi', text: 'Tinjau →' })
    ]));
  }

  /* ----- Angka ringkas ----- */
  function tampilAngka(hs) {
    var wadah = $('#ringkas-angka');
    if (!wadah) return;
    kosongkan(wadah);
    function ubin(angka, label, kelas) {
      return el('div', { class: 'ubin ' + (kelas || '') }, [el('strong', { class: 'ubin-angka', text: String(angka) }), el('span', { class: 'ubin-label', text: label })]);
    }
    var perlu = hs[0].ok ? (typeof hs[0].data.jumlah_perlu_ditinjau === 'number' ? hs[0].data.jumlah_perlu_ditinjau : (hs[0].data.items || []).length) : '—';
    var gunung = hs[1].ok ? (hs[1].data.items || []).length : '—';
    var lahar = hs[3].ok ? (hs[3].data.jumlah_jendela_aktif || 0) : '—';
    wadah.appendChild(el('div', { class: 'ubin-baris' }, [
      ubin(perlu, 'objek perlu ditinjau', perlu > 0 ? 'ubin-masalah' : 'ubin-ok'),
      ubin(gunung, 'gunung dipantau'),
      ubin(lahar, 'jendela lahar aktif', lahar > 0 ? 'ubin-masalah' : '')
    ]));
  }

  /* ----- Ringkasan gunung ----- */
  function tampilGunung(r) {
    kosongkan(elGunung);
    if (!r.ok) { elGunung.appendChild(kotakGalat(r.err, muatSemua)); return; }
    var items = r.data.items || [];
    if (!items.length) { elGunung.appendChild(el('p', { class: 'kosong', text: 'Tidak ada gunung dalam wewenang Anda.' })); return; }
    elGunung.appendChild(el('ul', { class: 'grid-gunung' }, items.map(function (g) {
      var perlu = g.jumlah_perlu_ditinjau || 0;
      return el('li', null, el('div', { class: 'kartu kartu-gunung lv-' + (g.level || 'x') + (g.kedaluwarsa ? ' kartu-kedaluwarsa' : '') }, [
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
      tampilAngka(hs);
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
