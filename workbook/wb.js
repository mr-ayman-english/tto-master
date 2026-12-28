/* Interactive workbook: book home -> exercise -> marking */
(function () {
  'use strict';
  var LS = window.localStorage;
  var state = { book: null, data: null, ex: null, answers: {}, marked: {}, checked: false, last: 'home' };
  var homeEl, exEl;

  function $(id) { return document.getElementById(id); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]; }); }
  function doneKey(id) { return 'wb.done.' + state.book + '.' + id; }
  function wrKey(id) { return 'wb.wr.' + state.book + '.' + id; }
  function getDone(id) { try { return JSON.parse(LS.getItem(doneKey(id)) || 'null'); } catch (e) { return null; } }

  function build() {
    homeEl = document.createElement('div');
    homeEl.id = 'wbhome';
    exEl = document.createElement('div');
    exEl.id = 'wbex';
    document.body.appendChild(homeEl);
    document.body.appendChild(exEl);
  }

  function bookMeta(id) {
    var b = (window.BOOKS || []).filter(function (x) { return x.id === id; })[0];
    return b || { id: id, title: id, pages: 0 };
  }

  function openBook(id) {
    if (!homeEl) build();
    state.book = id;
    var meta = bookMeta(id);
    homeEl.innerHTML = '<div class="wbhead"><button class="ico" id="wbBack">&#8594;</button>' +
      '<div><div class="t">' + esc(meta.gradeName || meta.title) + '</div>' +
      '<div class="s">التمارين التفاعلية</div></div>' +
      '<button class="ico txt" id="wbPdf">الكتاب</button></div>' +
      '<div class="wbbody" id="wbList"><div style="text-align:center;color:#8C7A72;padding:30px">جارٍ التحميل…</div></div>';
    document.getElementById('lib').classList.add('hidden');
    homeEl.classList.add('on');
    $('wbBack').onclick = function () { closeAll(); };
    $('wbPdf').onclick = function () { if (window.openReader) window.openReader(id, 1, true); };

    // The data carries the build version too: without it the browser's ten-minute http cache
    // can hand an installed app yesterday's exercises after a fix has already shipped.
    var VER = (function () {
      var s = document.querySelector('script[src*="wb.js"]');
      var m = s && /v=(\d+)/.exec(s.src || '');
      return m ? m[1] : '';
    })();
    fetch('workbook/data/' + id + '.json' + (VER ? '?v=' + VER : '')).then(function (r) { return r.json(); }).then(function (d) {
      state.data = d;
      renderList();
    }).catch(function () {
      $('wbList').innerHTML = '<div style="text-align:center;color:#8C5A4A;padding:30px">لا توجد تمارين لهذا الكتاب بعد.</div>';
    });
  }

  function exLabel(id) {
    var m = /^E(\d+)\.(\d+)$/.exec(String(id));
    return m ? ('Exam ' + m[1] + ' \u00b7 Q' + m[2]) : String(id);
  }

  function renderList() {
    var html = '';
    state.data.units.forEach(function (u) {
      html += '<div class="unithead">' + esc(u.name) + ' — ' + esc(u.nameEn) + '</div>';
      var testHead = false;
      u.exercises.forEach(function (ex) {
        var sfx = parseInt(String(ex.id).split('.')[1], 10);
        if (!testHead && sfx >= 20 && /^\d+\./.test(String(ex.id))) {
          testHead = true;
          html += '<div class="unithead sub">اختبار الوحدة</div>';
        }
        var done = getDone(ex.id);
        var isStudy = ex.type === 'study';
        var right = (done && done.study) ? '<span class="score">&#10003;</span>'
                  : done ? '<span class="score">' + done.score + ' / ' + done.total + '</span>'
                  : '<span class="score todo">' + (isStudy ? 'شرح' : ex.scored ? ex.items.length + ' أسئلة' : 'كتابة') + '</span>';
        html += '<button class="excard" data-ex="' + esc(ex.id) + '">' +
          '<span class="num">' + esc(exLabel(ex.id)) + '</span>' +
          '<span class="mid"><span class="n1" dir="auto">' + esc(ex.titleAr || ex.title) + '</span>' +
          '<span class="n2">صفحة ' + ex.page + '</span></span>' +
          right + '</button>';
      });
    });
    $('wbList').innerHTML = html;
    var btns = $('wbList').querySelectorAll('.excard');
    for (var i = 0; i < btns.length; i++) {
      btns[i].onclick = function () {
        var id = this.getAttribute('data-ex');
        var ex = null;
        state.data.units.forEach(function (u) { u.exercises.forEach(function (e) { if (e.id === id) ex = e; }); });
        if (ex) openExercise(ex);
      };
    }
  }

  function openExercise(ex) {
    state.ex = ex;
    state.answers = {};
    state.marked = {};
    state.checked = false;
    state.last = 'ex';
    homeEl.classList.remove('on');
    exEl.classList.add('on');
    if (ex.type === 'study') return renderStudy(ex);
    if (ex.type === 'open') return renderWriting(ex);

    var html = '<div class="wbhead"><button class="ico" id="exBack">&#8594;</button>' +
      '<div class="hdr"><div class="t" dir="auto">' + esc(ex.titleAr || ex.title) + '</div>' +
      '<div class="s">صفحة ' + ex.page + (ex.marks ? ' · ' + ex.marks + ' درجات' : '') + '</div></div>' +
      '<button class="ico txt" id="exPage">صفحة الكتاب</button></div>' +
      '<div class="wbbody" id="exBody">';

    var PLACEHOLDER = 'مفيش بنود بتتصحح';
    if ((ex.prompt || ex.instr) && String(ex.prompt || ex.instr).indexOf(PLACEHOLDER) === -1) {
      html += '<div class="prompt exinstr" dir="auto">' + esc(ex.prompt || ex.instr) + '</div>';
    }
    if (ex.audio) {
      html += '<div class="audiobar"><button class="play" id="playBtn">&#9654;</button>' +
        '<div><div class="lbl">استمع للتسجيل ثم أجب</div><div class="tm" id="atime">0:00</div></div></div>';
    }
    if (ex.passage) {
      // A passage with a title prints its first line as the heading; a passage that is one
      // paragraph has no title, and rendering all of it as a heading made a whole reading
      // text bold.
      var parts = ex.passage.split('\n');
      var head = parts.length > 1 ? '<h4 dir="auto">' + esc(parts[0]) + '</h4>' : '';
      html += '<div class="passage">' + head + '<p dir="auto">' + esc(parts.slice(parts.length > 1 ? 1 : 0).join('\n')) + '</p></div>';
    }
    if (ex.img) {
      // the exercise's questions are a printed table: show the table itself
      html += '<div class="eximg"><img src="' + esc(ex.img) + '" alt=""></div>';
    }
    if (ex.wordbox && ex.wordbox.length) {
      html += '<div class="wordbox">' + ex.wordbox.map(function (w) { return '<span dir="auto">' + esc(w) + '</span>'; }).join('') + '</div>';
    }
    var picGrid = ex.items.some(function (it) { return it.img; }) &&
                  !ex.items.some(function (it) { return it.wide; });
    if (picGrid) html += '<div class="picgrid">';
    ex.items.forEach(function (it, idx) {
      var numInImg = !!it.img && !!(it.numInImage || ex.numInImage);
      var qpage = it.page || ex.page;
      html += '<div class="q" data-i="' + idx + '"><div class="stem">' + (numInImg ? '' : '<span class="n" dir="ltr">' + it.n + '.</span>') + (it.img ? '' : '<span dir="auto">' + esc(it.stem) + '</span>') + (qpage ? '<button class="qpage" data-page="' + qpage + '">صفحة ' + qpage + '</button>' : '') + '</div>';
      if (it.img) html += '<div class="qimg' + (it.wide ? ' nat' : (ex.type === 'typed' ? (it.stem ? ' line' : ' pic word') : '')) + ((ex.optionsType === 'image' || (it.options && it.options.length)) ? '' : ' stemimg') + '"><img src="' + esc(it.img) + '" alt=""></div>';
      if (ex.type === 'typed' || !(it.options && it.options.length)) {
        // an item with no options of its own is answered by typing, even inside a choice
        // exercise (a listening section can mix both), and must not crash the screen
        html += '<div class="opts typed"><input class="tin" data-i="' + idx + '" dir="auto" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="اكتب الإجابة…" value="' + esc(state.answers[idx] || '') + '"></div>';
      } else {
      html += '<div class="opts' + (ex.type === 'letter' ? ' letters' : (ex.optionsType === 'image' ? ' grid' : '')) + '">';
      if (ex.type === 'tf') {
        ['True', 'False'].forEach(function (label, oi) {
          html += '<button class="opt" data-i="' + idx + '" data-o="' + oi + '"><span class="bub"></span><span dir="auto">' + label + '</span></button>';
        });
      } else if (ex.type === 'letter') {
        it.options.forEach(function (o, oi) {
          html += '<button class="opt lopt" data-i="' + idx + '" data-o="' + oi + '"><span dir="ltr">' + esc(o) + '</span></button>';
        });
      } else if (ex.optionsType === 'image') {
        it.options.forEach(function (o, oi) {
          html += '<button class="opt imgopt" data-i="' + idx + '" data-o="' + oi + '"><img src="' + esc(o) + '" alt=""><span class="bub"></span></button>';
        });
      } else {
        it.options.forEach(function (o, oi) {
          html += '<button class="opt" data-i="' + idx + '" data-o="' + oi + '"><span class="bub"></span><span dir="auto">' + esc(o) + '</span></button>';
        });
      }
      html += '</div>';
      }
      html += '</div>';
    });
    if (picGrid) html += '</div>';
    html += '</div><div class="exbar"><span class="res" id="exres"></span>' +
      '<button class="btn" id="exReset">إعادة</button>' +
      '<button class="btn go" id="exCheck" disabled>تحقق</button></div>';
    if (picGrid) html += '</div>';
    exEl.innerHTML = html;

    $('exBack').onclick = backToList;
    $('exPage').onclick = function () { if (window.openReader) window.openReader(state.book, ex.page, true); };
    $('exCheck').onclick = function () { if (isExam(state.ex)) return submitExam(); check(); };
    if (isExam(ex)) { $('exCheck').textContent = 'سلّم الورقة'; $('exCheck').disabled = false; }
    $('exReset').onclick = function () { openExercise(ex); };
    var qps = exEl.querySelectorAll('.qpage');
    for (var qi2 = 0; qi2 < qps.length; qi2++) {
      qps[qi2].onclick = function (ev) {
        ev.preventDefault();
        var pg = +this.getAttribute('data-page');
        if (pg && window.openReader) window.openReader(state.book, pg, true);
      };
    }
    var opts = exEl.querySelectorAll('.opt');
    for (var i = 0; i < opts.length; i++) {
      opts[i].onclick = function () {
        if (state.checked) return;
        var qi = +this.getAttribute('data-i'), oi = +this.getAttribute('data-o');
        if (state.marked[qi]) return;
        state.answers[qi] = oi;
        var group = exEl.querySelectorAll('.opt[data-i="' + qi + '"]');
        for (var k = 0; k < group.length; k++) group[k].classList.remove('sel');
        this.classList.add('sel');
        markItem(qi);
        updateProgress();
      };
    }
    var tins = exEl.querySelectorAll('.tin');
    for (var t = 0; t < tins.length; t++) {
      tins[t].oninput = function () {
        if (state.checked) return;
        var qi = +this.getAttribute('data-i');
        if (state.marked[qi]) return;
        var v = this.value.trim();
        if (v) state.answers[qi] = this.value; else delete state.answers[qi];
        updateProgress();
      };
      tins[t].onchange = function () { var qi = +this.getAttribute('data-i'); markItem(qi); updateProgress(); };
      tins[t].onblur = function () { var qi = +this.getAttribute('data-i'); markItem(qi); updateProgress(); };
      tins[t].onkeydown = function (e) {
        if (e.key === 'Enter') { e.preventDefault(); var qi = +this.getAttribute('data-i'); markItem(qi); updateProgress(); this.blur(); }
      };
    }
    if (ex.audio) wireAudio(ex);
    updateProgress();
    if (ex.noKey) {
      var cb = $('exCheck');
      cb.textContent = 'تدريب';
      cb.disabled = true;
      $('exres').innerHTML = '<span dir="auto" class="noKeyNote">تدريب — مفيش إجابة مطبوعة للتصحيح</span>';
    }
  }

  function wireAudio(ex) {
    var a = document.createElement('audio');
    a.preload = 'none';
    a.style.display = 'none';
    var bar = document.querySelector('.audiobar');
    if (bar) bar.appendChild(a);
    var btn = $('playBtn'), tm = $('atime');
    var started = false;
    function setSrc() {
      a.src = (window.STREAM_AUDIO && ex.audioUrl) ? ex.audioUrl : ex.audio;
    }
    function retry() {
      tm.textContent = 'جارٍ إعادة المحاولة…';
      btn.innerHTML = '&#9654;';
      setSrc();
      a.load();
    }
    setSrc();
    a.onloadedmetadata = function () {
      if (ex.audioStart) { try { a.currentTime = ex.audioStart; } catch (e) {} }
    };
    btn.onclick = function () {
      if (!a.paused) { a.pause(); btn.innerHTML = '&#9654;'; return; }
      btn.innerHTML = '&#10074;&#10074;';
      if (ex.audioStart && !started) { try { a.currentTime = ex.audioStart; } catch (e) {} }
      a.play().then(function () { started = true; }).catch(function () {
        btn.innerHTML = '&#9654;';
        tm.textContent = 'لا يوجد اتصال — اضغط لإعادة المحاولة';
      });
    };
    tm.onclick = function () { if (a.error || tm.textContent.indexOf('لا يوجد') === 0) retry(); };
    a.ontimeupdate = function () {
      if (ex.audioEnd && a.currentTime >= ex.audioEnd) { a.pause(); btn.innerHTML = '&#9654;'; return; }
      var t = Math.max(0, a.currentTime - (ex.audioStart || 0));
      var s2 = Math.floor(t), m = Math.floor(s2 / 60);
      tm.textContent = m + ':' + ('0' + (s2 % 60)).slice(-2);
    };
    a.onended = function () { btn.innerHTML = '&#9654;'; };
    a.onerror = function () {
      btn.innerHTML = '&#9654;';
      tm.textContent = 'لا يوجد اتصال — اضغط لإعادة المحاولة';
    };
  }

  function updateProgress() {
    if (state.ex.noKey) return;
    var total = state.ex.items.length;
    var markedCount = Object.keys(state.marked).length, rightCount = 0;
    for (var mk in state.marked) { if (state.marked[mk] === 'right') rightCount++; }
    var answered = Object.keys(state.answers).length;
    $('exres').innerHTML = '<span dir="ltr">' + (markedCount ? rightCount : answered) + ' / ' + total + '</span>';
    $('exCheck').disabled = isExam(state.ex) ? false : markedCount < total;
  }

  var OOKA_LINES = ['Well done!', 'Great job!', 'That is right!', 'Nice work!', 'Exactly!', 'Keep it up!'];
  var ookaTurn = 0;

  function isExam(ex) { return /^E\d+\./.test(String(ex.id)); }



  function examName(ex) {
    var m = /^E(\d+)\./.exec(String(ex.id));
    return m ? ('Exam ' + m[1]) : exLabel(ex.id);
  }

  function bookLine() {
    var b = (window.BOOKS || []).filter(function (x) { return x.id === state.book; })[0] || {};
    return (b.title || '') + (b.series ? ' · ' + b.series : '');
  }

  function certificate(ex, score, total) {
    var pct = total ? Math.round(score * 100 / total) : 0;
    var line = pct === 100 ? 'Perfect score! You are a star!'
             : pct >= 50 ? 'Well done! You passed. Keep going!'
             : 'Do not worry. Read the unit again and try once more!';
    return '<div class="cert">' +
      '<div class="cert-t">شهادة نتيجة</div>' +
      '<div class="cert-x" dir="auto">' + esc(examName(ex)) + ' — ' + esc(ex.titleAr || ex.title) + '</div>' +
      '<div class="cert-m">' + score + ' / ' + total + '</div>' +
      '<div class="cert-o" dir="ltr"><img class="ohead" src="workbook/img/ooka.png" alt="Mr. Ooka"><span>Mr. Ooka: ' + esc(line) + '</span></div>' +
      '<div class="cert-b" dir="ltr">' + esc(bookLine()) + '</div>' +
      '</div>';
  }


  function submitExam() {
    var ex = state.ex, score = 0, total = 0;
    ex.items.forEach(function (it, idx) {
      if (it.key == null) return;
      total++;
      var a = state.answers[idx];
      if (typeof it.key === 'number') { if (a === it.key) score++; }
      else {
        var norm = function (t) { return String(t == null ? '' : t).toLowerCase().replace(/[^a-z0-9' ]/g, ' ').replace(/\s+/g, ' ').trim(); };
        if (norm(a) === norm(it.key)) score++;
      }
    });
    state.checked = true;
    try { LS.setItem(doneKey(ex.id), JSON.stringify({ score: score, total: total, t: Date.now() })); } catch (e) {}
    var bar = exEl.querySelector('.exbar'); if (bar) bar.style.display = 'none';
    exEl.querySelector('.wbbody').innerHTML = certificate(ex, score, total) +
      '<div style="text-align:center;margin:14px 0"><button class="btn" id="examBack">رجوع إلى القائمة</button></div>';
    $('examBack').onclick = backToList;
  }



  function balloonAnswer(v) {
    var s = String(v == null ? '' : v);
    if (/\.(png|jpe?g|gif|webp|svg)$/i.test(s)) return '<img class="bimg" src="' + esc(s) + '" alt="">';
    return '<span dir="ltr" style="unicode-bidi:isolate">' + esc(s) + '</span>';
  }

  function unitStudyTitle(ex) {
    var sec = (ex.title || '').toUpperCase();
    var key = /GRAMMAR/.test(sec) ? 'GRAMMAR' : /VOCABULARY/.test(sec) ? 'VOCAB' : /READING/.test(sec) ? 'READING' : '';
    var units = (state.data && state.data.units) || [];
    for (var i = 0; i < units.length; i++) {
      var us = units[i].exercises;
      if (!us.some(function (x) { return x.id === ex.id; })) continue;
      var studies = us.filter(function (x) { return x.type === 'study'; });
      if (!studies.length) return '';
      if (!key) return '';
      var hit = studies.filter(function (x) { return (x.title || '').toUpperCase().indexOf(key) >= 0; })[0];
      if (!hit) return '';
      return hit.titleAr || hit.title || '';
    }
    return '';
  }

  function markItem(idx) {
    var ex = state.ex;
    if (!ex || isExam(ex) || ex.noKey) return;
    if (state.marked[idx]) return;
    var it = ex.items[idx], ans = state.answers[idx];
    if (ans === undefined || ans === null || ans === '') return;
    if (ex.type === 'typed') {
      var inp = exEl.querySelector('.tin[data-i="' + idx + '"]');
      var acc = Array.isArray(it.key) ? it.key : [it.key];
      var norm = function (v) { return String(v == null ? '' : v).toLowerCase().replace(/[\u2019']/g, "'").replace(/[^a-z0-9' ]/g, ' ').replace(/\s+/g, ' ').trim(); };
      var mine = norm(ans), ok = false;
      for (var q = 0; q < acc.length; q++) { if (norm(acc[q]) === mine && mine) { ok = true; break; } }
      if (it.uncertain) {
        state.marked[idx] = 'shown';
        if (inp) {
          inp.classList.add('shown');
          inp.insertAdjacentHTML('afterend', it.noanswer
            ? '<div class="ansnote" dir="auto">مش بيتصحح — مفيش إجابة في مفتاح الكتاب</div>'
            : '<div class="ansnote" dir="auto">الإجابة: <span dir="ltr" style="unicode-bidi:isolate">' + esc(acc[0] || '') + '</span></div>');
        }
        return;
      }
      state.marked[idx] = ok ? 'right' : 'wrong';
      if (inp) { inp.classList.add(ok ? 'right' : 'wrong'); inp.readOnly = true; }
      if (inp) {
        var ref = unitStudyTitle(ex);
        var html = ok
          ? '<div class="balloon ok" dir="auto"><img class="ohead" src="workbook/img/ooka.png" alt="Mr. Ooka"><span class="ooka" dir="ltr">' + esc(OOKA_LINES[(ookaTurn++) % OOKA_LINES.length]) + '</span></div>'
          : '<div class="balloon bad" dir="auto">الإجابة الصحيحة: <span dir="ltr" style="unicode-bidi:isolate">' + esc(acc[0] || '') + '</span>'
            + (ref ? '<br>راجع: ' + esc(ref) : '') + '</div>';
        inp.insertAdjacentHTML('afterend', html);
      }
      return;
    }
    var group = exEl.querySelectorAll('.opt[data-i="' + idx + '"]');
    if (!group.length) return;
    var right = ans === it.key;
    state.marked[idx] = right ? 'right' : 'wrong';
    for (var k = 0; k < group.length; k++) {
      var oi = +group[k].getAttribute('data-o');
      if (oi === it.key) group[k].classList.add('right');
      if (oi === ans && !right) group[k].classList.add('wrong');
      group[k].classList.remove('sel');
      if (oi === it.key) group[k].insertAdjacentHTML('beforeend', '<span class="mark">&#10003;</span>');
      else if (oi === ans && !right) group[k].insertAdjacentHTML('beforeend', '<span class="mark">&#10007;</span>');
    }
    var gref = unitStudyTitle(ex);
    var ghtml = right
      ? '<div class="balloon ok" dir="auto"><img class="ohead" src="workbook/img/ooka.png" alt="Mr. Ooka"><span class="ooka" dir="ltr">' + esc(OOKA_LINES[(ookaTurn++) % OOKA_LINES.length]) + '</span></div>'
      : '<div class="balloon bad" dir="auto">الإجابة الصحيحة: ' + balloonAnswer((it.options && it.options[it.key]) || '') + (gref ? '<br>راجع: ' + esc(gref) : '') + '</div>';
    group[0].parentNode.insertAdjacentHTML('afterend', ghtml);
  }

  function check() {
    var ex = state.ex;
    if (isExam(ex)) return;
    if (ex.noKey) return;
    ex.items.forEach(function (it, idx) { markItem(idx); });
    state.checked = true;
    var total = ex.items.length, score = 0, shownCount = 0;
    ex.items.forEach(function (it, idx) {
      var r = state.marked[idx];
      if (r === 'shown') shownCount++;
      else if (r === 'right') score++;
    });
    $('exres').innerHTML = '<span dir="ltr">' + score + ' / ' + total + '</span>' +
      (shownCount ? '<span class="shownnote">' + shownCount + ' بيتعرض إجابته</span>' : '');
    $('exCheck').disabled = true;
    $('exCheck').textContent = 'النتيجة';
    try { LS.setItem(doneKey(ex.id), JSON.stringify({ score: score, total: total, t: Date.now() })); } catch (e) {}
    exEl.querySelector('#exBody').insertAdjacentHTML('beforeend',
      '<p class="done-note" dir="auto">' + (shownCount
        ? ('اتصحح ' + score + ' من ' + total + '، و' + shownCount + ' بيتعرض إجابته.')
        : (score === total ? 'ممتاز! كل الإجابات صحيحة.' : 'راجع الإجابات الخاطئة بالأحمر.')) + '</p>');
  }

  var STUDY_LABEL = {
    form: 'الصيغة (Form)', examples: 'أمثلة (Examples)', use: 'الاستخدام (Use)',
    rule: 'القاعدة (Rule)', careful: 'خُد بالك (Careful)', note: 'ملاحظة (Note)',
    tip: 'نصيحة امتحان (Exam tip)', skill: 'مهارة القراءة (Reading skill)',
    culture: 'ملاحظة ثقافية (Culture note)', pron: 'النطق (Pronunciation)',
    pattern: 'تعبير مفيد (Useful pattern)', dialogue: 'حوار (Dialogue)', task: 'المطلوب (Task)'
  };

  function renderStudy(ex) {
    var head = '<div class="wbhead"><button class="ico" id="exBack">&#8594;</button>' +
      '<div class="hdr"><div class="t" dir="auto">' + esc(ex.titleAr || ex.title) + '</div>' +
      '<div class="s">صفحة ' + ex.page + ' · شرح من الكتاب</div></div>' +
      '<button class="ico txt" id="exPage">صفحة الكتاب</button></div>';
    var body;
    if (ex.img) {
      // a study screen that is the book's own box: show the box itself
      body = '<div class="wbbody wr"><div class="study">' +
        '<img class="boximg" src="' + esc(ex.img) + '" alt="">' +
        '<button class="btn" id="studyDone" style="margin-top:14px">تم — قرأت الشرح</button></div></div>';
      exEl.innerHTML = head + body;
      $('exBack').onclick = backToList;
      $('exPage').onclick = function () { if (window.openReader) window.openReader(state.book, ex.page, true); };
      $('studyDone').onclick = function () {
        try { LS.setItem(doneKey(ex.id), JSON.stringify({ study: true, t: Date.now() })); } catch (e) {}
        backToList();
      };
      return;
    }
    if (ex.blocks && ex.blocks.length) {
      var LAB = STUDY_LABEL;
      var blocksHtml = ex.blocks.map(function (b) {
        var lines = (b.t || []).map(function (l) { return '<li dir="auto">' + esc(l) + '</li>'; }).join('');
        return '<div class="sblk k-' + esc(b.k || 'note') + '">' +
          '<div class="slab" dir="auto">' + esc(LAB[b.k] || LAB.note) + '</div>' +
          '<ul class="sln">' + lines + '</ul></div>';
      }).join('');
      body = '<div class="wbbody wr"><div class="study">' + blocksHtml + '</div>' +
        '<button class="btn" id="studyDone" style="margin-top:14px">تم — قرأت الشرح</button></div>';
    } else {
      body = '<div class="wbbody wr"><div class="q">' +
        '<div class="prompt" dir="auto">' + esc(ex.prompt || ex.instr || '') + '</div>' +
        '<button class="btn" id="studyDone" style="margin-top:14px">تم — قرأت الشرح</button>' +
        '</div></div>';
    }
    exEl.innerHTML = head + body;
    $('exBack').onclick = backToList;
    $('exPage').onclick = function () { if (window.openReader) window.openReader(state.book, ex.page, true); };
    $('studyDone').onclick = function () {
      try { LS.setItem(doneKey(ex.id), JSON.stringify({ study: true, t: Date.now() })); } catch (e) {}
      backToList();
    };
  }

  function renderWriting(ex) {
    var isWriting = ex.scaffold === 'writing';
    var saved = '';
    try { saved = LS.getItem(wrKey(ex.id)) || ''; } catch (e) {}
    var head = '<div class="wbhead"><button class="ico" id="exBack">&#8594;</button>' +
      '<div class="hdr"><div class="t" dir="auto">' + esc(ex.titleAr || ex.title) + '</div>' +
      '<div class="s">صفحة ' + ex.page + (isWriting ? ' · ' + ex.marks + ' درجات' : '') + '</div></div>' +
      '<button class="ico txt" id="exPage">صفحة الكتاب</button></div>';
    var body = '<div class="wbbody wr">';
    body += '<div class="q"><div class="prompt" dir="auto">' + esc(ex.prompt || ex.instr || '') + '</div>';
    if (!isWriting) {
      body += '<div class="opennote" dir="auto">ده شرح أو تدريب من الكتاب مش بيتصحح آليًا. افتح صفحة الكتاب من فوق.' + '</div>';
      body += '</div></div></div>';
      exEl.innerHTML = head + body;
      $('exBack').onclick = backToList;
      $('exPage').onclick = function () { if (window.openReader) window.openReader(state.book, ex.page, true); };
      return;
    }
    var plan = ex.plan || [];
    var outline = ex.outline || [];
    var sentences = ex.sentences || [];
    body += '<ul class="plan">' + plan.map(function (p) { return '<li dir="auto">' + esc(p) + '</li>'; }).join('') + '</ul>' +
      '<textarea id="wrText" placeholder="اكتب هنا…">' + esc(saved) + '</textarea>' +
      '<div class="wc" id="wc">0 كلمة</div>';
    if (outline.length || sentences.length) {
      body += '<div class="helper">';
      if (outline.length) body += '<h5>مساعدة: مخطط للكتابة</h5><ol>' + outline.map(function (o) { return '<li dir="auto">' + esc(o) + '</li>'; }).join('') + '</ol>';
      if (sentences.length) body += '<h5 style="margin-top:10px">جمل تستخدمها</h5><ul>' + sentences.map(function (s) { return '<li dir="auto">' + esc(s) + '</li>'; }).join('') + '</ul>';
      body += '</div>';
    }
    body += '<div class="opennote">إجابة مفتوحة: لا تُصحح آليًا. راجعها بنفسك أو مع معلمك حسب سلم التقييم في الكتاب.</div>' +
      '</div></div>';
    exEl.innerHTML = head + body;
    $('exBack').onclick = backToList;
    $('exPage').onclick = function () { if (window.openReader) window.openReader(state.book, ex.page, true); };
    var ta = $('wrText'), wc = $('wc');
    function count() {
      var w = ta.value.trim().split(/\s+/).filter(function (x) { return x.length; }).length;
      wc.textContent = w + ' كلمة';
      try { LS.setItem(wrKey(ex.id), ta.value); } catch (e) {}
    }
    ta.addEventListener('input', count);
    count();
  }

  function backToList() {
    exEl.classList.remove('on');
    homeEl.classList.add('on');
    state.last = 'home';
    renderList();
  }

  function closeAll() {
    homeEl.classList.remove('on');
    exEl.classList.remove('on');
    document.getElementById('lib').classList.remove('hidden');
    if (window.__refreshLibrary) window.__refreshLibrary();
  }

  window.WB = {
    openBook: openBook,
    back: function () {
      if (exEl && exEl.classList.contains('on')) { backToList(); return true; }
      if (homeEl && homeEl.classList.contains('on')) { closeAll(); return true; }
      return false;
    },
    resume: function () {
      if (!homeEl) return;
      document.getElementById('lib').classList.add('hidden');
      if (state.last === 'ex' && exEl) { homeEl.classList.remove('on'); exEl.classList.add('on'); }
      else { exEl.classList.remove('on'); homeEl.classList.add('on'); }
    }
  };
})();
