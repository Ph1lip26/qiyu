let _qi=-1,_qd=''
function _qPrev(it){
  const t = String(it.text || '').replace(/\s+/g, ' ').trim();
  let s = t.length > 36 ? t.slice(0, 36) + '…' : t;
  if (it.file && it.file.name) s = '[' + it.file.name + '] ' + s;
  return s || '（空）';
}

function paintQueue(){
  const box = $('queue'); if (!box) return;
  const q = queue() || [];
  if (!q.length){ if(curr())curr().paused=false; box.innerHTML = ''; box.hidden = true; box.style.display = 'none'; _qi = -1; _qd = ''; return; }
  box.hidden = false; box.style.display = '';
  const c = curr(), paused = !!(c && c.paused);
  box.innerHTML = '';
  const bar = el('div', 'row qbar');
  bar.appendChild(el('span', 'qtitle', (paused ? '已暂停 · ' : '进行中 · ') + '队列 ' + q.length + ' 条'));
  bar.appendChild(el('span', 'space'));
  bar.appendChild(button(paused ? '继续' : '暂停', () => {
    const cc = curr(); if (!cc){ toast('没有当前对话'); return; }
    if(_qi>=0)return toast('请先保存或取消编辑');cc.paused = !cc.paused; _qi = -1; _qd = ''; save();
    if (!cc.paused && !busy) advance();
    paintQueue();
  }));
  box.appendChild(bar);

  q.forEach((it, i) => {
    const row = el('div', 'row');
    if (_qi === i && paused){
      const ta = el('textarea', 'qedit');
      ta.value = _qd;
      ta.rows = Math.min(10, Math.max(1, _qd.split('\n').length));
      ta.addEventListener('input', () => { _qd = ta.value; });
      row.appendChild(ta);
      if (it.file && it.file.name) row.appendChild(el('span', 'preview', '附件：' + it.file.name));
      row.appendChild(el('span', 'space'));
      row.appendChild(button('保存', () => {
        const cc = curr();
        if (!cc || !cc.paused){ toast('请先暂停队列再编辑'); return; }
        const v = _qd.trim();
        if (!v){ toast('内容不能为空'); return; }
        const fl = it.file && typeof it.file.text === 'string' ? it.file.text.length : 0;
        if (v.length + fl > 14000){ toast('文本超长：含附件正文合计不能超过 14000 字符'); return; }
        it.text = v; _qi = -1; _qd = ''; save(); paintQueue();
      }));
      row.appendChild(button('取消', () => { _qi = -1; _qd = ''; paintQueue(); }));
    } else {
      row.appendChild(el('span', 'preview', (i + 1) + '. ' + _qPrev(it)));
      row.appendChild(el('span', 'space'));
      const up = button('上移', () => {
        const a = queue();
        if (i > 0){ const t = a[i - 1]; a[i - 1] = a[i]; a[i] = t; _qi = -1; save(); paintQueue(); }
      });
      if (i === 0) up.disabled = true;
      row.appendChild(up);
      row.appendChild(button('编辑', () => {
        const cc = curr();
        if (cc && !cc.paused){ cc.paused = true; save(); toast('已暂停队列，编辑并保存后请手动点“继续”'); }
        _qi = i; _qd = String(it.text || ''); paintQueue();
      }));
      row.appendChild(button('撤回',()=>{
        if(ask.value||attach)return toast('输入框有草稿，可直接编辑排队内容')
        q.splice(i,1); ask.value=it.text;attach=it.file||null;state.careful=!!it.careful;_qi=-1;draft();save();paintQueue();ask.focus()
      }))
      row.appendChild(button('移除', () => {
        const a = queue(); a.splice(i, 1);
        if (_qi === i){ _qi = -1; _qd = ''; } else if (_qi > i) _qi--;
        save(); paintQueue();
      }));
    }
    box.appendChild(row);
  });
}

function exportText(c, mode, index, opts){
  if (!c) return '';
  opts = opts || {};
  mode = mode || 'all';
  const msgs = Array.isArray(c.msg) ? c.msg : [];
  const title = String(c.title || '').trim() || '未命名对话';
  const roleOf = (m, i) => (m && (m.role === 'user' || m.role === 'assistant')) ? m.role : (i % 2 ? 'assistant' : 'user');
  const body = m => {
    let s = String(m.text || '').trim();
    if (m.file && m.file.name){
      s += (s ? '\n\n' : '') + '> 附件：' + m.file.name;
      if (opts.includeFiles && typeof m.file.text === 'string' && m.file.text.trim()){
        s += '\n>\n> ' + m.file.text.trim().replace(/\n/g, '\n> ');
      } else {
        s += '（正文未包含）';
      }
    }
    return s;
  };
  const block = (m, i) => {
    const r = roleOf(m, i), nm = String(m.name || '').trim();
    const who = r === 'user' ? '用户' : '助手';
    const head = '### ' + who + (nm ? '（' + nm + '）' : '') + (m.error ? '（出错）' : '');
    return head + '\n\n' + (body(m) || '（空）');
  };
  const all = () => msgs.length ? msgs.map(block).join('\n\n---\n\n') : '（无消息）';

  if (mode === 'all'){
    return '# ' + title + '\n\n' + all() + '\n';
  }
  if (mode === 'pair'){
    const k = Number(index);
    if (!Number.isInteger(k) || k < 0 || k >= msgs.length) return '';
    if (roleOf(msgs[k], k) !== 'assistant') return '';
    let u = k - 1; while (u >= 0 && roleOf(msgs[u], u) !== 'user') u--;
    const parts = [];
    if (u >= 0) parts.push(block(msgs[u], u));
    parts.push(block(msgs[k], k));
    return '# ' + title + '（节选）\n\n' + parts.join('\n\n---\n\n') + '\n';
  }
  if (mode === 'handoff'){
    const head = '# 交接上下文：' + title + '\n\n'
      + '以下是我与另一个 AI 的历史对话，作为背景交接给你继续协助。附件只保留文件名，正文未包含。\n\n';
    const tail = '\n\n---\n\n'
      + '说明：以上“助手”内容由另一个模型生成，可能存在事实错误、过时信息或未经验证的推测。请独立核实关键事实与数据，不要直接当作结论复述。\n'
      + '请先等待我的后续问题；若背景不足以回答，请先向我确认，并保留继续追问的空间。\n';
    return head + all() + tail;
  }
  return '';
}

function mathRender(root){
  const K = typeof window !== 'undefined' && window.katex;
  if (!root || !K || !K.renderToString) return;

  const skip = n => {
    for (let e = n.parentElement; e; e = e.parentElement){
      const t = e.tagName;
      if (t === 'PRE' || t === 'CODE' || t === 'SCRIPT' || t === 'STYLE' || t === 'TEXTAREA' || t === 'KBD' || t === 'SAMP') return true;
      if (e.classList && (e.classList.contains('katex') || e.classList.contains('math-display') || e.classList.contains('math'))) return true;
      if (e.hasAttribute && e.hasAttribute('data-math')) return true;
      if (e === root) break;
    }
    return false;
  };

  const parse = s => {
    const parts = []; let last = 0, i = 0;
    while (i < s.length){
      const ch = s[i];
      if (ch === '\\'){ i += 2; continue; }
      if (ch !== '$'){ i++; continue; }
      let raw = null, tex = null, block = false, end = 0;
      if (s[i + 1] === '$'){
        const j = s.indexOf('$$', i + 2);
        if (j > i + 2){ raw = s.slice(i, j + 2); tex = s.slice(i + 2, j); block = true; end = j + 2; }
      } else if (s[i + 1] && !/\s/.test(s[i + 1])){
        let j = i + 1;
        while (j < s.length){
          if (s[j] === '\\'){ j += 2; continue; }
          if (s[j] === '\n'){ j = -1; break; }
          if (s[j] === '$') break;
          j++;
        }
        if (j > 0 && j < s.length && s[j] === '$' && s[j - 1] !== ' ' && s.slice(i + 1, j).trim()){
          raw = s.slice(i, j + 1); tex = s.slice(i + 1, j); end = j + 1;
        }
      }
      if (raw){
        if (i > last) parts.push({ t: s.slice(last, i) });
        parts.push({ raw: raw, tex: tex, block: block });
        i = end; last = end;
      } else {
        i += (s[i + 1] === '$') ? 2 : 1;
      }
    }
    if (last < s.length) parts.push({ t: s.slice(last) });
    return parts;
  };

  const render = (tex, block) => {
    tex = String(tex || '').trim();
    if (!tex || tex.length > 5000) return '';
    try {
      return K.renderToString(tex, {
        displayMode: !!block,
        throwOnError: true,
        strict: 'ignore',
        trust: false,
        maxExpand: 200,
        maxSize: 20,
        output: 'html'
      });
    } catch (e){
      return '';
    }
  };

  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
  const nodes = []; let n;
  while ((n = w.nextNode())){
    if (n.nodeValue && n.nodeValue.indexOf('$') >= 0 && !skip(n)) nodes.push(n);
  }

  nodes.forEach(tn => {
    const parts = parse(tn.nodeValue);
    if (!parts.some(p => p.raw)) return;
    const frag = document.createDocumentFragment();
    parts.forEach(p => {
      if (p.t != null){ frag.appendChild(document.createTextNode(p.t)); return; }
      const html = render(p.tex, p.block);
      if (!html){ frag.appendChild(document.createTextNode(p.raw)); return; }
      const sp = document.createElement('span');
      sp.className = 'math' + (p.block ? ' math-display' : '');
      sp.setAttribute('data-math', p.raw);
      sp.title = '点击复制公式';
      sp.style.cursor = 'pointer';
      if (p.block) sp.style.display = 'block';
      sp.innerHTML = html;
      sp.addEventListener('click', ev => {
        ev.preventDefault(); ev.stopPropagation();
        try { native({ op: 'copy', text: p.raw }); toast('已复制公式'); } catch (e){}
      }, true);
      frag.appendChild(sp);
    });
    if (tn.parentNode) tn.parentNode.replaceChild(frag, tn);
  });
}