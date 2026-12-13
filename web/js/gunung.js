/* Halaman publik: detail satu gunung api. */
'use strict';

(function () {
  var konten = $('#konten');
  var kode = paramUrl('kode');

  function blokStatus(v) {
    var s = el('section', { class: 'kartu blok-status tidak-cetak', 'aria-labelledby': 'judul-status' }, [
      el('h2', { id: 'judul-status', class: 'judul-kecil', text: 'Status resmi PVMBG' }),
      el('p', { class: 'status-level' }, levelBadge(v.level, v.level_label)),
      el('dl', { class: 'waktu-daftar' }, [
        el('dt', { text: 'Dipublikasikan' }), el('dd', null, elWaktu(v.published_at)),
        el('dt', { text: 'Diperbarui' }), el('dd', null, elWaktu(v.diperbarui_at)),
        el('dt', { text: 'Diambil VULKARA' }), el('dd', null, elWaktu(v.diambil_at)),
        el('dt', { text: 'Versi rekomendasi' }), el('dd', { text: '#' + v.nomor })
      ])
    ]);
    if (v.kedaluwarsa) s.insertBefore(peringatanKedaluwarsa(v.diperbarui_at), s.children[1]);
    return s;
  }

  function blokRekomendasi(v, lap) {
    return el('section', { class: 'kartu blok-rekomendasi tidak-cetak', 'aria-labelledby': 'judul-rek' }, [
      el('h2', { id: 'judul-rek', class: 'judul-kecil', text: 'Rekomendasi PVMBG (teks asli, tanpa diubah)' }),
      el('div', { class: 'teks-rekomendasi', text: v.teks_rekomendasi || '' }),
      lap && lap.periode ? el('p', { class: 'kecil', text: lap.periode }) : null,
      lap && lap.url_magma ? el('p', { class: 'tautan-sumber' }, el('a', {
        href: lap.url_magma, rel: 'noopener noreferrer', target: '_blank', text: 'Cocokkan dengan laporan asli di MAGMA Indonesia'
      })) : null
    ]);
  }

  /* Kalimat kegempaan "Getaran Banjir" dari laporan terakhir PVMBG, apa adanya (rekaman aliran banjir/lahar). */
  function blokGetaranBanjir(lap) {
    if (!lap || !lap.getaran_banjir || !lap.getaran_banjir.length) return null;
    return el('section', { class: 'kartu tidak-cetak', 'aria-labelledby': 'judul-gb' }, [
      el('h2', { id: 'judul-gb', class: 'judul-kecil', text: 'Catatan Getaran Banjir pada laporan terakhir PVMBG' }),
      el('blockquote', { class: 'kutipan' }, lap.getaran_banjir.map(function (k) { return el('p', { text: k }); })),
      el('p', { class: 'kecil', text: (lap.periode || '') + '. Kalimat dikutip apa adanya dari laporan aktivitas. Ikuti rekomendasi PVMBG dan arahan BPBD setempat.' })
    ]);
  }

  function blokKeputusan(res) {
    var list = res.keputusan_publik || [];
    var nomorTerbaru = res.versi ? res.versi.nomor : null;
    var sec = el('section', { class: 'blok-keputusan tidak-cetak', 'aria-labelledby': 'judul-kep' }, [
      el('h2', { id: 'judul-kep', text: res.label_keputusan || 'Keputusan pengelola atau BPBD, bukan informasi PVMBG' })
    ]);
    if (!list.length) {
      sec.appendChild(el('p', { class: 'kosong', text: 'Belum ada keputusan pengelola atau BPBD yang ditampilkan untuk publik.' }));
      return sec;
    }
    sec.appendChild(el('ul', { class: 'daftar-keputusan' }, list.map(function (k) {
      var lama = nomorTerbaru !== null && k.versi_nomor !== nomorTerbaru;
      return el('li', { class: 'keputusan-item' }, [
        el('div', { class: 'keputusan-kepala' }, [
          el('span', { class: 'objek-nama', text: k.objek_nama }),
          el('span', { class: 'tindakan tindakan-' + (k.tindakan || 'x'), text: k.tindakan_label || k.tindakan })
        ]),
        el('p', { class: 'keputusan-meta' }, [
          k.objek_jenis_label || k.objek_jenis || '', ' · Diputuskan ', elWaktu(k.diputuskan_at),
          ' · untuk rekomendasi versi #' + k.versi_nomor
        ]),
        lama ? el('p', { class: 'catatan-versi', text: 'Keputusan ini dibuat untuk versi rekomendasi #' + k.versi_nomor + '. Rekomendasi terbaru adalah versi #' + nomorTerbaru + '.' }) : null
      ]);
    })));
    return sec;
  }

  function blokQr(res) {
    var tombol = el('button', { type: 'button', class: 'tombol tombol-sekunder tidak-cetak', text: 'Cetak untuk ditempel di pos / balai desa' });
    tombol.addEventListener('click', function () { window.print(); });
    return el('section', { class: 'kartu blok-qr', 'aria-labelledby': 'judul-qr' }, [
      el('h2', { id: 'judul-qr', class: 'judul-kecil', text: 'Kode QR halaman ini' }),
      res.qr_url ? el('img', { class: 'qr', src: res.qr_url, alt: 'Kode QR menuju halaman status ' + res.gunung.nama + ' di VULKARA', width: '220', height: '220' }) : null,
      el('p', { class: 'qr-teks', text: 'Pindai untuk melihat status, rekomendasi PVMBG terbaru, dan keputusan pengelola.' }),
      el('p', { class: 'hanya-cetak', text: 'Dicetak: ' + fmtWaktu(new Date().toISOString()) + '. Status dapat berubah sewaktu-waktu; selalu pindai untuk informasi terbaru.' }),
      tombol
    ]);
  }

  function tampil(res) {
    renderSimulasiBanner(res.meta);
    kosongkan(konten);
    var g = res.gunung || {};
    var v = res.versi;
    document.title = (g.nama || 'Gunung') + ' — VULKARA';

    konten.appendChild(el('header', { class: 'judul-gunung' }, [
      el('h1', { text: g.nama || kode }),
      g.wilayah ? el('p', { class: 'wilayah', text: g.wilayah }) : null
    ]));

    var kolom = el('div', { class: 'tata-gunung' });
    var utama = el('div', { class: 'kolom-utama' });
    var samping = el('div', { class: 'kolom-samping' });
    if (v) {
      utama.appendChild(blokStatus(v));
      utama.appendChild(blokRekomendasi(v, res.laporan_terakhir));
      var gb = blokGetaranBanjir(res.laporan_terakhir);
      if (gb) utama.appendChild(gb);
    } else {
      utama.appendChild(el('p', { class: 'kartu kosong tidak-cetak', text: 'Belum ada data status dan rekomendasi untuk gunung ini.' }));
    }
    utama.appendChild(blokKeputusan(res));
    samping.appendChild(blokQr(res));
    kolom.appendChild(utama);
    kolom.appendChild(samping);
    konten.appendChild(kolom);
    renderAtribusi(konten, res.meta, v ? v.published_at : null, v ? v.diperbarui_at : null);
  }

  function muat() {
    if (!kode) {
      kosongkan(konten).appendChild(kotakGalat({ detail: 'Kode gunung tidak disebutkan.' }));
      return;
    }
    kosongkan(konten).appendChild(memuat());
    api('/api/publik/gunung/' + encodeURIComponent(kode)).then(tampil, function (err) {
      kosongkan(konten).appendChild(kotakGalat(err, err.status === 404 ? null : muat));
    });
  }

  muat();
})();
