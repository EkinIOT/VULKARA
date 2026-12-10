/* Fungsi bantu tampilan. Semua teks data dimasukkan lewat textContent, tidak pernah lewat innerHTML. */
(function (w) {
  'use strict';

  var TZ = 'Asia/Jakarta';
  var ROMAN = ['', 'I', 'II', 'III', 'IV'];
  var dateFmt = new Intl.DateTimeFormat('id-ID', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', hour12: false, timeZone: TZ
  });

  function append(parent, child) {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child)) { child.forEach(function (c) { append(parent, c); }); return; }
    parent.append(child.nodeType ? child : document.createTextNode(String(child)));
  }

  function el(tag, props) {
    var node = document.createElement(tag);
    if (props) {
      Object.keys(props).forEach(function (key) {
        var val = props[key];
        if (val === null || val === undefined || val === false) return;
        if (key === 'class') node.className = val;
        else if (key === 'text') node.textContent = val;
        else if (key.indexOf('on') === 0 && typeof val === 'function') node.addEventListener(key.slice(2), val);
        else node.setAttribute(key, val === true ? '' : String(val));
      });
    }
    for (var i = 2; i < arguments.length; i++) append(node, arguments[i]);
    return node;
  }

  function fmtWib(date) {
    return dateFmt.format(date).replace(/(\d{2})\.(\d{2})/, '$1:$2') + ' WIB';
  }

  function ageText(ms) {
    var m = Math.round(ms / 60000);
    if (m < 1) return 'baru saja';
    if (m < 60) return m + ' menit lalu';
    var h = Math.floor(m / 60), r = m % 60;
    return h + ' jam' + (r ? ' ' + r + ' menit' : '') + ' lalu';
  }

  function levelBadge(level, nama) {
    return el('span', { class: 'level', 'data-level': level },
      el('span', { class: 'level__steps', 'aria-hidden': 'true' }, el('i'), el('i'), el('i'), el('i')),
      el('span', { text: 'Level ' + ROMAN[level] + ' (' + nama + ')' })
    );
  }

  function chip(text, variant) {
    return el('span', { class: 'chip' + (variant ? ' chip--' + variant : ''), text: text });
  }

  function tgl(iso) { return iso ? new Date(iso) : null; }

  w.VULKARA_UI = { el: el, tgl: tgl, fmtWib: fmtWib, ageText: ageText, levelBadge: levelBadge, chip: chip };
})(window);
