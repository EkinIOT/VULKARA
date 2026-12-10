/* Rekam jejak keputusan. Dalam versi sebenarnya log ini hanya bisa ditambah (append-only). */
(function () {
  'use strict';

  var ui = window.VULKARA_UI;
  var D = window.VULKARA_DATA;
  var el = ui.el;
  var body = document.getElementById('isi-audit');

  body.replaceChildren.apply(body, D.audit.map(function (a) {
    return el('tr', null,
      el('td', { text: ui.fmtWib(a.waktu) }),
      el('td', { text: a.pelaku }),
      el('td', null, el('strong', { text: a.objek })),
      el('td', { text: a.versi }),
      el('td', { text: a.tindakan }),
      el('td', { text: a.catatan })
    );
  }));
})();
