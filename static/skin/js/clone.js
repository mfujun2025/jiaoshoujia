/* 脚手架.cn — 复刻版前端脚本
   一、首页轮播（对应原站 jQuery SuperSlide 的行为：淡入切换 + 左右箭头 + 圆点指示）
   二、产品跑马灯（对应原站 jQuery kxbdMarquee：无缝左滚）
   三、移动端导航展开/收起
   四、站内搜索（/search/）
   五、文章页自动目录
*/
(function () {
  'use strict';

  /* ---------------- 一、首页轮播 ---------------- */
  var slideBox = document.getElementById('slideBox');
  if (slideBox) {
    var items = slideBox.querySelectorAll('.bd li');
    var dots = slideBox.querySelectorAll('.hd ul li');
    var cur = 0;
    var timer = null;
    var DELAY = 5000;

    function show(n) {
      if (!items.length) return;
      cur = (n + items.length) % items.length;
      Array.prototype.forEach.call(items, function (li, i) {
        li.classList.toggle('on', i === cur);
      });
      Array.prototype.forEach.call(dots, function (li, i) {
        li.classList.toggle('on', i === cur);
      });
      // 文案层入场动画
      var ban = slideBox.querySelectorAll('.banimg');
      Array.prototype.forEach.call(ban, function (b, i) {
        b.classList.toggle('on', i === cur);
      });
    }

    function play() {
      stop();
      timer = setInterval(function () { show(cur + 1); }, DELAY);
    }
    function stop() {
      if (timer) { clearInterval(timer); timer = null; }
    }

    var prev = slideBox.querySelector('.prev');
    var next = slideBox.querySelector('.next');
    if (prev) prev.addEventListener('click', function () { show(cur - 1); play(); });
    if (next) next.addEventListener('click', function () { show(cur + 1); play(); });
    Array.prototype.forEach.call(dots, function (dot, i) {
      dot.addEventListener('click', function () { show(i); play(); });
    });

    slideBox.addEventListener('mouseenter', stop);
    slideBox.addEventListener('mouseleave', play);

    // 触摸滑动
    var tx = 0;
    slideBox.addEventListener('touchstart', function (e) {
      tx = e.changedTouches[0].clientX; stop();
    }, { passive: true });
    slideBox.addEventListener('touchend', function (e) {
      var dx = e.changedTouches[0].clientX - tx;
      if (Math.abs(dx) > 40) { show(dx < 0 ? cur + 1 : cur - 1); }
      play();
    }, { passive: true });

    show(0);
    play();
  }

  /* ---------------- 二、产品跑马灯 ---------------- */
  var marquee = document.getElementById('marquee1');
  if (marquee) {
    var list = marquee.querySelector('.qylist');
    if (list && list.children.length > 1) {
      var clone = list.cloneNode(true);
      clone.setAttribute('aria-hidden', 'true');
      // 克隆节点内的链接去掉焦点，避免读屏重复
      Array.prototype.forEach.call(clone.querySelectorAll('a'), function (a) {
        a.setAttribute('tabindex', '-1');
      });
      marquee.appendChild(clone);

      var offset = 0;
      var speed = 0.6;
      var paused = false;
      // 一份列表的宽度；内容为 [列表][克隆]，滚过一份后回到 0，实现无缝衔接
      var W = Math.max(list.scrollWidth, list.offsetWidth);

      function step() {
        if (!paused) {
          offset += speed;
          if (offset >= W) { offset = 0; }
          marquee.scrollLeft = offset;
        }
        requestAnimationFrame(step);
      }
      marquee.addEventListener('mouseenter', function () { paused = true; });
      marquee.addEventListener('mouseleave', function () { paused = false; });
      requestAnimationFrame(step);
    }
  }

  /* ---------------- 三、移动端导航 ---------------- */
  var openbtn = document.querySelector('.openbtn');
  var navr = document.querySelector('.navr');
  var closebtn = document.querySelector('.closebtn');
  if (openbtn && navr) {
    function toggleNav(force) {
      var open = force !== undefined ? force : !navr.classList.contains('open');
      navr.classList.toggle('open', open);
      openbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      document.body.style.overflow = open ? 'hidden' : '';
    }
    openbtn.addEventListener('click', function () { toggleNav(true); });
    if (closebtn) closebtn.addEventListener('click', function () { toggleNav(false); });
    openbtn.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleNav(true); }
    });
  }

  /* ---------------- 四、站内搜索 ---------------- */
  var form = document.getElementById('search-form');
  if (form) {
    var input = document.getElementById('q');
    var statusEl = document.getElementById('search-status');
    var resultsEl = document.getElementById('search-results');
    var emptyEl = document.getElementById('search-empty');
    var hintsEl = document.getElementById('hints');
    var INDEX = [];
    var loaded = false;

    function esc(s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
      });
    }

    function tokenize(q) {
      return String(q || '').toLowerCase().split(/[\s,，、;；]+/).filter(function (t) {
        return t.length > 0;
      });
    }

    function score(item, tokens) {
      var t = (item.t || '').toLowerCase();
      var k = (item.k || '').toLowerCase();
      var d = (item.de || '').toLowerCase();
      var c = (item.cn || '').toLowerCase();
      var b = (item.b || '').toLowerCase();
      var total = 0;
      for (var i = 0; i < tokens.length; i++) {
        var w = tokens[i];
        var s = 0;
        if (t.indexOf(w) > -1) s += 100;
        if (k.indexOf(w) > -1) s += 45;
        if (c.indexOf(w) > -1) s += 25;
        if (d.indexOf(w) > -1) s += 20;
        if (b.indexOf(w) > -1) s += 8;
        if (s === 0) return 0;
        total += s;
      }
      return total;
    }

    function highlight(text, tokens) {
      var out = esc(text);
      tokens.forEach(function (w) {
        if (!w) return;
        var re = new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
        out = out.replace(re, '<mark>$1</mark>');
      });
      return out;
    }

    function snippet(item, tokens) {
      var body = item.b || '';
      var low = body.toLowerCase();
      var pos = -1;
      for (var i = 0; i < tokens.length; i++) {
        var p = low.indexOf(tokens[i]);
        if (p > -1 && (pos === -1 || p < pos)) pos = p;
      }
      if (pos === -1) return item.de || body.slice(0, 90);
      var start = Math.max(0, pos - 40);
      var end = Math.min(body.length, pos + 110);
      return (start > 0 ? '…' : '') + body.slice(start, end) + (end < body.length ? '…' : '');
    }

    function render(q) {
      var tokens = tokenize(q);
      resultsEl.innerHTML = '';
      emptyEl.hidden = true;

      if (!tokens.length) {
        statusEl.textContent = '共收录 ' + INDEX.length + ' 篇资讯，输入关键词开始检索。';
        return;
      }

      var hits = INDEX
        .map(function (it) { return { it: it, s: score(it, tokens) }; })
        .filter(function (h) { return h.s > 0; })
        .sort(function (a, b) { return b.s - a.s || (a.it.d < b.it.d ? 1 : -1); });

      statusEl.textContent = '「' + q + '」找到 ' + hits.length + ' 篇相关资讯。';

      if (!hits.length) {
        emptyEl.hidden = false;
        return;
      }

      resultsEl.innerHTML = hits.map(function (h) {
        var it = h.it;
        return '' +
          '<a class="card" href="/news/industry/' + it.s + '/">' +
            (it.th ? '<span class="card-thumb"><img src="/images/' + it.th + '" alt="" loading="lazy"></span>' : '') +
            '<div class="card-top">' +
              '<span class="card-tag">' + esc(it.cn) + '</span>' +
              '<span class="card-date">' + esc(it.d) + '</span>' +
            '</div>' +
            '<h3>' + highlight(it.t, tokens) + '</h3>' +
            '<p>' + highlight(snippet(it, tokens), tokens) + '</p>' +
            '<div class="card-foot"><span>关键词：' + esc(it.k || '') + '</span>' +
            '<span class="card-more">阅读全文 →</span></div>' +
          '</a>';
      }).join('');
    }

    function runFromUrl() {
      var q = new URLSearchParams(location.search).get('q') || '';
      input.value = q;
      if (loaded) render(q);
    }

    fetch('/search-index.json', { cache: 'no-cache' })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        INDEX = data || [];
        loaded = true;
        runFromUrl();
      })
      .catch(function () {
        statusEl.textContent = '索引加载失败。请刷新页面重试。';
      });

    var timer = null;
    input.addEventListener('input', function () {
      clearTimeout(timer);
      var v = input.value;
      timer = setTimeout(function () {
        var url = v ? '/search/?q=' + encodeURIComponent(v) : '/search/';
        history.replaceState(null, '', url);
        render(v);
      }, 180);
    });

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      render(input.value.trim());
    });

    if (hintsEl) {
      hintsEl.addEventListener('click', function (e) {
        var b = e.target.closest('[data-kw]');
        if (!b) return;
        input.value = b.getAttribute('data-kw');
        history.replaceState(null, '', '/search/?q=' + encodeURIComponent(input.value));
        render(input.value);
        input.focus();
      });
    }

    window.__SCAFFOLD__ = { search: render, index: function () { return INDEX; } };
  }

  /* ---------------- 五、文章页自动目录 ---------------- */
  var body = document.getElementById('article-body');
  var toc = document.getElementById('toc');
  if (body && toc) {
    var hs = body.querySelectorAll('h2');
    if (hs.length >= 3) {
      var list = document.getElementById('toc-list');
      var items2 = [];
      Array.prototype.forEach.call(hs, function (h, i) {
        var id = 'sec-' + (i + 1);
        h.id = id;
        var li = document.createElement('li');
        var a = document.createElement('a');
        a.href = '#' + id;
        a.textContent = h.textContent;
        li.appendChild(a);
        items2.push(li);
      });
      items2.forEach(function (li) { list.appendChild(li); });
      toc.hidden = false;
    }
  }
})();
