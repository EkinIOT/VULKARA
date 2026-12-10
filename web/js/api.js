/* Klien API same-origin. Cookie sesi bersifat HttpOnly, jadi tidak pernah disentuh skrip. */
(function (w) {
  'use strict';

  var area = document.body.dataset.area || 'publik';
  var base = document.body.dataset.base || '';

  function pesan(data, status) {
    if (data && typeof data.detail === 'string') return data.detail;
    if (status === 422) return 'Isian tidak valid. Periksa kembali.';
    if (status === 403) return 'Tidak diizinkan.';
    return 'Terjadi kesalahan (' + status + ').';
  }

  function request(method, path, body) {
    var opts = { method: method, credentials: 'same-origin', headers: {} };
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(path, opts).then(function (r) {
      return r.text().then(function (t) {
        var data = null;
        try { data = t ? JSON.parse(t) : null; } catch (e) { data = null; }
        if (!r.ok) {
          if (r.status === 401 && area === 'petugas') {
            w.location.replace(base + 'masuk.html');
          }
          var err = new Error(pesan(data, r.status));
          err.status = r.status;
          throw err;
        }
        return data;
      });
    }, function () {
      throw new Error('Tidak dapat terhubung ke server.');
    });
  }

  w.VULKARA_API = {
    get: function (p) { return request('GET', p); },
    post: function (p, b) { return request('POST', p, b === undefined ? {} : b); }
  };
})(window);
