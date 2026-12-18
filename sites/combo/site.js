/* Beehive Dance Studio · shared page script (no inline scripts, so the CSP can forbid them) */
(function(){
  var es = (document.documentElement.lang || '').slice(0,2) === 'es';

  /* Footer "Let's get moving" forms are not connected yet: say so instead of doing nothing. */
  [].forEach.call(document.querySelectorAll('form.form'), function(f){
    f.addEventListener('submit', function(e){
      e.preventDefault();
      var s = f.querySelector('.row small');
      if (s) {
        s.textContent = es
          ? 'Este formulario de muestra aún no envía mensajes. Llámenos al (480) 543-8759 o escriba a info@beehivedancestudio.com.'
          : 'This sample form doesn\u2019t send messages yet. Please call (480) 543-8759 or email info@beehivedancestudio.com.';
        s.setAttribute('role', 'status');
        s.style.fontWeight = '700';
      }
    });
  });

  /* Contact page form */
  var cf = document.getElementById('cf');
  if (cf) cf.addEventListener('submit', function(e){
    e.preventDefault();
    var t = document.getElementById('thanks');
    if (t) t.classList.add('show');
    this.reset();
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
