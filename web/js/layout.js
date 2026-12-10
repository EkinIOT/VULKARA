/* Menyusun banner, header, navigasi, dan footer wajib di setiap halaman. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var D = window.VULKARA_DATA;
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

  var banner = el('div', { class: 'banner-contoh', role: 'note',
    text: 'DATA CONTOH. Bukan data MAGMA. Halaman ini baru kerangka tampilan.' });

  var nav = el('nav', { class: 'nav', 'aria-label': 'Navigasi utama' },
    NAV[area].map(function (item) {
      return el('a', { href: item.href, 'aria-current': item.id === page ? 'page' : false, text: item.text });
    })
  );

  var header = el('header', { class: 'site-header' },
    el('div', { class: 'container bar' },
      el('a', { class: 'brand', href: base + 'index.html', 'aria-label': 'VULKARA, ke beranda' },
        el('img', { src: base + 'assets/logo.svg', alt: '', width: 36, height: 36 }),
        el('span', { text: 'VULKARA' })
      ),
      nav
    )
  );

  var latestPublished = D.gunung.reduce(function (a, g) { return g.publishedAt > a ? g.publishedAt : a; }, new Date(0));

  var footer = el('footer', { class: 'site-footer' },
    el('div', { class: 'container' },
      el('p', { class: 'source' },
        el('strong', { text: 'Sumber: ' }), 'MAGMA Indonesia, PVMBG. ',
        el('strong', { text: 'Dipublikasikan: ' }), ui.fmtWib(latestPublished) + '. ',
        el('strong', { text: 'Diperbarui: ' }), ui.fmtWib(D.fetchedAt) + ' (data contoh).'
      ),
      el('p', { text: 'VULKARA bukan kanal peringatan resmi PVMBG. Tidak adanya perubahan status bukan berarti tidak ada bahaya.' }),
      el('p', null, el('small', { text: 'VULKARA, MAGMA API Hackathon 2026.' }))
    )
  );

  body.prepend(skip, banner, header);
  body.append(footer);
})();
