/* VULKARA — utilitas bersama. Tanpa framework, tanpa innerHTML untuk data. */
'use strict';

var SUMBER_BAWAAN = 'MAGMA Indonesia, PVMBG';
var DISCLAIMER_BAWAAN = 'VULKARA bukan kanal peringatan resmi PVMBG. Tidak adanya perubahan status bukan berarti tidak ada bahaya.';
var BATAS_WAKTU_MS = 20000;

/* ---------- DOM ---------- */

/**
 * el('a', {href: 'x', class: 'y', text: 'z'}, [anak...])
 * Atribut `text` diisi lewat textContent. Anak berupa string menjadi text node.
 */
function el(tag, attrs, children) {
  var node = document.createElement(tag);
  if (attrs) {
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === 'text') node.textContent = String(v);
      else if (k === 'class') node.className = v;
      else if (k.slice(0, 2) === 'on') throw new Error('Gunakan addEventListener, bukan ' + k);
      else if (v === true) node.setAttribute(k, '');
      else node.setAttribute(k, String(v));
    });
  }
  tambahAnak(node, children);
  return node;
}

function tambahAnak(node, children) {
  if (children === null || children === undefined) return node;
  if (!Array.isArray(children)) children = [children];
  children.forEach(function (c) {
    if (c === null || c === undefined || c === false) return;
    if (Array.isArray(c)) { tambahAnak(node, c); return; }
    node.appendChild(typeof c === 'string' || typeof c === 'number' ? document.createTextNode(String(c)) : c);
  });
  return node;
}

function kosongkan(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
  return node;
}

function $(sel) { return document.querySelector(sel); }

/* ---------- API ---------- */

function teksGalat(detail, status) {
  if (Array.isArray(detail)) {
    // Galat validasi FastAPI: [{loc, msg, type}, ...]
    return detail.map(function (d) { return d && d.msg ? d.msg : String(d); }).join('; ');
  }
  if (typeof detail === 'string' && detail) return detail;
  if (status === 0) return 'Tidak dapat terhubung ke server. Periksa koneksi Anda lalu coba lagi.';
  if (status === 401) return 'Sesi Anda berakhir. Silakan masuk kembali.';
  if (status === 403) return 'Anda tidak memiliki wewenang untuk tindakan ini.';
  if (status === 404) return 'Data tidak ditemukan.';
  if (status === 429) return 'Terlalu banyak percobaan. Tunggu beberapa menit lalu coba lagi.';
  return 'Terjadi galat pada server (kode ' + status + ').';
}

/**
 * api('/api/...', {method: 'POST', body: {...}}) → Promise<JSON>
 * Gagal → reject {status, detail} (detail selalu string berbahasa Indonesia).
 */
function api(path, opts) {
  opts = opts || {};
  var init = {
    method: opts.method || 'GET',
    credentials: 'same-origin',
    headers: { 'Accept': 'application/json' },
    cache: 'no-store'
  };
  if (opts.body !== undefined) {
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.body);
  }
  var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
  var timer = null;
  if (ctrl) {
    init.signal = ctrl.signal;
    timer = setTimeout(function () { ctrl.abort(); }, BATAS_WAKTU_MS);
  }
  return fetch(path, init).then(function (res) {
    if (timer) clearTimeout(timer);
    return res.text().then(function (txt) {
      var data = null;
      if (txt) { try { data = JSON.parse(txt); } catch (e) { data = null; } }
      if (!res.ok) {
        var err = { status: res.status, detail: teksGalat(data && data.detail, res.status) };
        throw err;
      }
      return data;
    });
  }, function () {
    if (timer) clearTimeout(timer);
    var err = { status: 0, detail: teksGalat(null, 0) };
    throw err;
  });
}

function ke(url) { window.location.href = url; }

function urlMasuk() {
  var here = location.pathname.split('/').pop() + location.search;
  return 'masuk.html?lanjut=' + encodeURIComponent(here);
}

/** Pastikan pengguna masuk; 401 → masuk.html. Mengisi info pengguna & tombol keluar di header staf. */
function requireLogin() {
  return api('/api/auth/saya').then(function (res) {
    var p = res.pengguna;
    var info = $('#info-pengguna');
    if (info) {
      kosongkan(info);
      tambahAnak(info, [el('span', { class: 'pengguna-nama', text: p.nama }), ' · ', labelPeran(p.peran)]);
    }
    return p;
  }, function (err) {
    if (err.status === 401) { ke(urlMasuk()); return new Promise(function () {}); }
    throw err;
  });
}

function labelPeran(peran) {
  return peran === 'supervisor' ? 'Supervisor' : 'Petugas';
}

function isSupervisor(p) { return !!p && p.peran === 'supervisor'; }

function pasangTombolKeluar() {
  var btns = document.querySelectorAll('[data-keluar]');
  Array.prototype.forEach.call(btns, function (b) {
    b.addEventListener('click', function (ev) {
      ev.preventDefault();
      b.disabled = true;
      api('/api/auth/keluar', { method: 'POST', body: {} }).then(function () {
        ke('masuk.html');
      }, function () {
        ke('masuk.html');
      });
    });
  });
}

/* ---------- Waktu ---------- */

var _fmtWIB = null;
function fmtWaktu(iso) {
  if (!iso) return '—';
  var d = new Date(iso);
  if (isNaN(d.getTime())) return String(iso);
  if (!_fmtWIB) {
    _fmtWIB = new Intl.DateTimeFormat('id-ID', { timeZone: 'Asia/Jakarta', dateStyle: 'medium', timeStyle: 'short' });
  }
  return _fmtWIB.format(d) + ' WIB';
}

/** "baru saja", "12 menit lalu", "3 jam lalu", "2 hari lalu" */
function umur(iso) {
  if (!iso) return '';
  var t = new Date(iso).getTime();
  if (isNaN(t)) return '';
  var dtk = Math.round((Date.now() - t) / 1000);
  if (dtk < 0) return 'baru saja';
  if (dtk < 60) return 'baru saja';
  var mnt = Math.floor(dtk / 60);
  if (mnt < 60) return mnt + ' menit lalu';
  var jam = Math.floor(mnt / 60);
  if (jam < 24) return jam + ' jam lalu';
  var hari = Math.floor(jam / 24);
  if (hari < 30) return hari + ' hari lalu';
  var bln = Math.floor(hari / 30);
  if (bln < 12) return bln + ' bulan lalu';
  return Math.floor(hari / 365) + ' tahun lalu';
}

/** <time> dengan waktu WIB + umur relatif. */
function elWaktu(iso, tanpaUmur) {
  if (!iso) return el('span', { class: 'waktu', text: '—' });
  var u = tanpaUmur ? '' : umur(iso);
  return el('time', { datetime: iso, class: 'waktu', title: iso }, [fmtWaktu(iso), u ? el('span', { class: 'umur', text: ' (' + u + ')' }) : null]);
}

/* ---------- Tampilan data bencana ---------- */

/** Lencana level: warna menurut angka, teks selalu level_label apa adanya. */
function levelBadge(level, label) {
  var n = (level === 1 || level === 2 || level === 3 || level === 4) ? level : 0;
  return el('span', { class: 'level level-' + (n || 'x') }, [
    el('span', { class: 'level-titik', 'aria-hidden': 'true' }),
    el('span', { class: 'level-teks', text: label || 'Level tidak tersedia' })
  ]);
}

/**
 * Atribusi wajib: sumber, waktu publikasi & pembaruan, disclaimer.
 * Tampilan daftar: panggil tanpa publishedAt/diperbaruiAt (waktu tercantum per item).
 * null → ditampilkan sebagai "—".
 */
function renderAtribusi(container, meta, publishedAt, diperbaruiAt) {
  meta = meta || {};
  var sim = meta.simulasi === true || meta.mode_data === 'simulasi';
  var box = el('section', { class: 'atribusi' + (sim ? ' atribusi-sim' : ''), 'aria-label': 'Sumber data dan penafian' });
  // Data fiktif tidak boleh diberi sumber "MAGMA Indonesia, PVMBG" (Ketentuan Teknis 8.1; Peraturan 10.6).
  box.appendChild(el('p', { class: 'atribusi-sumber' }, sim
    ? [el('strong', { text: 'Sumber: ' }), 'DATA CONTOH fiktif buatan tim VULKARA. Bukan data MAGMA Indonesia maupun PVMBG; hanya bentuknya yang meniru.']
    : [el('strong', { text: 'Sumber: ' }), meta.sumber || SUMBER_BAWAAN]));
  // Dipanggil dengan 2 argumen pada tampilan daftar: waktu tercantum per gunung.
  if (arguments.length > 2) {
    box.appendChild(el('p', { class: 'atribusi-waktu' }, [
      'Dipublikasikan: ', elWaktu(publishedAt), '. Diperbarui: ', elWaktu(diperbaruiAt), '.'
    ]));
  } else {
    box.appendChild(el('p', { class: 'atribusi-waktu', text: 'Waktu publikasi dan pembaruan tercantum pada masing-masing gunung.' }));
  }
  if (meta.penarik_terakhir_sukses !== undefined) {
    box.appendChild(el('p', { class: 'atribusi-tarik' }, [
      'Data terakhir berhasil ditarik VULKARA: ',
      meta.penarik_terakhir_sukses ? elWaktu(meta.penarik_terakhir_sukses) : 'belum pernah', '.'
    ]));
  }
  box.appendChild(el('p', { class: 'atribusi-disclaimer', text: meta.disclaimer || DISCLAIMER_BAWAAN }));
  if (container) container.appendChild(box);
  return box;
}

/** Peringatan data kedaluwarsa. */
function peringatanKedaluwarsa(diperbaruiAt, tenang) {
  return el('p', { class: 'kedaluwarsa', role: tenang ? null : 'alert' }, [
    el('strong', { text: 'Perhatian: ' }),
    'Data terakhir diperbarui pada ' + fmtWaktu(diperbaruiAt) + ', mungkin bukan yang terbaru.'
  ]);
}

/** Banner SIMULASI tetap di atas layar bila meta.simulasi true. */
function renderSimulasiBanner(meta) {
  var aktif = !!(meta && (meta.simulasi === true || meta.mode_data === 'simulasi'));
  try { sessionStorage.setItem('vulkara_simulasi', aktif ? '1' : '0'); } catch (e) { /* abaikan */ }
  var ada = document.getElementById('banner-simulasi');
  if (!aktif) { if (ada) ada.parentNode.removeChild(ada); return; }
  if (ada) return;
  var b = el('div', { id: 'banner-simulasi', class: 'banner-simulasi', role: 'status' }, [
    el('strong', { text: 'SIMULASI' }), ' — data fiktif untuk latihan/demo, bukan data MAGMA'
  ]);
  document.body.insertBefore(b, document.body.firstChild);
}

/** Tampilkan banner dari status yang terakhir diketahui (halaman tanpa meta). */
function simulasiDariCache() {
  try {
    if (sessionStorage.getItem('vulkara_simulasi') === '1') renderSimulasiBanner({ simulasi: true });
  } catch (e) { /* abaikan */ }
}

/* ---------- Status / pesan ---------- */

function kotakGalat(err, ulang) {
  var box = el('div', { class: 'galat', role: 'alert' }, [
    el('p', { text: (err && err.detail) || 'Terjadi galat.' })
  ]);
  if (ulang) {
    var b = el('button', { type: 'button', class: 'tombol tombol-sekunder', text: 'Coba lagi' });
    b.addEventListener('click', ulang);
    box.appendChild(b);
  }
  return box;
}

function memuat(teks) {
  return el('p', { class: 'memuat', role: 'status', text: teks || 'Memuat data…' });
}

/** Tulis pesan ke wadah aria-live. jenis: 'ok' | 'galat' | 'info' */
function pesan(wadah, teks, jenis) {
  if (!wadah) return;
  wadah.className = 'pesan pesan-' + (jenis || 'info');
  wadah.textContent = teks || '';
  wadah.hidden = !teks;
}

function paramUrl(nama) {
  return new URLSearchParams(location.search).get(nama);
}

/* ---------- Inisialisasi umum ---------- */
document.addEventListener('DOMContentLoaded', function () {
  simulasiDariCache();
  pasangTombolKeluar();
});
