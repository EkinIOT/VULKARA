/* Formulir masuk: hanya kerangka tampilan. Tidak ada data yang dikirim ke mana pun. */
(function () {
  'use strict';

  var form = document.getElementById('form-masuk');
  var info = document.getElementById('info-masuk');

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    info.textContent = 'Kerangka tampilan: belum tersambung ke server, jadi tidak ada data yang dikirim.';
    info.classList.remove('hidden');
    form.reset();
  });
})();
