(function () {
  'use strict';

  var api = window.VULKARA_API;
  var form = document.getElementById('form-masuk');
  var info = document.getElementById('info-masuk');
  var tombol = form.querySelector('button[type="submit"]');

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var hp = form.elements['nomor-hp'].value.trim();
    var pin = form.elements['pin'].value;
    if (!hp || !pin) {
      info.textContent = 'Isi nomor HP dan PIN.';
      info.classList.remove('hidden');
      return;
    }
    tombol.disabled = true;
    api.post('/api/auth/login', { nomor_hp: hp, pin: pin }).then(function () {
      window.location.replace('petugas/index.html');
    }).catch(function (err) {
      info.textContent = err.message;
      info.classList.remove('hidden');
      form.elements['pin'].value = '';
      tombol.disabled = false;
    });
  });
})();
