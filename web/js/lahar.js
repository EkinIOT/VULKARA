/* Jendela lahar: sinyal resmi apa adanya, pemicu, dan keputusan per objek di alur sungai. */
'use strict';

(function () {
  var elRingkas = $('#ringkasan-lahar');
  var elDetail = $('#detail-lahar');
  var elAtribusi = $('#atribusi');
  var elSegar = $('#segar');
  var elCatatan = $('#catatan-lahar');
  var pengguna = null;
  var kode = paramUrl('kode');

  /* ---------- bagian kecil ---------- */

  function labelSumber(teks) {
    if (!teks) return null;
    var contoh = teks.indexOf('DATA CONTOH') === 0;
    return el('p', { class: 'sumber-label' + (contoh ? ' sumber-contoh' : '') }, [
      contoh ? el('span', { class: 'lencana-contoh', text: 'DATA CONTOH' }) : null,
      ' ', 'Sumber: ', teks.replace(/^Sumber: /, '')
    ]);
  }

  function kutipan(daftar) {
    if (!daftar || !daftar.length) return null;
    return el('blockquote', { class: 'kutipan' }, daftar.map(function (k) { return el('p', { text: k }); }));
  }

  function tautanMagma(url, teks) {
    if (!url) return null;
    return el('a', { href: url, rel: 'noopener noreferrer', target: '_blank', text: teks || 'Lihat laporan asli di MAGMA' });
  }

  function statusJendela(j) {
    if (j && j.aktif) {
      return el('span', { class: 'tag tag-masalah', text: 'Jendela #' + j.nomor + ' terbuka' });
    }
    // Sengaja bukan "aman": tidak adanya jendela tidak berarti tidak ada bahaya.
    return el('span', { class: 'tag tag-netral', text: 'Tidak ada jendela aktif' });
  }

  /* ---------- ringkasan semua gunung ---------- */

  function kartuGunung(g) {
    var j = g.jendela;
    var lap = g.laporan_terakhir;
    var prak = g.prakiraan;
    return el('li', null, el('div', { class: 'kartu kartu-lahar' + (j && j.aktif ? ' kartu-jendela-aktif' : '') }, [
      el('div', { class: 'kartu-kepala' }, [
        el('h3', { class: 'kartu-judul' }, el('a', { href: 'lahar.html?kode=' + encodeURIComponent(g.kode), text: g.nama })),
        levelBadge(g.level, g.level_label)
      ]),
      el('p', null, [statusJendela(j), j && j.aktif ? [' sampai ', elWaktu(j.berakhir_at, true)] : null]),
      el('p', { class: 'hitungan' }, [
        el('span', { class: 'hitung' }, [el('strong', { text: String(g.jumlah_objek_alur_sungai) }), ' objek di alur sungai']),
        el('span', { class: 'hitung' + (g.jumlah_perlu_ditinjau ? ' hitung-masalah' : '') }, [
          el('strong', { text: String(g.jumlah_perlu_ditinjau) }), ' perlu ditinjau'
        ])
      ]),
      lap && lap.getaran_banjir.length ? el('div', { class: 'sinyal-kecil' }, [
        el('p', { class: 'kecil' }, [el('strong', { text: 'Getaran Banjir pada laporan terakhir PVMBG' }), ' (', lap.periode || '', ')']),
        kutipan(lap.getaran_banjir)
      ]) : null,
      prak ? el('p', { class: 'kecil' }, [
        'Prakiraan hujan: ', prak.slot_melewati_ambang ? el('strong', { class: 'teks-masalah', text: prak.slot_melewati_ambang + ' slot melewati ambang BPBD' }) : 'tidak ada slot melewati ambang BPBD',
        prak.tp_tertinggi !== null ? ' (tertinggi ' + prak.tp_tertinggi + ' mm/3 jam)' : '',
        '. ', el('span', { class: 'sumber-sebaris', text: prak.sumber })
      ]) : null,
      el('p', { class: 'kartu-tautan' }, el('a', { href: 'lahar.html?kode=' + encodeURIComponent(g.kode), text: j && j.aktif ? 'Tinjau objek →' : 'Lihat sinyal dan objek →' }))
    ]));
  }

  function tampilRingkas(res) {
    kosongkan(elRingkas);
    var items = res.items || [];
    elCatatan.textContent = (res.meta && res.meta.catatan_lahar) || '';
    if (!items.length) {
      elRingkas.appendChild(el('div', { class: 'kartu kosong' }, [
        el('p', { text: 'Belum ada objek di alur sungai pada gunung dalam wewenang Anda.' }),
        el('p', null, ['Supervisor dapat mendaftarkan jembatan atau lokasi kerja di alur sungai, atau mengisi nama sungai dan koordinat objek, di halaman ',
          el('a', { href: 'objek.html', text: 'Objek' }), '.'])
      ]));
      return;
    }
    elRingkas.appendChild(el('p', { class: 'jumlah-masalah', role: 'status' }, [
      el('strong', { text: String(res.jumlah_jendela_aktif) }), ' jendela aktif, ',
      el('strong', { text: String(res.jumlah_perlu_ditinjau) }), ' objek perlu ditinjau.'
    ]));
    elRingkas.appendChild(el('ul', { class: 'grid-gunung' }, items.map(kartuGunung)));
  }

  /* ---------- detail satu gunung ---------- */

  function blokJendela(res) {
    var j = res.jendela;
    var sec = el('section', { class: 'kartu blok-jendela' + (j ? ' kartu-jendela-aktif' : ''), 'aria-labelledby': 'judul-jendela' }, [
      el('h2', { id: 'judul-jendela', class: 'judul-kecil', text: 'Jendela lahar' })
    ]);
    if (j) {
      sec.appendChild(el('p', null, [statusJendela(j), ' dibuka ', elWaktu(j.dibuka_at), '; berakhir ', elWaktu(j.berakhir_at, true),
        ' bila tidak ada pemicu baru.']));
      sec.appendChild(el('h3', { text: 'Pemicu' }));
      sec.appendChild(el('ol', { class: 'daftar-pemicu' }, j.pemicu.map(function (p) {
        return el('li', null, [
          el('p', null, [el('strong', { text: p.ringkas || p.jenis }), p.dicatat_at ? [' · dicatat ', elWaktu(p.dicatat_at, true)] : null]),
          p.periode ? el('p', { class: 'kecil', text: p.periode }) : null,
          kutipan(p.kutipan),
          p.slot ? el('p', { class: 'kecil', text: 'Slot ' + p.slot.waktu_lokal + ' (waktu setempat): ' + p.slot.tp + ' mm, ' + (p.slot.cuaca || '') }) : null,
          p.sumber_ambang ? el('p', { class: 'kecil', text: 'Sumber ambang (BPBD): ' + p.sumber_ambang }) : null,
          p.catatan ? el('p', { class: 'kecil', text: 'Catatan supervisor: ' + p.catatan }) : null,
          labelSumber(p.sumber),
          p.url_magma ? el('p', { class: 'kecil' }, tautanMagma(p.url_magma)) : null
        ]);
      })));
    } else {
      sec.appendChild(el('p', null, [statusJendela(null), ' Tidak adanya jendela tidak berarti aman. Status dan rekomendasi resmi tetap berlaku.']));
    }
    if (isSupervisor(pengguna)) sec.appendChild(formJendela(res));
    return sec;
  }

  function formJendela(res) {
    var aktif = !!res.jendela;
    var catatan = el('textarea', { id: 'catatan-jendela', rows: '2', maxlength: '1000', required: true });
    var msg = el('p', { class: 'pesan', role: 'status', hidden: true });
    var tombol = el('button', { type: 'submit', class: 'tombol ' + (aktif ? 'tombol-sekunder' : 'tombol-utama'),
      text: aktif ? 'Tutup jendela sekarang' : 'Buka jendela manual' });
    var f = el('form', { class: 'formulir form-jendela', novalidate: true }, [
      el('div', { class: 'bidang' }, [
        el('label', { for: 'catatan-jendela', text: aktif ? 'Alasan menutup (wajib)' : 'Alasan membuka, misalnya peringatan dini cuaca BMKG atau laporan pengamat hulu (wajib)' }),
        catatan
      ]),
      msg, tombol
    ]);
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var t = catatan.value.trim();
      if (t.length < 3) { pesan(msg, 'Isi alasan minimal 3 karakter.', 'galat'); catatan.focus(); return; }
      tombol.disabled = true;
      api('/api/petugas/lahar/' + encodeURIComponent(kode) + '/jendela/' + (aktif ? 'tutup' : 'buka'), { method: 'POST', body: { catatan: t } })
        .then(function () { muatDetail(); }, function (err) { tombol.disabled = false; pesan(msg, err.detail, 'galat'); });
    });
    return f;
  }

  function formKeputusan(o, res) {
    var pilihan = el('select', { id: 'tindakan-' + o.id }, (res.pilihan_tindakan || []).map(function (t) {
      return el('option', { value: t.kode, text: t.label });
    }));
    var catatan = el('textarea', { id: 'catatan-' + o.id, rows: '2', maxlength: '2000', required: true });
    var msg = el('p', { class: 'pesan', role: 'status', hidden: true });
    var tombol = el('button', { type: 'submit', class: 'tombol tombol-utama', text: 'Simpan keputusan' });
    var f = el('form', { class: 'formulir form-keputusan-lahar', novalidate: true }, [
      el('div', { class: 'bidang' }, [el('label', { for: 'tindakan-' + o.id, text: 'Tindakan' }), pilihan]),
      el('div', { class: 'bidang' }, [el('label', { for: 'catatan-' + o.id, text: 'Catatan (wajib, internal)' }), catatan]),
      msg, tombol
    ]);
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var t = catatan.value.trim();
      if (t.length < 3) { pesan(msg, 'Catatan minimal 3 karakter.', 'galat'); catatan.focus(); return; }
      tombol.disabled = true;
      api('/api/petugas/lahar/' + encodeURIComponent(kode) + '/keputusan', { method: 'POST', body: {
        objek_id: o.id, jendela_id: res.jendela.id, tindakan: pilihan.value, catatan: t
      } }).then(function () { muatDetail(); }, function (err) {
        tombol.disabled = false;
        if (err.status === 401) { ke(urlMasuk()); return; }
        pesan(msg, err.detail, 'galat');
      });
    });
    return f;
  }

  function itemObjek(o, res) {
    var k = o.keputusan;
    return el('li', { class: 'kartu objek-item' + (o.perlu_ditinjau ? ' objek-perlu' : '') }, [
      el('div', { class: 'kartu-kepala' }, [
        el('h3', { class: 'kartu-judul', text: o.nama }),
        o.perlu_ditinjau ? el('span', { class: 'tag tag-masalah', text: 'Perlu ditinjau' })
          : (k ? el('span', { class: 'tag tag-selesai', text: 'Sudah diputuskan untuk jendela ini' }) : null)
      ]),
      el('p', { class: 'objek-info' }, [el('span', { class: 'objek-jenis', text: o.jenis_label }),
        o.sungai ? ' · Sungai ' + o.sungai : '', (o.lat !== null && o.lat !== undefined) ? ' · ' + o.lat + ', ' + o.lon : '']),
      o.keterangan ? el('p', { class: 'keterangan', text: o.keterangan }) : null,
      el('h4', { class: 'judul-alasan', text: 'Mengapa objek ini ditandai' }),
      el('ul', { class: 'daftar-alasan' }, o.alasan.map(function (a) {
        return el('li', null, [el('span', { text: a.teks }), kutipan(a.kutipan), a.sumber ? labelSumber(a.sumber) : null]);
      })),
      k ? el('p', { class: 'kecil' }, ['Keputusan: ', el('strong', { text: k.tindakan_label }), ' oleh ', k.oleh, ', ', elWaktu(k.diputuskan_at, true),
        k.catatan ? el('span', { class: 'sel-catatan', text: ' — ' + k.catatan }) : null]) : null,
      res.jendela && o.perlu_ditinjau ? formKeputusan(o, res) : null
    ]);
  }

  function blokObjek(res) {
    var sec = el('section', { class: 'bagian', 'aria-labelledby': 'judul-objek-lahar' }, [
      el('h2', { id: 'judul-objek-lahar', text: 'Objek di alur sungai' })
    ]);
    if (!res.objek.length) {
      sec.appendChild(el('p', { class: 'kosong', text: 'Belum ada objek yang ditandai untuk gunung ini.' }));
    } else {
      sec.appendChild(el('ul', { class: 'daftar-objek' }, res.objek.map(function (o) { return itemObjek(o, res); })));
    }
    if (res.jumlah_objek_lain) {
      sec.appendChild(el('p', { class: 'kecil', text: res.jumlah_objek_lain + ' objek lain pada gunung ini tidak ditandai otomatis. Ini bukan berarti aman; supervisor dapat mengisi nama sungai atau koordinatnya di halaman Objek.' }));
    }
    return sec;
  }

  function blokSinyal(res) {
    var lap = res.laporan_terakhir;
    var sec = el('section', { class: 'kartu', 'aria-labelledby': 'judul-sinyal' }, [
      el('h2', { id: 'judul-sinyal', class: 'judul-kecil', text: 'Sinyal resmi dari MAGMA (apa adanya)' })
    ]);
    sec.appendChild(el('h3', { text: 'Kalimat rekomendasi PVMBG yang menyebut lahar' }));
    sec.appendChild(res.kalimat_lahar.length ? kutipan(res.kalimat_lahar) : el('p', { class: 'kecil', text: 'Rekomendasi terbaru tidak menyebut kata "lahar". Baca teks lengkapnya di halaman publik gunung.' }));
    if (lap) {
      sec.appendChild(el('h3', { text: 'Laporan aktivitas terakhir' }));
      sec.appendChild(el('p', { class: 'kecil', text: lap.periode || ('Laporan ' + lap.noticenumber) }));
      sec.appendChild(el('p', null, [el('strong', { text: 'Klimatologi: ' }), lap.klimatologi || '—']));
      sec.appendChild(lap.getaran_banjir.length
        ? el('div', null, [el('p', null, el('strong', { text: 'Getaran Banjir:' })), kutipan(lap.getaran_banjir)])
        : el('p', { class: 'kecil', text: 'Laporan ini tidak mencatat Getaran Banjir.' }));
      sec.appendChild(labelSumber(lap.sumber));
      if (lap.url_magma) sec.appendChild(el('p', { class: 'kecil' }, tautanMagma(lap.url_magma)));
    }
    if (res.riwayat_getaran_banjir.length) {
      sec.appendChild(el('h3', { text: 'Laporan sebelumnya yang mencatat Getaran Banjir' }));
      sec.appendChild(el('ul', { class: 'daftar-riwayat' }, res.riwayat_getaran_banjir.map(function (r) {
        return el('li', null, [el('span', { class: 'kecil', text: r.periode }), kutipan(r.getaran_banjir), r.url_magma ? tautanMagma(r.url_magma, 'Laporan asli') : null]);
      })));
    }
    if (res.letusan_terbaru.length) {
      sec.appendChild(el('h3', { text: 'Kejadian letusan terbaru (VEN)' }));
      sec.appendChild(el('ul', { class: 'daftar-riwayat' }, res.letusan_terbaru.map(function (e) {
        return el('li', null, [el('p', { class: 'kecil', text: e.waktu_lokal + ' · ' + e.tingkat_aktivitas }), kutipan([e.deskripsi_visual]),
          labelSumber(e.sumber), e.url_magma ? tautanMagma(e.url_magma, 'Kejadian di MAGMA') : null]);
      })));
    }
    return sec;
  }

  function blokHujan(res) {
    var p = res.prakiraan;
    var sec = el('section', { class: 'kartu', 'aria-labelledby': 'judul-hujan' }, [
      el('h2', { id: 'judul-hujan', class: 'judul-kecil', text: 'Prakiraan hujan (di luar MAGMA)' })
    ]);
    if (!p) {
      var sumber = res.meta && res.meta.sumber_hujan;
      sec.appendChild(el('p', { class: 'kecil', text: sumber === 'bmkg'
        ? 'Belum ada prakiraan. Supervisor perlu mengisi kode desa (adm4) di hulu pada pengaturan di bawah.'
        : 'Prakiraan BMKG belum diaktifkan di server (LAHAR_HUJAN_SUMBER=bmkg). Jendela tetap dibuka oleh Getaran Banjir dari laporan PVMBG atau secara manual.' }));
      return sec;
    }
    sec.appendChild(labelSumber(p.sumber));
    var lok = p.lokasi || {};
    sec.appendChild(el('p', { class: 'kecil', text: 'Lokasi: ' + [lok.desa, lok.kecamatan, lok.kotkab].filter(Boolean).join(', ') + (lok.adm4 ? ' (adm4 ' + lok.adm4 + ')' : '') + '. Diambil ' + fmtWaktu(p.diambil_at) + '.' }));
    sec.appendChild(el('p', { class: 'kecil' }, p.ambang_mm_3jam !== null
      ? ['Ambang BPBD: ', el('strong', { text: p.ambang_mm_3jam + ' mm per 3 jam' }), '. Sumber ambang: ', p.sumber_ambang || '—']
      : 'Ambang belum ditetapkan BPBD, jadi prakiraan tidak membuka jendela.'));
    sec.appendChild(el('div', { class: 'tabel-gulir' }, el('table', { class: 'tabel tabel-hujan' }, [
      el('thead', null, el('tr', null, [
        el('th', { scope: 'col', text: 'Waktu setempat' }), el('th', { scope: 'col', text: 'Curah hujan (mm, 3 jam)' }),
        el('th', { scope: 'col', text: 'Cuaca' }), el('th', { scope: 'col', text: 'Melewati ambang BPBD' })
      ])),
      el('tbody', null, p.slot.map(function (sl) {
        return el('tr', { class: sl.melewati_ambang ? 'baris-lewat' : null }, [
          el('td', { text: sl.waktu_lokal || '' }), el('td', { text: String(sl.tp) }), el('td', { text: sl.cuaca || '' }),
          el('td', { text: sl.melewati_ambang ? 'Ya' : '—' })
        ]);
      }))
    ])));
    sec.appendChild(el('p', { class: 'kecil', text: p.catatan }));
    return sec;
  }

  function blokPengaturan(res) {
    var a = res.pengaturan || {};
    var f = el('form', { class: 'kartu formulir', novalidate: true, 'aria-labelledby': 'judul-atur' });
    function bidang(id, label, input) { return el('div', { class: 'bidang' }, [el('label', { for: id, text: label }), input]); }
    var adm4 = el('input', { id: 'adm4', type: 'text', inputmode: 'decimal', maxlength: '13', placeholder: 'contoh 35.08.01.2001', value: a.adm4_hulu || '' });
    var ambang = el('input', { id: 'ambang', type: 'number', step: '0.1', min: '0', max: '500', value: a.ambang_mm_3jam !== undefined && a.ambang_mm_3jam !== null ? a.ambang_mm_3jam : '' });
    var sumber = el('textarea', { id: 'sumber-ambang', rows: '2', maxlength: '500' });
    sumber.value = a.sumber_ambang || '';
    var durasi = el('input', { id: 'durasi', type: 'number', min: '1', max: '168', value: a.durasi_jam || 24 });
    var msg = el('p', { class: 'pesan', role: 'status', hidden: true });
    tambahAnak(f, [
      el('h2', { id: 'judul-atur', class: 'judul-kecil', text: 'Pengaturan BPBD (supervisor)' }),
      el('p', { class: 'kecil', text: 'Ambang hujan ditetapkan BPBD dari kajian atau SOP setempat, bukan oleh VULKARA atau PVMBG. Sumber ambang wajib diisi.' }),
      bidang('adm4', 'Kode desa (adm4) di hulu untuk prakiraan BMKG', adm4),
      bidang('ambang', 'Ambang curah hujan (mm per 3 jam)', ambang),
      bidang('sumber-ambang', 'Sumber ambang', sumber),
      bidang('durasi', 'Durasi jendela tanpa pemicu baru (jam)', durasi),
      msg,
      el('button', { type: 'submit', class: 'tombol tombol-utama', text: 'Simpan pengaturan' })
    ]);
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var body = { adm4_hulu: adm4.value.trim(), sumber_ambang: sumber.value.trim(), durasi_jam: parseInt(durasi.value, 10) || 24,
        ambang_mm_3jam: ambang.value === '' ? null : parseFloat(ambang.value) };
      api('/api/petugas/lahar/' + encodeURIComponent(kode) + '/pengaturan', { method: 'POST', body: body }).then(function (r) {
        pesan(msg, r.peringatan || 'Pengaturan disimpan dan tercatat di rekam jejak.', r.peringatan ? 'info' : 'ok');
      }, function (err) { pesan(msg, err.detail, 'galat'); });
    });
    return f;
  }

  function blokRiwayat(res) {
    if (!res.riwayat_jendela.length) return null;
    return el('section', { class: 'bagian' }, [
      el('h2', { text: 'Riwayat jendela' }),
      el('ul', { class: 'daftar-riwayat' }, res.riwayat_jendela.map(function (j) {
        return el('li', null, [
          el('strong', { text: 'Jendela #' + j.nomor }), ' dibuka ', elWaktu(j.dibuka_at, true), ', ',
          j.aktif ? 'masih aktif' : ['selesai ', elWaktu(j.ditutup_at || j.berakhir_at, true)], ', ',
          j.pemicu.length + ' pemicu.', j.alasan_tutup ? el('p', { class: 'kecil', text: j.alasan_tutup }) : null
        ]);
      }))
    ]);
  }

  function tampilDetail(res) {
    renderSimulasiBanner(res.meta);
    kosongkan(elRingkas);
    kosongkan(elDetail);
    var g = res.gunung, v = res.versi;
    document.title = 'Jendela lahar ' + g.nama + ' — VULKARA';
    elCatatan.textContent = (res.meta && res.meta.catatan_lahar) || '';
    elDetail.appendChild(el('p', { class: 'kembali' }, el('a', { href: 'lahar.html', text: '← Semua gunung' })));
    elDetail.appendChild(el('header', { class: 'judul-gunung' }, [
      el('h2', { text: g.nama }),
      el('p', null, [v ? levelBadge(v.level, v.level_label) : null, ' ', el('a', { href: 'gunung.html?kode=' + encodeURIComponent(g.kode), text: 'Halaman publik (teks rekomendasi lengkap)' })])
    ]));
    if (v && v.kedaluwarsa) elDetail.appendChild(peringatanKedaluwarsa(v.diperbarui_at));
    if (res.meta && res.meta.lahar_galat && res.meta.lahar_galat.pesan) {
      elDetail.appendChild(el('div', { class: 'galat' }, [el('p', { text: 'Sebagian data Jendela lahar gagal ditarik pada putaran terakhir:' }),
        el('ul', null, res.meta.lahar_galat.pesan.map(function (m) { return el('li', { class: 'teks-galat', text: m }); }))]));
    }
    elDetail.appendChild(blokJendela(res));
    elDetail.appendChild(blokObjek(res));
    elDetail.appendChild(el('div', { class: 'tumpuk' }, [blokSinyal(res), blokHujan(res), isSupervisor(pengguna) ? blokPengaturan(res) : null]));
    var r = blokRiwayat(res);
    if (r) elDetail.appendChild(r);
    kosongkan(elAtribusi);
    renderAtribusi(elAtribusi, res.meta, v ? v.published_at : null, v ? v.diperbarui_at : null);
  }

  function muatDetail() {
    return api('/api/petugas/lahar/' + encodeURIComponent(kode)).then(tampilDetail, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      kosongkan(elDetail).appendChild(kotakGalat(err, err.status === 404 || err.status === 403 ? null : muatDetail));
    });
  }

  function muatRingkas() {
    return api('/api/petugas/lahar').then(function (res) {
      renderSimulasiBanner(res.meta);
      tampilRingkas(res);
      kosongkan(elAtribusi);
      renderAtribusi(elAtribusi, res.meta);
    }, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      kosongkan(elRingkas).appendChild(kotakGalat(err, muatRingkas));
    });
  }

  function muat() {
    var p = (kode && /^[A-Za-z0-9_-]{1,32}$/.test(kode)) ? muatDetail() : muatRingkas();
    return p.then(function () {
      kosongkan(elSegar);
      var b = el('button', { type: 'button', class: 'tautan-tombol', text: 'Muat ulang' });
      b.addEventListener('click', function () { muat(); });
      tambahAnak(elSegar, ['Dimuat ' + fmtWaktu(new Date().toISOString()) + '. ', b]);
    });
  }

  requireLogin().then(function (p) {
    pengguna = p;
    elRingkas.appendChild(memuat());
    muat();
  }, function (err) {
    kosongkan(elRingkas).appendChild(kotakGalat(err, function () { location.reload(); }));
  });
})();
