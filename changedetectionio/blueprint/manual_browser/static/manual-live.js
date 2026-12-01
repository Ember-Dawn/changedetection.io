/* Live desktop state/actions are independent of the screenshot manual session. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const start = $('manual-live-start'), stop = $('manual-live-stop');
  if (!start || !stop) return;
  const status = $('manual-live-status'), message = $('manual-live-message');
  const frame = $('manual-live-frame'), iframe = $('manual-live-iframe');
  const popup = $('manual-live-popup'), shell = $('manual-capture-panel');
  const livePanel = $('manual-live-panel'), placeholder = $('manual-live-placeholder');
  const captureTab = $('manual-mode-capture'), liveTab = $('manual-mode-live'), nativeTab = $('manual-mode-native');
  const confirmation = $('manual-live-confirm');
  const confirmTitle = $('manual-live-confirm-title');
  const confirmDesc = $('manual-live-confirm-description');
  const confirmAccept = $('manual-live-confirm-accept');
  const confirmCancel = $('manual-live-confirm-cancel');
  const csrf = $('manual-csrf').value;
  const root = window.manualBrowserConfig.api.replace(/\/$/, '');
  const tabs = [captureTab, liveTab, nativeTab].filter(Boolean);
  let busy = false, lastPhase = null, selectedMode = 'capture';
  function setMode(mode) {
    selectedMode = mode;
    const isDesktop = mode === 'live' || mode === 'native';
    captureTab.setAttribute('aria-selected', String(mode === 'capture'));
    liveTab.setAttribute('aria-selected', String(mode === 'live'));
    if (nativeTab) nativeTab.setAttribute('aria-selected', String(mode === 'native'));
    captureTab.tabIndex = mode === 'capture' ? 0 : -1;
    liveTab.tabIndex = mode === 'live' ? 0 : -1;
    if (nativeTab) nativeTab.tabIndex = mode === 'native' ? 0 : -1;
    livePanel.hidden = !isDesktop;
    shell.hidden = mode !== 'capture';
    start.hidden = !isDesktop || start.dataset.available !== 'true';
    stop.hidden = !isDesktop || stop.dataset.available !== 'true';
    popup.hidden = !isDesktop || popup.dataset.available !== 'true';
    if (mode === 'native') {
      start.textContent = '启动原生浏览器';
      placeholder.textContent = '原生浏览器启动无 Playwright 的纯原生 Chromium（支持宿主机显卡透传）；启动后会临时暂停 Watch，结束时恢复 Headless 监控。';
    } else if (mode === 'live') {
      start.textContent = '启动实时浏览器';
      placeholder.textContent = '实时浏览器使用 Headed Chromium；启动后会临时暂停 Watch，结束时恢复 Headless 监控。';
    }
  }
  captureTab.addEventListener('click', () => { if (!captureTab.disabled) setMode('capture'); });
  liveTab.addEventListener('click', () => { if (!liveTab.disabled) setMode('live'); });
  if (nativeTab) nativeTab.addEventListener('click', () => { if (!nativeTab.disabled) setMode('native'); });
  for (const tab of tabs) {
    tab.addEventListener('keydown', event => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      event.preventDefault();
      const idx = tabs.indexOf(tab);
      const step = event.key === 'ArrowRight' ? 1 : -1;
      for (let offset = 1; offset <= tabs.length; offset++) {
        const next = tabs[(idx + step * offset + tabs.length) % tabs.length];
        if (!next.disabled) {
          next.focus();
          const nextMode = next === nativeTab ? 'native' : (next === liveTab ? 'live' : 'capture');
          setMode(nextMode);
          break;
        }
      }
    });
  }
  const showError = text => {message.textContent=text || '';message.hidden=!text;};
  async function api(path, method='GET', bodyObj=null) {
    const res = await fetch(root+'/api/live/'+path, {method, credentials:'same-origin',
      headers:{'X-CSRFToken':csrf,'Content-Type':'application/json','Accept':'application/json'},
      ...(method==='POST'?{body:JSON.stringify(bodyObj || {})}:{})});
    const data=await res.json();
    if (!res.ok) throw new Error(data.error || '实时浏览器请求失败');
    return data;
  }
  function render(s) {
    const active = s.phase==='active', idle=s.phase==='idle';
    const activeMode = s.mode === 'native' ? 'native' : 'live';
    const ours=s.owned;
    const modeLabel = activeMode === 'native' ? 'Native 原生' : 'Headed';
    status.textContent=({idle:'Headless · 正常监控',starting:'正在启动…',active:`${modeLabel} · 监控已暂停`,stopping:'正在恢复…',error:'恢复失败 · 监控保持暂停'})[s.phase] || s.phase;
    start.dataset.available = String(idle);
    stop.dataset.available = String(ours && (active || s.phase === 'error'));
    popup.dataset.available = String(ours && active);
    start.disabled=busy;stop.disabled=busy;
    captureTab.disabled = !idle;
    liveTab.disabled = !idle && activeMode !== 'live';
    if (nativeTab) nativeTab.disabled = !idle && activeMode !== 'native';
    if (!idle && selectedMode !== 'live' && selectedMode !== 'native') selectedMode = activeMode;
    if (!idle && selectedMode !== activeMode) selectedMode = activeMode;
    if (idle && lastPhase && lastPhase !== 'idle') selectedMode = 'capture';
    setMode(selectedMode);
    frame.hidden=!(ours&&active);
    placeholder.hidden=!!(ours&&active);
    if(active && !iframe.getAttribute('src')) iframe.src=popup.href;
    if(!active && iframe.getAttribute('src')) iframe.removeAttribute('src');
    if(s.error) showError(s.error);
    else if (active && s.native_exited) showError('原生浏览器窗口已关闭，请点击「结束并恢复监控」以恢复 Headless 监控。');
    if (lastPhase!==s.phase && s.phase==='idle' && !s.error) showError('');
    lastPhase=s.phase;
  }
  async function refresh() {try {render(await api('status'));}catch(e){showError(e.message);}}
  function askToStart() {
    if (confirmTitle && confirmDesc) {
      if (selectedMode === 'native') {
        confirmTitle.textContent = '启动原生浏览器？';
        confirmDesc.textContent = '启动时将临时暂停所有 Watch，等待当前检查结束，关闭 Headless 浏览器，并启动无 Playwright 的纯原生 Chromium。请先关闭现有截图操控会话。';
      } else {
        confirmTitle.textContent = '启动实时浏览器？';
        confirmDesc.textContent = '启动时将临时暂停所有 Watch，等待当前检查结束，并关闭 Headless 浏览器。请先关闭现有截图操控会话。';
      }
    }
    return new Promise(resolve => {
      if (!confirmation || !confirmAccept || !confirmCancel) {
        resolve(false);
        return;
      }
      let settled = false;
      function finish(accepted) {
        if (settled) return;
        settled = true;
        confirmation.removeEventListener('close', onClose);
        confirmAccept.removeEventListener('click', onAccept);
        confirmCancel.removeEventListener('click', onCancel);
        if (confirmation.open) confirmation.close();
        resolve(accepted);
      }
      function onClose() { finish(false); }
      function onAccept() { finish(true); }
      function onCancel() { finish(false); }
      confirmation.addEventListener('close', onClose);
      confirmAccept.addEventListener('click', onAccept);
      confirmCancel.addEventListener('click', onCancel);
      try {
        confirmation.showModal();
        confirmCancel.focus();
      } catch (e) {
        finish(false);
      }
    });
  }
  async function action(verb) {
    if(busy) return;
    if (verb === 'start' && !(await askToStart())) return;
    const startMode = selectedMode === 'native' ? 'native' : 'live';
    busy=true;start.disabled=stop.disabled=true;showError(verb==='start'?'正在等待任务结束并启动图形浏览器…':'正在关闭图形浏览器并恢复监控…');
    try {render(await api(verb,'POST', verb === 'start' ? {mode: startMode} : null));showError('');}
    catch(e){showError(e.message);await refresh();}
    finally{busy=false;await refresh();}
  }
  start.addEventListener('click',()=>action('start'));
  stop.addEventListener('click',()=>action('stop'));
  refresh();
  setInterval(()=>{if(!busy)refresh();},5000);
})();
