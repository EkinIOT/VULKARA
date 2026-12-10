/* Menyusun banner, header, navigasi, dan footer wajib di setiap halaman. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var api = window.VULKARA_API;
  var el = ui.el;
  var body = document.body;
  var area = body.dataset.area || 'publik';
  var page = body.dataset.page || '';
  var base = body.dataset.base || '';

  var NAV = {
    publik: [
      { id: 'beranda', href: base + 'index.html', text: 'Status gunung' },
      { id: 'masuk', href: base + 'masuk.html', text: 'Masuk petugas' }
    ],
    petugas: [
      { id: 'antrean', href: base + 'petugas/index.html', text: 'Antrean tinjau' },
      { id: 'rantai', href: base + 'petugas/rantai-kabar.html', text: 'Rantai kabar' },
      { id: 'jejak', href: base + 'petugas/rekam-jejak.html', text: 'Rekam jejak' },
      { id: 'publik', href: base + 'index.html', text: 'Halaman publik' }
    ]
  };

  var skip = el('a', { class: 'skip-link', href: '#konten', text: 'Lewati ke konten' });
  var bannerSlot = el('div');

  var nav = el('nav', { class: 'nav', 'aria-label': 'Navigasi utama' },
    NAV[area].map(function (item) {
      return el('a', { href: item.href, 'aria-current': item.id === page ? 'page' : false, text: item.text });
    })
  );
  var akun = el('div', { class: 'akun' });

  var header = el('header', { class: 'site-header' },
    el('div', { class: 'container bar' },
      el('a', { class: 'brand', href: base + 'index.html', 'aria-label': 'VULKARA, ke beranda' },
        el('img', { src: base + 'assets/logo.svg', alt: '', width: 36, height: 36 }),
        el('span', { text: 'VULKARA' })
      ),
      nav,
      akun
    )
  );

  var sumber = el('p', { class: 'source' }, el('strong', { text: 'Sumber: ' }), 'MAGMA Indonesia, PVMBG. ', 'Memuat waktu data...');
  var footer = el('footer', { class: 'site-footer' },
    el('div', { class: 'container' },
      sumber,
      el('p', { text: 'VULKARA bukan kanal peringatan resmi PVMBG. Tidak adanya perubahan status bukan berarti tidak ada bahaya.' }),
      el('p', null, el('small', { text: 'VULKARA, MAGMA API Hackathon 2026.' }))
    )
  );

  body.prepend(skip, bannerSlot, header);
  body.append(footer);

  function waktu(iso) { return iso ? ui.fmtWib(new Date(iso)) : 'belum ada'; }

  api.get('/api/publik/meta').then(function (m) {
    sumber.replaceChildren(
      el('strong', { text: 'Sumber: ' }), m.sumber + '. ',
      el('strong', { text: 'Dipublikasikan: ' }), waktu(m.dipublikasikan_terakhir) + '. ',
      el('strong', { text: 'Diperbarui: ' }), waktu(m.dicek_terakhir) + (m.mode === 'mock' ? ' (data simulasi).' : '.')
    );
    if (m.mode === 'mock') {
      bannerSlot.replaceWith(el('div', { class: 'banner-contoh', role: 'note',
        text: 'SIMULASI. Gunung dan rekomendasi di halaman ini fiktif, bukan data MAGMA.' }));
    }
    body.dataset.mode = m.mode;
    document.dispatchEvent(new CustomEvent('vulkara:meta', { detail: m }));
  }).catch(function () {
    sumber.replaceChildren(el('strong', { text: 'Sumber: ' }), 'MAGMA Indonesia, PVMBG. Waktu data tidak dapat dimuat.');
  });

  if (area === 'petugas') {
    api.get('/api/me').then(function (me) {
      akun.replaceChildren(
        el('span', { class: 'akun__nama', text: me.nama + ' (' + me.peran + ')' }),
        el('button', {
          type: 'button', class: 'btn btn--ghost btn--small', text: 'Keluar',
          onclick: function () {
            api.post('/api/auth/logout').then(function () { window.location.replace(base + 'masuk.html'); });
          }
        })
      );
      body.dataset.peran = me.peran;
      document.dispatchEvent(new CustomEvent('vulkara:me', { detail: me }));
    }).catch(function () { /* 401 sudah dialihkan oleh api.js */ });
  }
})();
