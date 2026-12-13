/* Daftar objek dan pendaftaran objek baru (supervisor). */
'use strict';

(function () {
  var daftar = $('#daftar-objek');
  var filter = $('#filter-gunung');
  var bagianBaru = $('#bagian-daftar-baru');
  var form = $('#form-objek');
  var selGunung = $('#gunung_kode');
  var msg = $('#pesan-objek');
  var elAtribusi = $('#atribusi');
  var pengguna = null;

  function statusObjek(o) {
    if (o.perlu_ditinjau) return el('span', { class: 'tag tag-masalah', text: 'Perlu ditinjau' });
    return el('span', { class: 'tag tag-selesai', text: 'Sudah diputuskan' });
  }

  function barisObjek(o) {
    var k = o.keputusan_terakhir;
    return el('li', { class: 'kartu objek-item' + (o.perlu_ditinjau ? ' objek-perlu' : '') }, [
      el('div', { class: 'kartu-kepala' }, [
        el('h2', { class: 'kartu-judul' }, el('a', { href: 'tinjau.html?objek=' + encodeURIComponent(o.id), text: o.nama })),
        statusObjek(o)
      ]),
      el('p', { class: 'objek-info' }, [
        el('span', { class: 'objek-jenis', text: o.jenis_label || o.jenis || '' }), ' · ',
        (o.gunung && (o.gunung.nama || o.gunung.kode)) || ''
      ]),
      o.keterangan ? el('p', { class: 'keterangan', text: o.keterangan }) : null,
      (o.sungai || (o.lat !== null && o.lat !== undefined)) ? el('p', { class: 'kecil' }, [
        o.sungai ? 'Sungai: ' + o.sungai : '', o.sungai && o.lat !== null && o.lat !== undefined ? ' · ' : '',
        (o.lat !== null && o.lat !== undefined) ? 'Koordinat: ' + o.lat + ', ' + o.lon : ''
      ]) : null,
      isSupervisor(pengguna) ? formLokasi(o) : null,
      el('p', { class: 'kecil' }, k ? [
        'Keputusan terakhir: ', el('strong', { text: k.tindakan_label || k.tindakan }),
        ' (versi #' + k.versi_nomor + ', oleh ' + (k.oleh || '—') + ', ', elWaktu(k.diputuskan_at, true), ')',
        k.tampil_publik ? el('span', { class: 'tag', text: 'tampil publik' }) : null
      ] : 'Belum pernah diputuskan.')
    ]);
  }

  /* Supervisor: ubah sungai dan koordinat objek untuk Jendela lahar. */
  function formLokasi(o) {
    var id = 'lok-' + o.id;
    var sungai = el('input', { id: id + '-sungai', type: 'text', maxlength: '200', value: o.sungai || '' });
    var lat = el('input', { id: id + '-lat', type: 'number', step: '0.000001', min: '-11.5', max: '6.5', value: o.lat !== null && o.lat !== undefined ? o.lat : '' });
    var lon = el('input', { id: id + '-lon', type: 'number', step: '0.000001', min: '94.5', max: '141.5', value: o.lon !== null && o.lon !== undefined ? o.lon : '' });
    var m = el('p', { class: 'pesan', role: 'status', hidden: true });
    var f = el('form', { class: 'formulir', novalidate: true }, [
      el('div', { class: 'bidang' }, [el('label', { for: id + '-sungai', text: 'Nama sungai' }), sungai]),
      el('div', { class: 'bidang' }, [el('label', { for: id + '-lat', text: 'Lintang' }), lat]),
      el('div', { class: 'bidang' }, [el('label', { for: id + '-lon', text: 'Bujur' }), lon]),
      m,
      el('button', { type: 'submit', class: 'tombol tombol-sekunder', text: 'Simpan lokasi' })
    ]);
    f.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var body = { sungai: sungai.value.trim(), lat: lat.value === '' ? null : parseFloat(lat.value), lon: lon.value === '' ? null : parseFloat(lon.value) };
      api('/api/petugas/objek/' + encodeURIComponent(o.id) + '/lokasi', { method: 'POST', body: body }).then(function () {
        pesan(m, 'Tersimpan. Kawasan Rawan Bencana di titik ini dibaca dari MAGMA pada penarikan berikutnya.', 'ok');
      }, function (err) { pesan(m, err.detail, 'galat'); });
    });
    return el('details', { class: 'ubah-lokasi' }, [el('summary', { text: 'Ubah sungai dan koordinat (Jendela lahar)' }), f]);
  }

  function muatObjek() {
    var kode = filter.value;
    kosongkan(daftar).appendChild(memuat());
    var url = '/api/petugas/objek' + (kode ? '?gunung=' + encodeURIComponent(kode) : '');
    return api(url).then(function (res) {
      kosongkan(daftar);
      var items = res.items || [];
      if (!items.length) {
        daftar.appendChild(el('p', { class: 'kosong', text: kode ? 'Belum ada objek terdaftar untuk gunung ini.' : 'Belum ada objek terdaftar.' }));
        return;
      }
      var perlu = items.filter(function (o) { return o.perlu_ditinjau; }).length;
      daftar.appendChild(el('p', { class: 'ringkas', role: 'status' }, [
        items.length + ' objek', perlu ? ', ' : '', perlu ? el('strong', { class: 'teks-masalah', text: perlu + ' perlu ditinjau' }) : null, '.'
      ]));
      daftar.appendChild(el('ul', { class: 'daftar-objek' }, items.map(barisObjek)));
    }, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      kosongkan(daftar).appendChild(kotakGalat(err, muatObjek));
    });
  }

  function isiGunung(res) {
    renderSimulasiBanner(res.meta);
    var items = res.items || [];
    var awal = paramUrl('gunung');
    items.forEach(function (g) {
      filter.appendChild(el('option', { value: g.kode, text: g.nama }));
      selGunung.appendChild(el('option', { value: g.kode, text: g.nama }));
    });
    if (awal && items.some(function (g) { return g.kode === awal; })) {
      filter.value = awal;
      selGunung.value = awal;
    }
    kosongkan(elAtribusi);
    renderAtribusi(elAtribusi, res.meta);
  }

  filter.addEventListener('change', function () {
    var u = new URL(location.href);
    if (filter.value) u.searchParams.set('gunung', filter.value); else u.searchParams.delete('gunung');
    history.replaceState(null, '', u.pathname.split('/').pop() + u.search);
    muatObjek();
  });

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var latV = $('#lat').value, lonV = $('#lon').value;
    var body = {
      gunung_kode: selGunung.value,
      jenis: $('#jenis').value,
      nama: $('#nama').value.trim(),
      keterangan: $('#keterangan').value.trim(),
      sungai: $('#sungai').value.trim(),
      lat: latV === '' ? null : parseFloat(latV),
      lon: lonV === '' ? null : parseFloat(lonV)
    };
    if ((body.lat === null) !== (body.lon === null)) { pesan(msg, 'Isi lintang dan bujur berdua, atau kosongkan keduanya.', 'galat'); return; }
    if (!body.gunung_kode) { pesan(msg, 'Pilih gunung.', 'galat'); selGunung.focus(); return; }
    if (!body.nama) { pesan(msg, 'Nama objek wajib diisi.', 'galat'); $('#nama').focus(); return; }
    var tombol = form.querySelector('button[type="submit"]');
    tombol.disabled = true;
    pesan(msg, 'Mendaftarkan objek…', 'info');
    api('/api/petugas/objek', { method: 'POST', body: body }).then(function (res) {
      tombol.disabled = false;
      var nama = res && res.objek && res.objek.nama ? res.objek.nama : body.nama;
      pesan(msg, 'Objek "' + nama + '" terdaftar dan masuk antrean tinjauan.', 'ok');
      $('#nama').value = '';
      $('#keterangan').value = '';
      $('#sungai').value = '';
      $('#lat').value = '';
      $('#lon').value = '';
      muatObjek();
    }, function (err) {
      tombol.disabled = false;
      if (err.status === 401) { ke(urlMasuk()); return; }
      pesan(msg, err.detail, 'galat');
    });
  });

  requireLogin().then(function (p) {
    pengguna = p;
    if (isSupervisor(pengguna)) bagianBaru.hidden = false;
    api('/api/petugas/gunung').then(isiGunung, function (err) {
      if (err.status === 401) { ke(urlMasuk()); return; }
      daftar.parentNode.insertBefore(kotakGalat(err), daftar);
    }).then(muatObjek);
  }, function (err) {
    kosongkan(daftar).appendChild(kotakGalat(err, function () { location.reload(); }));
  });
})();
