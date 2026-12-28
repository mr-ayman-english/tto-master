/* TTO Master reader */
(function () {
  'use strict';

  var LS = window.localStorage;
  var GAP = 22;

  var libEl = document.getElementById('lib');
  var libListEl = document.getElementById('liblist');
  var libFootEl = document.getElementById('libfoot');
  var readerEl = document.getElementById('reader');
  var pagesEl = document.getElementById('pages');
  var scrollEl = document.getElementById('scroll');
  var pagenoEl = document.getElementById('pageno');
  var titleEl = document.getElementById('rtitle');
  var jumpEl = document.getElementById('jump');
  var loadingEl = document.getElementById('loading');
  var loadtxtEl = document.getElementById('loadtxt');

  if (window.pdfjsLib && pdfjsLib.GlobalWorkerOptions) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = 'pdfjs/pdf.worker.js';
  }

  var BOOKS = window.BOOKS || [];
  var doc = null, book = null, numPages = 0;
  var aspect = 1.4142, H = 0, zoom = 1;
  var current = 1, rendered = {}, pending = {}, chain = Promise.resolve();
  var saveTimer = null, isOpen = false;

  function pkey(id) { return 'tto.pos.' + id; }
  function getProgress(id) {
    try { return JSON.parse(LS.getItem(pkey(id)) || 'null'); } catch (e) { return null; }
  }
  function saveProgress() {
    if (!book || !numPages) return;
    var st = scrollEl.scrollTop;
    var page = Math.floor(st / (H + GAP)) + 1;
    if (page < 1) page = 1;
    if (page > numPages) page = numPages;
    var ratio = (st - (page - 1) * (H + GAP)) / (H || 1);
    if (ratio < 0) ratio = 0;
    if (ratio > 1) ratio = 1;
    try {
      LS.setItem(pkey(book.id), JSON.stringify({ page: page, ratio: ratio, t: Date.now() }));
      LS.setItem('tto.last', book.id);
    } catch (e) {}
  }
  function scheduleSave() {
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(saveProgress, 700);
  }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c];
    });
  }

  var view = 'home';
  var curSem = 0;

  function setHead(html) { document.querySelector('.libhead').innerHTML = html; }

  function semName(s) { return s === 1 ? 'الفصل الدراسي الأول' : 'الفصل الدراسي الثاني'; }

  function lastRead() {
    var id = null;
    try { id = LS.getItem('tto.last'); } catch (e) {}
    if (!id) return null;
    var b = BOOKS.filter(function (x) { return x.id === id; })[0];
    var p = getProgress(id);
    return (b && p) ? { book: b, pos: p } : null;
  }

  // A book opens straight from the network. Keeping it on the device is the reader's choice,
  // and the button says how big that choice is before it is made.
  function mb(bytes) { return (Math.round(bytes / 104857.6) / 10).toFixed(1); }

  function offlineLabel(id) {
    var a = (window.BOOK_ASSETS || {})[id];
    if (!a) return '';
    var saved = false;
    try { saved = !!LS.getItem('tto.off.' + id); } catch (e) {}
    return '<button class="offbtn' + (saved ? ' on' : '') + '" data-off="' + esc(id) + '">' +
      (saved ? 'محفوظ على الجهاز · ' + mb(a.bytes) + ' ميجابايت · حذف'
             : 'تحميل للاستخدام بدون إنترنت · ' + mb(a.bytes) + ' ميجابايت') + '</button>';
  }

  function bookCard(b) {
    var p = getProgress(b.id);
    return '<div class="cardwrap">' +
      '<button class="card" data-id="' + esc(b.id) + '">' +
      '<span class="gname2">' + esc(b.gradeName) + '</span>' +
      '<span class="title">' + esc(b.title) + '</span>' +
      '<span class="meta"><span class="ser">' + esc(b.series || '') + '</span><span>' + b.pages + ' صفحة</span></span>' +
      (p ? '<span class="resume">متابعة من صفحة ' + p.page + '</span>'
         : '<span class="resume start">ابدأ القراءة</span>') +
      '</button>' + offlineLabel(b.id) + '</div>';
  }

  function refreshOffline(id, text, cls) {
    var b = libListEl.querySelector('.offbtn[data-off="' + id + '"]');
    if (!b) return;
    if (text) { b.textContent = text; }
    if (cls !== undefined) { b.className = cls; }
  }

  if (navigator.serviceWorker) {
    navigator.serviceWorker.addEventListener('message', function (e) {
      var d = e.data || {};
      if (d.type === 'tto-progress') {
        refreshOffline(d.id, 'جارٍ التحميل… ' + Math.round(d.done * 100 / d.total) + '%', 'offbtn busy');
      } else if (d.type === 'tto-cached') {
        try { LS.setItem('tto.off.' + d.id, String(Date.now())); } catch (err) {}
        var a = (window.BOOK_ASSETS || {})[d.id] || {bytes: 0};
        refreshOffline(d.id, 'محفوظ على الجهاز · ' + mb(a.bytes) + ' ميجابايت · حذف', 'offbtn on');
      } else if (d.type === 'tto-dropped') {
        var a2 = (window.BOOK_ASSETS || {})[d.id] || {bytes: 0};
        refreshOffline(d.id, 'تحميل للاستخدام بدون إنترنت · ' + mb(a2.bytes) + ' ميجابايت', 'offbtn');
      }
    });
  }

  function wireOffline() {
    var btns = libListEl.querySelectorAll('.offbtn');
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener('click', function (ev) {
        ev.stopPropagation();
        var id = this.getAttribute('data-off');
        var a = (window.BOOK_ASSETS || {})[id];
        if (!a || !navigator.serviceWorker || !navigator.serviceWorker.controller) return;
        var saved = false;
        try { saved = !!LS.getItem('tto.off.' + id); } catch (e) {}
        if (saved) {
          navigator.serviceWorker.controller.postMessage({type: 'tto-drop', id: id, files: a.files});
          try { LS.removeItem('tto.off.' + id); } catch (e) {}
          this.className = 'offbtn';
          this.textContent = 'تحميل للاستخدام بدون إنترنت · ' + mb(a.bytes) + ' ميجابايت';
          return;
        }
        this.className = 'offbtn busy';
        this.textContent = 'جارٍ التحميل…';
        navigator.serviceWorker.controller.postMessage({type: 'tto-cache', id: id, files: a.files});
      });
    }
  }

  function wireCards() {
    var cards = libListEl.querySelectorAll('.card');
    for (var i = 0; i < cards.length; i++) {
      cards[i].addEventListener('click', function () {
        var id = this.getAttribute('data-id');
        if (window.WB) { WB.openBook(id); } else { openBook(id); }
      });
    }
    var sems = libListEl.querySelectorAll('.semcard');
    for (var j = 0; j < sems.length; j++) {
      sems[j].addEventListener('click', function () { renderSemester(parseInt(this.getAttribute('data-sem'), 10)); });
    }
    var hb = document.getElementById('semhome');
    if (hb) hb.addEventListener('click', renderHome);
  }

  function renderHome() {
    view = 'home';
    curSem = 0;
    setHead('<div class="brand">TTO Master</div><div class="brandsub">مذكرات اللغة الإنجليزية &middot; أ. أيمن ممدوح</div>');
    var html = '';
    var lr = lastRead();
    if (lr) {
      html += '<button class="card continue" data-id="' + esc(lr.book.id) + '">' +
        '<span class="gname2">متابعة القراءة</span>' +
        '<span class="title">' + esc(lr.book.gradeName) + ' &middot; ' + esc(lr.book.title) + '</span>' +
        '<span class="meta"><span>' + semName(lr.book.sem) + '</span><span>صفحة ' + lr.pos.page + ' من ' + lr.book.pages + '</span></span>' +
        '<span class="resume start">أكمل من صفحة ' + lr.pos.page + '</span></button>';
    }
    [1, 2].forEach(function (s) {
      var list = BOOKS.filter(function (b) { return b.sem === s; }).sort(function (a, b) { return a.grade - b.grade; });
      if (!list.length) return;
      var chips = list.map(function (b) { return '<span class="chip">' + b.grade + '</span>'; }).join('');
      html += '<button class="semcard" data-sem="' + s + '">' +
        '<span class="semname">' + semName(s) + '</span>' +
        '<span class="semmeta">عدد الكتب: ' + list.length + '</span>' +
        '<span class="chips">' + chips + '</span>' +
        '</button>';
    });
    libListEl.innerHTML = html;
    wireCards();
    wireOffline();
    libFootEl.textContent = window.TRIAL
      ? 'نسخة تجريبية — كتاب واحد للتجربة. بقية الصفوف تُضاف بعد موافقتك.'
      : 'إجمالي الكتب في التطبيق: ' + BOOKS.length;
  }

  function renderSemester(s) {
    view = 'semester';
    curSem = s;
    var list = BOOKS.filter(function (b) { return b.sem === s; }).sort(function (a, b) { return a.grade - b.grade; });
    setHead('<div class="headrow"><button id="semhome" class="ico" aria-label="رجوع">&#8594;</button>' +
      '<div class="headtxt"><div class="brand sm">' + semName(s) + '</div>' +
      '<div class="brandsub">عدد الكتب: ' + list.length + '</div></div></div>');
    var html = '<div class="cards">';
    list.forEach(function (b) { html += bookCard(b); });
    html += '</div>';
    libListEl.innerHTML = html;
    wireCards();
    wireOffline();
    libEl.scrollTop = 0;
  }

  var wbReturn = false;

  function openBook(id, startPage, fromWb) {
    wbReturn = !!fromWb;
    var b = BOOKS.filter(function (x) { return x.id === id; })[0];
    if (!b) return;
    book = b;
    isOpen = true;
    libEl.classList.add('hidden');
    readerEl.classList.remove('hidden');
    readerEl.classList.remove('immersive');
    var _wbx = document.getElementById('wbex'), _wbh = document.getElementById('wbhome');
    if (_wbx) _wbx.classList.remove('on');
    if (_wbh) _wbh.classList.remove('on');
    titleEl.textContent = b.short || b.title;
    pagenoEl.textContent = '...';
    pagesEl.innerHTML = '';
    pagesEl.style.width = '100%';
    zoom = 1;
    rendered = {}; pending = {}; chain = Promise.resolve();
    current = 1; numPages = 0;
    scrollEl.scrollTop = 0;
    loadingEl.classList.remove('hidden');
    loadtxtEl.textContent = 'جارٍ فتح الكتاب…';

    var task = pdfjsLib.getDocument({
      url: b.file,
      standardFontDataUrl: 'pdfjs/standard_fonts/',
      progressCallback: function (p) {
        if (p && p.total) {
          var pc = Math.round(p.loaded / p.total * 100);
          if (pc > 0 && pc < 100) loadtxtEl.textContent = 'جارٍ فتح الكتاب… ' + pc + '%';
        }
      }
    });

    task.promise.then(function (d) {
      doc = d;
      numPages = d.numPages;
      return d.getPage(1);
    }).then(function (p1) {
      var vp = p1.getViewport({ scale: 1 });
      aspect = vp.height / vp.width;
      buildPlaceholders();
      loadingEl.classList.add('hidden');
      var pos = startPage ? { page: startPage, ratio: 0 } : getProgress(b.id);
      goToPage(pos ? Math.min(pos.page, numPages) : 1, pos ? pos.ratio : 0);
    }).catch(function (err) {
      loadingEl.classList.add('hidden');
      pagesEl.innerHTML = '<div class="err">تعذر فتح الكتاب.<br><small>' +
        esc(err && err.message ? err.message : String(err)) + '</small></div>';
    });
  }

  function buildPlaceholders() {
    var html = '';
    for (var i = 1; i <= numPages; i++) {
      html += '<div class="page" id="pg' + i + '" data-p="' + i + '"><div class="pnum">' + i + '</div></div>';
    }
    pagesEl.innerHTML = html;
    layoutPages();
  }

  function layoutPages() {
    var w = pagesEl.clientWidth;
    if (!w) w = window.innerWidth;
    H = Math.round(w * aspect);
    var els = pagesEl.children;
    for (var i = 0; i < els.length; i++) {
      els[i].style.height = H + 'px';
      els[i].style.marginBottom = GAP + 'px';
    }
  }

  function pageTop(n) { return (n - 1) * (H + GAP); }

  function goToPage(n, ratio) {
    if (!numPages) return;
    if (n < 1) n = 1;
    if (n > numPages) n = numPages;
    var top = pageTop(n) + (ratio || 0) * H;
    scrollEl.scrollTop = Math.max(0, top);
    onScroll();
  }

  function onScroll() {
    if (!numPages || !H) return;
    var st = scrollEl.scrollTop;
    var idx = Math.floor(st / (H + GAP)) + 1;
    if (idx < 1) idx = 1;
    if (idx > numPages) idx = numPages;
    if (idx !== current) {
      current = idx;
      pagenoEl.textContent = idx + ' من ' + numPages;
      if (document.activeElement !== jumpEl) jumpEl.value = idx;
    } else if (pagenoEl.textContent === '...') {
      pagenoEl.textContent = idx + ' من ' + numPages;
    }
    for (var p = idx - 1; p <= idx + 2; p++) {
      if (p >= 1 && p <= numPages) renderPage(p);
    }
    for (var k in rendered) {
      if (rendered[k] && Math.abs(parseInt(k, 10) - idx) > 6) unload(parseInt(k, 10));
    }
    scheduleSave();
  }

  function unload(n) {
    if (!rendered[n]) return;
    var el = document.getElementById('pg' + n);
    if (el) {
      var c = el.querySelector('canvas');
      if (c) { c.width = 0; c.height = 0; el.removeChild(c); }
    }
    rendered[n] = false;
  }

  function clearAll() {
    for (var k in rendered) { if (rendered[k]) unload(parseInt(k, 10)); }
    rendered = {};
  }

  function renderPage(n) {
    if (rendered[n] || pending[n]) return;
    pending[n] = true;
    chain = chain.then(function () { return doRender(n); }).catch(function () {}).then(function () {
      pending[n] = false;
    });
  }

  function doRender(n) {
    if (!doc || rendered[n]) return Promise.resolve();
    if (Math.abs(n - current) > 4) return Promise.resolve();
    var el = document.getElementById('pg' + n);
    if (!el) return Promise.resolve();
    return doc.getPage(n).then(function (page) {
      if (rendered[n] || Math.abs(n - current) > 6) return;
      var w = pagesEl.clientWidth || window.innerWidth;
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var base = page.getViewport({ scale: 1 });
      var scale = (w / base.width) * dpr;
      var vp = page.getViewport({ scale: scale });
      var canvas = document.createElement('canvas');
      canvas.width = Math.floor(vp.width);
      canvas.height = Math.floor(vp.height);
      var ctx = canvas.getContext('2d');
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      return page.render({ canvasContext: ctx, viewport: vp }).promise.then(function () {
        if (!document.getElementById('pg' + n)) return;
        var old = el.querySelector('canvas');
        if (old) el.removeChild(old);
        el.insertBefore(canvas, el.firstChild);
        rendered[n] = true;
        page.cleanup();
      });
    });
  }

  function setZoom(z) {
    if (!numPages || !H) return;
    var nz = Math.round(Math.max(1, Math.min(2.8, z)) * 10) / 10;
    if (nz === zoom) return;
    var st = scrollEl.scrollTop;
    var page = Math.floor(st / (H + GAP)) + 1;
    if (page < 1) page = 1;
    var ratio = (st - (page - 1) * (H + GAP)) / (H || 1);
    if (ratio < 0) ratio = 0;
    if (ratio > 1) ratio = 1;
    zoom = nz;
    pagesEl.style.width = (zoom * 100) + '%';
    clearAll();
    layoutPages();
    goToPage(page, ratio);
  }

  function closeBook() {
    saveProgress();
    isOpen = false;
    if (doc && doc.destroy) { try { doc.destroy(); } catch (e) {} }
    doc = null; book = null; numPages = 0; rendered = {}; pending = {};
    pagesEl.innerHTML = '';
    readerEl.classList.add('hidden');
    if (wbReturn && window.WB) { wbReturn = false; WB.resume(); return; }
    libEl.classList.remove('hidden');
    if (curSem) renderSemester(curSem); else renderHome();
  }

  document.getElementById('btnback').addEventListener('click', closeBook);

  document.getElementById('btnprev').addEventListener('click', function () {
    if (H) scrollEl.scrollTop = pageTop(Math.max(1, current - 1));
  });
  document.getElementById('btnnext').addEventListener('click', function () {
    if (H) scrollEl.scrollTop = pageTop(Math.min(numPages, current + 1));
  });
  document.getElementById('btngo').addEventListener('click', function () {
    var v = parseInt(jumpEl.value, 10);
    if (v > 0) { goToPage(v, 0); jumpEl.blur(); }
  });
  jumpEl.addEventListener('keydown', function (e) {
    if (e.keyCode === 13) { document.getElementById('btngo').click(); }
  });
  document.getElementById('zoomin').addEventListener('click', function () { setZoom(zoom + 0.3); });
  document.getElementById('zoomout').addEventListener('click', function () { setZoom(zoom - 0.3); });

  var raf = false;
  scrollEl.addEventListener('scroll', function () {
    if (!raf) {
      raf = true;
      requestAnimationFrame(function () { raf = false; onScroll(); });
    }
  }, { passive: true });

  var tStart = 0, tX = 0, tY = 0;
  scrollEl.addEventListener('touchstart', function (e) {
    var t = e.touches[0];
    tStart = Date.now(); tX = t.clientX; tY = t.clientY;
  }, { passive: true });
  scrollEl.addEventListener('touchend', function (e) {
    var t = e.changedTouches[0];
    var dx = Math.abs(t.clientX - tX), dy = Math.abs(t.clientY - tY);
    if (dx < 10 && dy < 10 && Date.now() - tStart < 350) {
      readerEl.classList.toggle('immersive');
    }
  }, { passive: true });

  window.addEventListener('resize', function () {
    if (!numPages || !isOpen) return;
    var st = scrollEl.scrollTop;
    var page = Math.floor(st / (H + GAP)) + 1;
    var ratio = (st - (page - 1) * (H + GAP)) / (H || 1);
    clearAll();
    layoutPages();
    goToPage(page, ratio);
  });

  window.__appBack = function () {
    if (isOpen) { closeBook(); return true; }
    if (window.WB && WB.back()) { return true; }
    if (view === 'semester') { renderHome(); return true; }
    return false;
  };

  window.openReader = function (id, page, fromWb) { openBook(id, page, fromWb); };
  window.__refreshLibrary = function () { if (curSem) renderSemester(curSem); else renderHome(); };

  renderHome();
  if (location.search.indexOf('open=1') >= 0 && BOOKS.length) {
    setTimeout(function () { openBook(BOOKS[0].id); }, 60);
  }
})();
