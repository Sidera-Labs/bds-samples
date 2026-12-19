/* Beehive Dance Studio · shared page script (no inline scripts, so the CSP can forbid them) */
(function(){
  var es = (document.documentElement.lang || '').slice(0,2) === 'es';

  /* Forms: no server on the sample site, so they open the parent's email app with the message filled in.
     (At launch these post to the studio's form service / registration software instead.) */
  var TO = 'info@beehivedancestudio.com';
  function val(f, id){ var el = f.querySelector('#' + id); return el ? el.value.trim() : ''; }
  function mailto(subject, lines){
    location.href = 'mailto:' + TO + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(lines.filter(function(x){ return x != null && x !== false; }).join('\n').replace(/\n{3,}/g, '\n\n').trim());
  }
  window.BDS_mailto = mailto;
  [].forEach.call(document.querySelectorAll('form.form'), function(f){
    f.addEventListener('submit', function(e){
      e.preventDefault();
      var name = (val(f, 'fn') + ' ' + val(f, 'ln')).trim();
      mailto(es ? 'Pregunta desde el sitio web: ' + name : 'Website question from ' + name, [
        (es ? 'Nombre: ' : 'Name: ') + name,
        (es ? 'Correo: ' : 'Email: ') + val(f, 'em'),
        val(f, 'ph') && ((es ? 'Teléfono: ' : 'Phone: ') + val(f, 'ph')),
        '', val(f, 'msg')
      ]);
      var s = f.querySelector('.row small');
      if (s) { s.textContent = es ? 'Listo: presione enviar en su aplicación de correo.' : 'Almost done: press send in your email app.'; s.setAttribute('role', 'status'); s.style.fontWeight = '700'; }
    });
  });

  /* Contact page form */
  var cf = document.getElementById('cf');
  if (cf) cf.addEventListener('submit', function(e){
    e.preventDefault();
    mailto(val(cf, 'c-subject') || (es ? 'Pregunta' : 'Question'), [
      (es ? 'Nombre: ' : 'Name: ') + val(cf, 'c-name'),
      (es ? 'Correo: ' : 'Email: ') + val(cf, 'c-email'),
      '', val(cf, 'c-message')
    ]);
    var t = document.getElementById('thanks');
    if (t) t.classList.add('show');
  });

  /* Schedule page style filter */
  var btns = [].slice.call(document.querySelectorAll('.tools button'));
  if (!btns.length) return;
  function apply(f){
    btns.forEach(function(b){ b.setAttribute('aria-pressed', b.dataset.f === f ? 'true' : 'false'); });
    document.querySelectorAll('.cls').forEach(function(c){ c.hidden = f !== 'all' && c.dataset.s.split(' ').indexOf(f) < 0; });
    document.querySelectorAll('.slot').forEach(function(s){
      var any = false;
      s.querySelectorAll('.cell').forEach(function(cell){
        var c = cell.querySelector('.cls');
        var show = c && !c.hidden; if (show) any = true;
        cell.classList.toggle('empty', !show);
      });
      s.hidden = !any;
    });
    document.querySelectorAll('.day').forEach(function(d){
      var vis = d.querySelectorAll('.slot:not([hidden])').length;
      d.querySelector('.none').hidden = vis > 0;
      d.querySelector('.cols').hidden = vis === 0;
    });
  }
  btns.forEach(function(b){ b.addEventListener('click', function(){ apply(b.dataset.f); }); });
  var m = /[?&]style=([a-z]+)/.exec(location.search);
  if (m && btns.some(function(b){ return b.dataset.f === m[1]; })) apply(m[1]);
})();
