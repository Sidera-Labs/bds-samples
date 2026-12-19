/* Beehive Dance Studio · Sample 6 · free-week finder and online registration demo.
   Class data comes from classes-data.js (generated from the schedule). Nothing is stored or sent
   anywhere by this script; the final step opens the parent's own email app (mailto). */
(function(){
  var C = window.BDS_CLASSES || [];
  var es = (document.documentElement.lang || '').slice(0,2) === 'es';
  var L = es ? 'es' : 'en';
  var T = es ? {
    days:{mon:'Lunes',tue:'Martes',wed:'Miércoles',thu:'Jueves',fri:'Viernes',sat:'Sábado'},
    none:'No encontramos clases con esos filtros. Pruebe con más estilos o días, o llámenos al (480) 543-8759.',
    pickAge:'Elija la edad de su bailarín para ver las clases.',
    found:function(n){ return n === 1 ? '1 clase para su bailarín' : n + ' clases para su bailarín'; },
    wait:'Lista de espera', level:'La maestra decide el nivel', levelHead:'Clases por nivel: pregúntenos cuál le queda mejor',
    tryIt:'Probar esta clase', join:'Inscribir en esta clase', waitJoin:'Anotar en la lista de espera',
    pickOne:'Elija al menos una clase.', full:'Lleno',
    left:function(n){ return n === 1 ? 'Queda 1 lugar' : 'Quedan ' + n + ' lugares'; },
    fwSubject:'Solicitud de semana gratis', regSubject:'Inscripción en línea',
    with:'con'
  } : {
    days:{mon:'Monday',tue:'Tuesday',wed:'Wednesday',thu:'Thursday',fri:'Friday',sat:'Saturday'},
    none:'No classes match those filters. Try more styles or days, or call us at (480) 543-8759.',
    pickAge:'Choose your dancer\u2019s age to see classes.',
    found:function(n){ return n === 1 ? '1 class for your dancer' : n + ' classes for your dancer'; },
    wait:'Waitlist', level:'Teacher places your dancer', levelHead:'Level classes: ask us which level fits',
    tryIt:'Try this class', join:'Enroll in this class', waitJoin:'Join the waitlist',
    pickOne:'Choose at least one class.', full:'Full',
    left:function(n){ return n === 1 ? '1 spot left' : n + ' spots left'; },
    fwSubject:'Free week request', regSubject:'Online registration',
    with:'with'
  };
  var ORDER = ['mon','tue','wed','thu','fri','sat'];
  /* Live mode: the forms post to the registration app (/app/...), which also reports open spots.
     Opened from a file or without the app, everything falls back to the email-app version. */
  var LIVE = /^https?:$/.test(location.protocol);
  var AV = null;   /* {classId: {capacity, enrolled, waitlist, left}} from /app/api/availability */
  function isWait(c){ return AV && AV[c.id] ? AV[c.id].left === 0 : c.wait; }
  function live(form){ return LIVE && form.hasAttribute('data-live'); }

  function fits(c, age){
    if (c.team) return false;
    if (c.min === null) return age >= 5;            /* level classes: teacher places the dancer */
    return age >= c.min && age <= c.max;
  }
  function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function label(c){ return T.days[c.day] + ' ' + c.start + '\u2013' + c.end + ' \u00b7 ' + c[L].name + ' (' + c[L].studio + ')'; }

  /* Render a list of matching classes with checkboxes into box; returns nothing. */
  function renderList(box, list, actionText, waitText){
    var was = [].map.call(box.querySelectorAll('input:checked'), function(i){ return i.value; });
    box.innerHTML = '';
    var groups = [list.filter(function(c){ return c.min !== null; }), list.filter(function(c){ return c.min === null; })];
    groups.forEach(function(g, gi){
      if (!g.length) return;
      if (gi === 1) box.appendChild(el('h3', 'fw-sub', T.levelHead));
      ORDER.forEach(function(d){
        var day = g.filter(function(c){ return c.day === d; });
        if (!day.length) return;
        var wrap = el('div', 'fw-day'); wrap.appendChild(el('h3', null, T.days[d]));
        day.forEach(function(c){
          var wait = isWait(c), av = AV && AV[c.id];
          var row = el('label', 'fw-cls' + (wait ? ' is-wait' : ''));
          var cb = el('input'); cb.type = 'checkbox'; cb.value = c.id; cb.name = 'cls'; cb.checked = was.indexOf(String(c.id)) >= 0;
          var tx = el('span', 'fw-tx');
          tx.appendChild(el('b', null, c[L].name));
          tx.appendChild(el('span', 'fw-meta', c.start + '\u2013' + c.end + ' \u00b7 ' + c[L].studio + (c.teacher ? ' \u00b7 ' + T.with + ' ' + c.teacher.split(' ')[0] : '') + (c[L].age ? ' \u00b7 ' + c[L].age : '')));
          if (wait) tx.appendChild(el('span', 'fw-flag wl', av ? T.full + ' \u00b7 ' + T.wait : T.wait));
          else if (av && av.left <= 3) tx.appendChild(el('span', 'fw-flag pl', T.left(av.left)));
          if (c.min === null) tx.appendChild(el('span', 'fw-flag pl', T.level));
          tx.appendChild(el('span', 'fw-act', wait ? waitText : actionText));
          row.appendChild(cb); row.appendChild(tx); wrap.appendChild(row);
        });
        box.appendChild(wrap);
      });
    });
  }
  function chosen(form){
    return [].map.call(form.querySelectorAll('input[name=cls]:checked'), function(i){ return C[+i.value]; });
  }
  function v(form, name){ var e = form.querySelector('[name="' + name + '"]'); return e ? e.value.trim() : ''; }

  /* ---------- Free-week finder ---------- */
  var fw = document.getElementById('finder');
  if (fw) {
    var res = document.getElementById('fw-results'), count = document.getElementById('fw-count');
    function update(){
      var age = +v(fw, 'age');
      var styles = [].map.call(fw.querySelectorAll('input[name=style]:checked'), function(i){ return i.value; });
      var days = [].map.call(fw.querySelectorAll('input[name=day]:checked'), function(i){ return i.value; });
      if (!age) { res.innerHTML = ''; count.textContent = T.pickAge; return; }
      var list = C.filter(function(c){
        return fits(c, age) && (!styles.length || c.styles.some(function(s){ return styles.indexOf(s) >= 0; })) && (!days.length || days.indexOf(c.day) >= 0);
      });
      count.textContent = list.length ? T.found(list.length) : T.none;
      renderList(res, list, T.tryIt, T.waitJoin);
    }
    fw.addEventListener('change', function(e){ if (e.target.name !== 'cls') update(); });
    var q = /[?&]age=(\d+)/.exec(location.search); if (q) { var s = fw.querySelector('[name=age]'); if (s) s.value = q[1]; }
    update();
    fw.addEventListener('submit', function(e){
      var picks = chosen(fw), err = document.getElementById('fw-error');
      if (!picks.length) { e.preventDefault(); err.textContent = T.pickOne; err.hidden = false; res.scrollIntoView({behavior:'smooth', block:'start'}); return; }
      err.hidden = true;
      if (!fw.checkValidity()) { e.preventDefault(); fw.reportValidity(); return; }
      if (live(fw)) return;              /* real submit to the registration app */
      e.preventDefault();
      window.BDS_mailto(T.fwSubject + ': ' + v(fw, 'dancer'), [
        (es ? 'Padre/madre: ' : 'Parent: ') + v(fw, 'parent'),
        (es ? 'Correo: ' : 'Email: ') + v(fw, 'email'),
        v(fw, 'phone') && ((es ? 'Teléfono: ' : 'Phone: ') + v(fw, 'phone')),
        (es ? 'Bailarín: ' : 'Dancer: ') + v(fw, 'dancer') + ', ' + (es ? 'edad ' : 'age ') + v(fw, 'age'),
        v(fw, 'week') && ((es ? 'Semana preferida: ' : 'Preferred week: ') + v(fw, 'week')),
        '', es ? 'Clases que queremos probar:' : 'Classes we\u2019d like to try:'
      ].concat(picks.map(function(c){ return '- ' + label(c) + (isWait(c) ? ' [' + T.wait + ']' : ''); }), ['', v(fw, 'notes')]));
      document.getElementById('fw-done').hidden = false;
    });
  }

  /* ---------- Online registration demo ---------- */
  var rg = document.getElementById('reg');
  if (rg) {
    var steps = [].slice.call(rg.querySelectorAll('.rg-step')), bar = [].slice.call(document.querySelectorAll('.rg-progress li'));
    var cur = 0;
    function show(i, quiet){
      cur = i;
      steps.forEach(function(s, k){ s.hidden = k !== i; });
      bar.forEach(function(b, k){ b.classList.toggle('done', k < i); b.classList.toggle('on', k === i); if (k === i) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); });
      if (quiet) return;
      var h = steps[i].querySelector('h2'); if (h) { h.setAttribute('tabindex', '-1'); h.focus({preventScroll:true}); }
      document.getElementById('reg-top').scrollIntoView({behavior:'smooth', block:'start'});
    }
    function ageFrom(dob){
      if (!dob) return 0; var b = new Date(dob + 'T12:00:00'), n = new Date();
      var a = n.getFullYear() - b.getFullYear(); if (n < new Date(n.getFullYear(), b.getMonth(), b.getDate())) a--; return a;
    }
    function valid(step){
      var bad = [].filter.call(step.querySelectorAll('input,select,textarea'), function(i){ return !i.checkValidity(); });
      if (bad.length) { bad[0].reportValidity(); return false; }
      return true;
    }
    function tuition(n){ return {1:40, 2:75, 3:105, 4:135}[n]; }
    function money(n){ return '$' + n.toFixed(2); }
    document.getElementById('rg-list').addEventListener('bds-refresh', function(){ renderClasses(); });
    function renderClasses(){
      var age = ageFrom(v(rg, 'dob'));
      document.getElementById('rg-age').textContent = age ? (es ? 'Edad: ' + age + ' años' : 'Age: ' + age) : '';
      renderList(document.getElementById('rg-list'), C.filter(function(c){ return fits(c, age); }), T.join, T.waitJoin);
    }
    function summary(){
      var picks = chosen(rg), enrolled = picks.filter(function(c){ return !isWait(c); }), n = enrolled.length;
      var t = tuition(n), box = document.getElementById('rg-sum');
      box.innerHTML = '';
      function line(k, val, cls){ var r = el('div', 'rg-line' + (cls ? ' ' + cls : '')); r.appendChild(el('span', null, k)); r.appendChild(el('b', null, val)); box.appendChild(r); }
      picks.forEach(function(c){ line(label(c), isWait(c) ? T.wait : '\u2713'); });
      line(es ? 'Clases por semana' : 'Classes per week', String(n), 'gap');
      line(es ? 'Colegiatura mensual' : 'Monthly tuition', t ? money(t) : (es ? 'Llámenos para el precio' : 'Call us for pricing'));
      line(es ? 'Cuota de inscripción anual (por familia)' : 'Annual registration fee (per family)', money(40));
      line(es ? 'A pagar al inscribirse' : 'Due when you register', t ? money(t + 40) : money(40) + ' + ' + (es ? 'colegiatura' : 'tuition'), 'total');
      return {picks:picks, n:n, t:t};
    }
    rg.addEventListener('click', function(e){
      var b = e.target.closest('[data-go]'); if (!b) return;
      var to = b.getAttribute('data-go');
      if (to === 'next') {
        if (!valid(steps[cur])) return;
        if (cur === 1) renderClasses();
        if (cur === 2) { if (!chosen(rg).length) { var er = document.getElementById('rg-error'); er.textContent = T.pickOne; er.hidden = false; return; } document.getElementById('rg-error').hidden = true; summary(); }
        show(cur + 1);
      } else if (to === 'back') show(cur - 1);
    });
    rg.addEventListener('submit', function(e){
      if (!valid(steps[cur])) { e.preventDefault(); return; }
      if (live(rg)) return;              /* real submit to the registration app */
      e.preventDefault();
      var s = summary(), photo = rg.querySelector('input[name=photo]:checked');
      window.BDS_mailto(T.regSubject + ': ' + v(rg, 'dancer'), [
        es ? '--- Familia ---' : '--- Family ---',
        (es ? 'Padre/madre: ' : 'Parent: ') + v(rg, 'parent'), (es ? 'Correo: ' : 'Email: ') + v(rg, 'email'), (es ? 'Teléfono: ' : 'Phone: ') + v(rg, 'phone'),
        (es ? 'Contacto de emergencia: ' : 'Emergency contact: ') + v(rg, 'emer') + ' ' + v(rg, 'emerphone'),
        '', es ? '--- Bailarín ---' : '--- Dancer ---',
        (es ? 'Nombre: ' : 'Name: ') + v(rg, 'dancer'), (es ? 'Fecha de nacimiento: ' : 'Date of birth: ') + v(rg, 'dob'),
        v(rg, 'medical') && ((es ? 'Notas médicas: ' : 'Medical notes: ') + v(rg, 'medical')),
        '', es ? '--- Clases ---' : '--- Classes ---'
      ].concat(s.picks.map(function(c){ return '- ' + label(c) + (isWait(c) ? ' [' + T.wait + ']' : ''); }), [
        (es ? 'Colegiatura mensual: ' : 'Monthly tuition: ') + (s.t ? money(s.t) : '?'),
        '', es ? '--- Acuerdos ---' : '--- Agreements ---',
        (es ? 'Políticas de matrícula aceptadas: sí' : 'Tuition & policies accepted: yes'),
        (es ? 'Exención de responsabilidad aceptada: sí' : 'Liability waiver accepted: yes'),
        (es ? 'Autorización de fotos y video: ' : 'Photo & video release: ') + (photo ? photo.getAttribute('data-say') : ''),
        (es ? 'Firma: ' : 'Signature: ') + v(rg, 'sign') + ' \u00b7 ' + new Date().toLocaleDateString(es ? 'es-MX' : 'en-US')
      ]));
      steps.forEach(function(st){ st.hidden = true; });
      document.getElementById('rg-done').hidden = false;
      bar.forEach(function(b){ b.classList.add('done'); b.classList.remove('on'); });
      document.getElementById('reg-top').scrollIntoView({behavior:'smooth', block:'start'});
    });
    show(0, true);
  }

  /* Live open-spot counts (prototype app). Failure just leaves the schedule's own waitlist marks. */
  if (LIVE && (fw || rg) && window.fetch) {
    fetch('/app/api/availability', {credentials:'same-origin'}).then(function(r){ return r.ok ? r.json() : null; }).then(function(d){
      if (!d) return;
      AV = d;
      if (fw) fw.dispatchEvent(new Event('change'));
      if (rg && document.getElementById('rg-list').children.length) document.getElementById('rg-list').dispatchEvent(new Event('bds-refresh'));
    }).catch(function(){});
  }
})();
