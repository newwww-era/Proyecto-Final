(function () {
  var reduce = matchMedia('(prefers-reduced-motion:reduce)').matches;

  /* Avisos: los de éxito se cierran solos, los de error esperan al usuario */
  document.querySelectorAll('.toast').forEach(function (t) {
    var b = t.querySelector('button');
    if (b) b.addEventListener('click', function () { t.remove(); });
    if (!t.classList.contains('error')) setTimeout(function () { t.remove(); }, 6000);
  });

  /* Copiar código */
  document.querySelectorAll('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      navigator.clipboard.writeText(b.dataset.copy).then(function () {
        var o = b.textContent; b.textContent = 'Código copiado';
        setTimeout(function () { b.textContent = o; }, 1800);
      });
    });
  });

  /* Mostrar/ocultar clave */
  document.querySelectorAll('[data-toggle-pass]').forEach(function (b) {
    b.addEventListener('click', function () {
      var i = document.getElementById(b.dataset.togglePass);
      var ver = i.type === 'password'; i.type = ver ? 'text' : 'password';
      b.textContent = ver ? 'Ocultar' : 'Mostrar';
    });
  });

  /* Zonas para soltar archivos */
  document.querySelectorAll('[data-dropzone]').forEach(function (z) {
    var input = z.querySelector('input[type=file]');
    var list = z.parentElement.querySelector('.filelist');
    var files = [];
    function render() {
      list.innerHTML = '';
      files.forEach(function (f, k) {
        var li = document.createElement('li');
        var s = document.createElement('span'); s.textContent = f.name + ' (' + Math.max(1, Math.round(f.size / 1024)) + ' KB)';
        var b = document.createElement('button'); b.type = 'button'; b.className = 'btn-link'; b.textContent = 'Quitar';
        b.setAttribute('aria-label', 'Quitar ' + f.name);
        b.addEventListener('click', function () { files.splice(k, 1); sync(); });
        li.appendChild(s); li.appendChild(b); list.appendChild(li);
      });
      document.dispatchEvent(new CustomEvent('archivos', { detail: files.length }));
    }
    function sync() {
      var dt = new DataTransfer(); files.forEach(function (f) { dt.items.add(f); });
      input.files = dt.files; render();
    }
    input.addEventListener('change', function () { files = files.concat([].slice.call(input.files)); sync(); });
    ['dragenter', 'dragover'].forEach(function (e) { z.addEventListener(e, function (ev) { ev.preventDefault(); z.classList.add('is-over'); }); });
    ['dragleave', 'drop'].forEach(function (e) { z.addEventListener(e, function () { z.classList.remove('is-over'); }); });
    z.addEventListener('drop', function (ev) { ev.preventDefault(); files = files.concat([].slice.call(ev.dataTransfer.files)); sync(); });
  });

  /* Registro en 3 pasos + ticket con los documentos que se necesitan */
  var form = document.getElementById('wizard');
  if (form) {
    var steps = [].slice.call(form.querySelectorAll('.step'));
    var marks = [].slice.call(document.querySelectorAll('.steps li'));
    var data = JSON.parse(document.getElementById('tipos-data').textContent || '{}');
    var sel = form.querySelector('[name=tipo]');
    var nfiles = 0;

    function pintarTicket() {
      var t = data[sel.value];
      document.getElementById('tk-nombre').textContent = t ? t.label : 'Elige un trámite';
      document.getElementById('tk-plazo').textContent = t ? t.plazo + ' días' : '—';
      var ul = document.getElementById('tk-docs'); ul.innerHTML = '';
      if (!t) { ul.innerHTML = '<li class="vacio">Elige un trámite para ver qué documentos debes presentar.</li>'; return; }
      t.docs.forEach(function (d) {
        var li = document.createElement('li');
        li.innerHTML = '<span class="ico">·</span><span></span>'; li.lastChild.textContent = d.nombre; ul.appendChild(li);
      });
    }
    sel.addEventListener('change', pintarTicket); pintarTicket();
    document.addEventListener('archivos', function (e) { nfiles = e.detail; });

    function ir(n) {
      steps.forEach(function (s, k) { s.hidden = k !== n; });
      marks.forEach(function (m, k) {
        m.classList.toggle('is-current', k === n); m.classList.toggle('is-done', k < n);
        m.setAttribute('aria-current', k === n ? 'step' : 'false');
      });
      if (n === 2) resumen();
      var f = steps[n].querySelector('input:not([type=hidden]),select,textarea'); if (f) f.focus({ preventScroll: true });
      window.scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' });
    }
    function valido(n) {
      return [].slice.call(steps[n].querySelectorAll('input,select,textarea')).every(function (c) { return c.reportValidity(); });
    }
    function resumen() {
      var f = form.elements, t = data[f.tipo.value];
      document.getElementById('r-nombre').textContent = f.nombre.value;
      document.getElementById('r-dni').textContent = f.dni.value;
      document.getElementById('r-tipo').textContent = t ? t.label : '';
      var pegado = f.texto_manual.value.trim() ? 1 : 0;
      document.getElementById('r-docs').textContent = (nfiles + pegado) + (nfiles + pegado === 1 ? ' documento' : ' documentos');
      document.getElementById('aviso-docs').hidden = (nfiles + pegado) >= (t ? t.docs.length : 1);
    }
    form.querySelectorAll('[data-next]').forEach(function (b) { b.addEventListener('click', function () { var n = steps.indexOf(b.closest('.step')); if (valido(n)) ir(n + 1); }); });
    form.querySelectorAll('[data-back]').forEach(function (b) { b.addEventListener('click', function () { ir(steps.indexOf(b.closest('.step')) - 1); }); });
    ir(0);
  }

  /* Cola del personal: filtros, búsqueda y ventana de actualización */
  var rows = [].slice.call(document.querySelectorAll('[data-row]'));
  if (rows.length || document.getElementById('cola')) {
    var filtro = 'todos', q = '';
    var vacio = document.getElementById('sin-resultados');
    function aplicar() {
      var n = 0;
      rows.forEach(function (r) {
        var okF = filtro === 'todos' || r.dataset[filtro] === '1';
        var okQ = !q || r.dataset.texto.indexOf(q) > -1;
        r.hidden = !(okF && okQ); if (!r.hidden) n++;
      });
      if (vacio) vacio.hidden = n > 0;
    }
    document.querySelectorAll('[data-filtro]').forEach(function (c) {
      c.addEventListener('click', function () {
        filtro = c.dataset.filtro;
        document.querySelectorAll('[data-filtro]').forEach(function (x) { x.setAttribute('aria-pressed', x === c ? 'true' : 'false'); });
        aplicar();
      });
    });
    var s = document.getElementById('buscar');
    if (s) s.addEventListener('input', function () { q = s.value.trim().toLowerCase(); aplicar(); });

    var dlg = document.getElementById('estado-dialog');
    if (dlg) {
      document.querySelectorAll('[data-abrir]').forEach(function (b) {
        b.addEventListener('click', function () {
          dlg.querySelector('form').action = b.dataset.action;
          dlg.querySelector('[data-codigo]').textContent = b.dataset.codigo;
          dlg.querySelector('select').value = b.dataset.estado;
          dlg.querySelector('textarea').value = '';
          dlg.showModal();
        });
      });
    }
  }
})();
