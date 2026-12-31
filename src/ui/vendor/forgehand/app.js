/* Forgehand 图形化编程 · 工作区/序列化/代码面板/预览/运行控制
 * 依赖：vendored Blockly 9.3.3 + forgehand/blocks.js；不依赖 CDN、不依赖主页面 JS。
 * 安全：只把工作区 JSON 发给后端；生成与运行都由后端按白名单重做。
 */
(function () {
  'use strict';
  var ws = null, state = null, replayToken = 0, lines = [];
  var $ = function (id) { return document.getElementById(id); };

  function ghApi(path, data) {
    var opts = {headers: {'X-Forgehand-CSRF': '1'}};
    if (data !== undefined) {
      opts.method = 'POST';
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(data);
    }
    return fetch(path, opts).then(function (r) {
      return r.text().then(function (t) {
        var d;
        try { d = JSON.parse(t); } catch (e) { d = {error: t}; }
        if (!r.ok || d.error) throw new Error(d.error || r.status);
        return d;
      });
    });
  }
  function setOutput(text, state) {
    var el = $('ghOut');
    if (el) { el.textContent = String(text || '（无输出）'); el.scrollTop = el.scrollHeight; }
    var st = $('ghOutState');
    if (st) st.textContent = state || '';
  }
  function status(text, bad) {
    var el = $('ghStatus');
    if (el) { el.textContent = text; el.style.color = bad ? 'var(--bad)' : 'var(--mut)'; }
  }
  function workspaceJson() {
    return ws ? Blockly.serialization.workspaces.save(ws) : {blocks: {blocks: []}, variables: []};
  }
  function name() {
    return ($('ghName') && $('ghName').value.trim()) || 'my_project';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
    });
  }

  // ---------------- 代码面板（按行渲染，回放时按 L 号高亮） ----------------
  function setCode(code) {
    lines = String(code || '').split('\n');
    var el = $('ghCode');
    if (!el) return;
    el.innerHTML = lines.map(function (line, i) {
      return '<div class="ghLine" data-line="' + (i + 1) + '">' +
        '<span class="ghNo">' + (i + 1) + '</span>' + esc(line) + '</div>';
    }).join('');
    el.scrollTop = 0;
  }
  function highlight(line) {
    var el = $('ghCode');
    if (!el) return;
    var old = el.querySelector('.ghLine.on');
    if (old) old.classList.remove('on');
    var target = el.querySelector('.ghLine[data-line="' + Number(line || 0) + '"]');
    if (target) {
      target.classList.add('on');
      el.scrollTop = Math.max(0, target.offsetTop - el.clientHeight / 2);
    }
  }
  function previewCode() {
    if (!ws || !window.FH_PYTHON) return;
    try {
      setCode('# 代码预览（积木 → Python）\n' +
        window.FH_PYTHON.workspaceToCode(ws));
    } catch (e) {
      setCode('# 代码预览暂不可用，点「生成代码」看完整代码\n');
    }
  }

  // ---------------- canvas 预览 ----------------
  function canvas() { return $('ghCanvas'); }
  var audioCtx = null;
  function beep() {
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      var osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
      osc.frequency.value = 660; gain.gain.value = 0.06;
      osc.connect(gain); gain.connect(audioCtx.destination);
      osc.start(); osc.stop(audioCtx.currentTime + 0.12);
    } catch (e) {}
  }
  function clearCanvas() {
    var c = canvas();
    if (!c) return;
    var ctx = c.getContext('2d');
    ctx.clearRect(0, 0, c.width, c.height);
    var pane = $('paneGraphical');
    ctx.fillStyle = getComputedStyle(pane || document.body).getPropertyValue('--gh-canvas') || '#ffffff';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.strokeStyle = 'rgba(148,163,184,.18)';
    ctx.beginPath();
    ctx.moveTo(c.width / 2, 0); ctx.lineTo(c.width / 2, c.height);
    ctx.moveTo(0, c.height / 2); ctx.lineTo(c.width, c.height / 2);
    ctx.stroke();
  }
  function draw(actor, trails, say, vars) {
    var c = canvas();
    if (!c) return;
    clearCanvas();
    var ctx = c.getContext('2d'), ox = c.width / 2, oy = c.height / 2;
    ctx.lineWidth = 2;
    trails.forEach(function (t) {
      ctx.strokeStyle = t.color;
      ctx.beginPath();
      ctx.moveTo(ox + t.x1, oy - t.y1);
      ctx.lineTo(ox + t.x2, oy - t.y2);
      ctx.stroke();
    });
    if (actor.visible) {
      ctx.fillStyle = actor.color;
      ctx.beginPath();
      ctx.arc(ox + actor.x, oy - actor.y, Math.max(3, Number(actor.size || 9) / 2), 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 1.5;
      var rad = actor.heading * Math.PI / 180;
      ctx.beginPath();
      ctx.moveTo(ox + actor.x, oy - actor.y);
      ctx.lineTo(ox + actor.x + 16 * Math.cos(rad), oy - actor.y - 16 * Math.sin(rad));
      ctx.stroke();
    }
    if (say) {
      ctx.fillStyle = 'rgba(245,158,11,.92)';
      ctx.fillRect(10, 8, Math.min(c.width - 20, say.length * 13 + 24), 30);
      ctx.fillStyle = '#10131a'; ctx.font = '14px sans-serif';
      ctx.fillText(say.slice(0, 40), 20, 28);
    }
    var keys = Object.keys(vars || {}).slice(0, 4);
    if (keys.length) {
      ctx.fillStyle = getComputedStyle(document.body).getPropertyValue('--mut') || '#98a2b3';
      ctx.font = '12px monospace';
      keys.forEach(function (k, i) {
        ctx.fillText(k + ' = ' + String(vars[k]).slice(0, 18), 10, c.height - 10 - i * 16);
      });
    }
  }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  async function replay(instructions) {
    var token = ++replayToken;
    var actor = {x: 0, y: 0, heading: 0, visible: true, pen: true, size: 9, color: '#f59e0b'};
    var trails = [], say = '', vars = {};
    draw(actor, trails, say, vars);
    for (var i = 0; i < (instructions || []).length; i++) {
      if (token !== replayToken) return;
      var d = instructions[i];
      highlight(d.line);
      if (typeof d.x === 'number') actor.x = d.x;
      if (typeof d.y === 'number') actor.y = d.y;
      if (typeof d.heading === 'number') actor.heading = d.heading;
      if (typeof d.visible === 'boolean') actor.visible = d.visible;
      if (typeof d.color === 'string') actor.color = d.color;
      if (typeof d.pen === 'boolean') actor.pen = d.pen;
      if (typeof d.size === 'number') actor.size = Math.max(2, Math.min(80, d.size));
      if (d.vars && typeof d.vars === 'object') vars = d.vars;
      if (d.op === 'clear') { trails = []; say = ''; }
      if (d.op === 'beep') beep();
      if (d.op === 'move' && actor.pen) {
        var rad = actor.heading * Math.PI / 180;
        var x1 = actor.x - Number(d.steps || 0) * Math.cos(rad);
        var y1 = actor.y - Number(d.steps || 0) * Math.sin(rad);
        trails.push({x1: x1, y1: y1, x2: actor.x, y2: actor.y, color: actor.color});
      } else if (d.op === 'say') say = String(d.text || '');
      else if (d.op === 'finish') say = '运行完成 ✓';
      draw(actor, trails, say, vars);
      await sleep(d.op === 'wait' ? Math.min(Number(d.seconds || 0) * 1000, 1200) : 110);
    }
    status('预览结束 · 共 ' + (instructions || []).length + ' 条指令');
  }

  // ---------------- 示例 / 项目列表 ----------------
  function renderExamples() {
    var el = $('ghExamples');
    if (!el || !state) return;
    el.innerHTML = (state.examples || []).map(function (x) {
      return '<button class="ghChip" data-id="' + esc(x.id) + '" title="' +
        esc(x.description) + '">▶ ' + esc(x.title) + '</button>';
    }).join('');
    Array.prototype.forEach.call(el.querySelectorAll('.ghChip'), function (btn) {
      btn.onclick = function () { loadExample(btn.dataset.id); };
    });
  }
  function renderProjects() {
    var sel = $('ghProjects');
    if (!sel || !state) return;
    sel.innerHTML = '<option value="">已保存项目…</option>' +
      (state.projects || []).map(function (p) {
        return '<option value="' + esc(p.name) + '">' + esc(p.title || p.name) + '</option>';
      }).join('');
  }
  function loadWorkspace(data) {
    if (!ws) return;
    Blockly.serialization.workspaces.load(data, ws);
    previewCode();
  }
  async function loadExample(id) {
    try {
      var d = await ghApi('/api/graphical/example?id=' + encodeURIComponent(id));
      loadWorkspace(d.workspace);
      if ($('ghName')) $('ghName').value = id;
      status('已载入示例：' + d.title + '（点「生成代码」或「运行」）');
    } catch (e) { status('示例加载失败：' + e.message, true); }
  }
  async function refreshState() {
    try {
      state = await ghApi('/api/graphical/state');
      renderExamples();
      renderProjects();
      return state;
    } catch (e) { status('状态加载失败：' + e.message, true); return null; }
  }

  // ---------------- 按钮动作 ----------------
  async function action(name_, extra) {
    var payload = Object.assign({action: name_, name: name()}, extra || {});
    return ghApi('/api/graphical', payload);
  }
  async function generate() {
    status('正在生成代码…');
    try {
      var d = await action('generate', {workspace: workspaceJson()});
      setCode(d.code);
      status('已生成并保存到 ' + d.path);
      await refreshState();
      return d.code;
    } catch (e) { status('生成失败：' + e.message, true); return ''; }
  }
  async function run() {
    if (!ws) return;
    ++replayToken;
    status('正在项目沙箱里运行…');
    var sb = $('ghStop'); if (sb) sb.disabled = false;
    try {
      var d = await action('run', {workspace: workspaceJson()});
      if (d.code) setCode(d.code);
      setOutput((d.stdout || '') + (d.stderr ? ('\n[stderr]\n' + d.stderr) : ''),
        d.timed_out ? '超时已停止' : (d.ok ? '完成' : '失败'));
      await refreshState();
      if (!d.ok && !d.instructions.length) {
        status('运行失败：' + (d.stderr || d.error || d.status || '未知错误'), true);
        return;
      }
      status('运行完成 · 指令 ' + d.instructions.length + ' 条' +
        (d.timed_out ? '（超时，已停止）' : ''));
      replay(d.instructions);
    } catch (e) { status('运行失败：' + e.message, true); }
    finally { if (sb) sb.disabled = true; }
  }
  async function stop() {
    ++replayToken;
    try {
      await ghApi('/api/graphical', {action: 'stop'});
      setOutput('', '已停止');
      status('已停止运行');
      var sb = $('ghStop'); if (sb) sb.disabled = true;
    } catch (e) { status('停止失败：' + e.message, true); }
  }
  async function reset() {
    ++replayToken;
    try {
      await ghApi('/api/graphical', {action: 'reset'});
      clearCanvas(); highlight(0); setOutput('', '');
      status('已重置预览');
    } catch (e) { status('重置失败：' + e.message, true); }
  }
  async function save() {
    try {
      var d = await action('save', {workspace: workspaceJson()});
      setCode(d.code);
      await refreshState();
      status('已保存：' + d.path);
    } catch (e) { status('保存失败：' + e.message, true); }
  }
  async function load() {
    var sel = $('ghProjects');
    var n = sel && sel.value;
    if (!n) { status('先选一个已保存项目', true); return; }
    try {
      var d = await ghApi('/api/graphical/project?name=' + encodeURIComponent(n));
      loadWorkspace(d.workspace);
      if ($('ghName')) $('ghName').value = d.name;
      if (d.code) setCode(d.code);
      status('已加载项目：' + (d.title || d.name));
    } catch (e) { status('加载失败：' + e.message, true); }
  }
  async function del() {
    var n = name();
    if (!window.confirm('删除图形化项目「' + n + '」？')) return;
    try {
      var d = await action('delete', {});
      await refreshState();
      status(d.removed ? '已删除：' + n : '没有找到：' + n);
    } catch (e) { status('删除失败：' + e.message, true); }
  }
  function clearWorkspace() {
    if (!ws) return;
    ws.clear();
    previewCode();
    status('工作区已清空，可从工具箱拖积木进来');
  }

  // ---------------- 初始化（切到「图形化」标签才注入，不影响其它标签） ----------------
  function guide() {
    var el = $('ghGuide');
    if (!el) return;
    var seen = false;
    try { seen = localStorage.getItem('fh.graphical.guide') === '1'; } catch (e) { seen = false; }
    el.style.display = seen ? 'none' : 'flex';
    var btn = $('ghGuideGo');
    if (btn) btn.onclick = function () {
      el.style.display = 'none';
      try { localStorage.setItem('fh.graphical.guide', '1'); } catch (e) { /* 隐私模式忽略 */ }
    };
    var again = $('ghGuideAgain');
    if (again) again.onclick = function () { el.style.display = 'flex'; };
  }
  function setFullscreen(on) {
    document.body.classList.toggle('ghFull', !!on);
    var btn = $('ghFull');
    if (btn) btn.textContent = on ? '退出全屏' : '全屏';
    if (ws && window.Blockly) setTimeout(function () { Blockly.svgResize(ws); }, 30);
  }
  async function copyCode() {
    var el = $('ghCode');
    if (!el) return;
    try { await navigator.clipboard.writeText(el.innerText || el.textContent || '');
      status('代码已复制'); } catch (e) { status('复制失败，请手动选择代码', true); }
  }
  function bindSplitter() {
    var bar = $('ghSplit'), right = document.querySelector('#paneGraphical .ghRight');
    if (!bar || !right) return;
    bar.onmousedown = function (ev) {
      ev.preventDefault();
      var move = function (e) {
        var host = $('paneGraphical').getBoundingClientRect();
        var w = Math.max(260, Math.min(host.width * 0.65, host.right - e.clientX - 8));
        right.style.width = w + 'px';
        if (ws && window.Blockly) Blockly.svgResize(ws);
      }, up = function () {
        document.removeEventListener('mousemove', move);
        document.removeEventListener('mouseup', up);
      };
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
    };
  }
  function bind(name_, fn) {
    var el = $(name_);
    if (el) el.onclick = fn;
  }
  function initGraphical() {
    if (ws) {
      if (window.Blockly) Blockly.svgResize(ws);
      return;
    }
    var host = $('ghBlockly');
    if (!host || typeof Blockly === 'undefined') {
      status('Blockly 静态资源未加载', true);
      return;
    }
    try {
      ws = Blockly.inject(host, {
        toolbox: window.FH_TOOLBOX,
        media: '/static/blockly/media/',
        renderer: 'zelos',
        scrollbars: true, trashcan: true,
        zoom: {controls: true, wheel: true, startScale: 0.9, maxScale: 1.6,
               minScale: 0.4, scaleSpeed: 1.1},
        grid: {spacing: 20, length: 2, colour: '#334155', snap: true}
      });
      ws.addChangeListener(function (e) {
        if (!e.isUiEvent) previewCode();
      });
      // 空白工作区给一个"当启动"帽子块，新手不用自己找。
      if (!ws.getTopBlocks(false).length) {
        var start = ws.newBlock('fh_event_start');
        start.initSvg(); start.render(); start.moveBy(40, 40);
      }
      previewCode();
      clearCanvas();
      if (!document.body.classList.contains('ghFull')) setFullscreen(true);
      guide();
      bind('ghGenerate', generate);
      bind('ghRun', run);
      bind('ghFull', function () { setFullscreen(!document.body.classList.contains('ghFull')); });
      bind('ghCopy', copyCode);
      bind('ghClearOut', function () { setOutput('', ''); });
      bindSplitter();
      var stopBtn = $('ghStop');
      if (stopBtn) stopBtn.disabled = true;
      document.addEventListener('keydown', function (e) {
        var pane = $('paneGraphical');
        if (!pane || !pane.classList.contains('on')) return;
        if (e.key === 'Escape' && document.body.classList.contains('ghFull')) { e.preventDefault(); setFullscreen(false); }
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); }
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); run(); }
      });
      bind('ghStop', stop);
      bind('ghReset', reset);
      bind('ghSave', save);
      bind('ghLoad', load);
      bind('ghDelete', del);
      bind('ghClear', clearWorkspace);
      bind('ghRefresh', refreshState);
      refreshState().then(function (s) {
        if (s && s.examples && s.examples.length && !s.projects.length) {
          status('第一次来？点上方示例，或直接点「运行」');
        }
      });
    } catch (e) {
      status('图形化工作区初始化失败：' + e.message, true);
    }
  }
  window.initGraphical = initGraphical;
})();
