/* Rantai kabar BPBD ke kecamatan, desa, dan dusun dengan status konfirmasi per simpul. */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var D = window.VULKARA_DATA;
  var el = ui.el;

  function node(n) {
    var s = n.status ? D.statusRantai[n.status] : null;
    var li = el('li', null,
      el('div', { class: 'tree__row' },
        el('span', { class: 'tree__name', text: n.nama }),
        el('span', { class: 'tree__type', text: n.tipe }),
        s && ui.chip(s.text, s.variant)
      )
    );
    if (n.anak.length) li.append(el('ul', null, n.anak.map(function (c) { return node(c); })));
    return li;
  }

  function count(n, status) {
    var c = n.tipe === 'Dusun' && n.status === status ? 1 : 0;
    n.anak.forEach(function (k) { c += count(k, status); });
    return c;
  }

  var summary = document.getElementById('ringkasan-rantai');
  summary.replaceChildren.apply(summary, Object.keys(D.statusRantai).map(function (key) {
    var s = D.statusRantai[key];
    return el('div', { class: 'stat' + (key === 'belum_dibuka' || key === 'butuh_bantuan' ? ' stat--alert' : '') },
      el('div', { class: 'stat__value', text: String(count(D.rantai, key)) }),
      el('div', { class: 'stat__label', text: 'Dusun: ' + s.text.toLowerCase() })
    );
  }));

  document.getElementById('pohon').append(el('ul', { class: 'tree' }, node(D.rantai)));
})();
