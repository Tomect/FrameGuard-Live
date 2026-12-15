'use strict';

// Shared, presentation-only navigation. No keyboard shortcut dispatches a cue.
class ShowDesk {
  constructor({local, acknowledge, details, expansion}) {
    this.local = local;
    this.acknowledge = acknowledge;
    this.details = details;
    this.expansion = expansion;
    this.entries = new Map();
    this.cards = document.getElementById('cameras');
    this.deck = document.getElementById('diagnosticDeck');
    this.bar = document.getElementById('showBar');
    this.jump = document.getElementById('jumpCamera');
    this.next = document.getElementById('nextIssue');
    this.global = document.getElementById('quickGlobal');
    this.next.addEventListener('click', () => this.nextIssue());
    this.global.addEventListener('click', () => this.focusPanel('globalPanel'));
    this.jump.addEventListener('change', () => {
      const id = this.jump.value;
      this.jump.selectedIndex = 0;
      if (this.entries.has(id)) this.focusCard(id);
      else if (id) this.focusPanel(id);
    });
    this.cards.addEventListener('keydown', e => {
      if (e.target.tagName !== 'ARTICLE' || e.altKey || e.metaKey || e.ctrlKey || e.shiftKey) return;
      const index = this.ids.indexOf(e.target.dataset.cameraId);
      const target = {ArrowLeft:index-1, ArrowRight:index+1, Home:0, End:this.ids.length-1}[e.key];
      if (Number.isInteger(target) && this.ids[target]) {
        e.preventDefault();
        this.focusCard(this.ids[target]);
      }
    });
    this.cards.addEventListener('click', e => {
      const button = e.target.closest('button');
      if (!button) return;
      const id = button.closest('article').dataset.cameraId;
      if (button.hasAttribute('data-open-details')) {
        this.expansion.set(id, true);
        const stats = this.entries.get(id).stats.querySelector('details');
        stats.open = true;
        this.focus(stats.querySelector('summary'));
      }
      if (button.dataset.episode) this.acknowledge({[id]:button.dataset.episode});
    });
    this.deck.addEventListener('click', e => {
      const back = e.target.closest('[data-back]');
      if (back) this.focusCard(back.dataset.back);
    });
    // Keep the scroll target below the actual sticky bar, including wrapped phone layouts.
    this.resize = new ResizeObserver(() => {
      document.documentElement.style.setProperty('--bar-height', this.bar.offsetHeight + 'px');
    });
    this.resize.observe(this.bar);
  }

  focus(node) {
    node.focus({preventScroll:true});
    node.scrollIntoView({behavior:'instant', block:'start'});
  }

  focusCard(id) {
    const entry = this.entries.get(id);
    if (entry) {
      // Checking a healthy neighbour must not restart the issue cycle.
      if (this.issues.includes(id)) this.lastIssueId = id;
      this.focus(entry.card);
    }
  }

  focusPanel(id) {
    const panel = document.getElementById(id);
    if (!panel || !panel.getClientRects().length) return;
    if (panel.tagName === 'DETAILS') {
      panel.open = true;
      this.focus(panel.querySelector('summary'));
    } else {
      panel.tabIndex = -1;
      this.focus(panel);
    }
  }

  nextIssue() {
    if (this.issues.length) {
      const index = this.issues.indexOf(this.lastIssueId);
      this.focusCard(this.issues[(index + 1) % this.issues.length]);
    }
  }

  static priority(s) {
    if (s.colour === 'red') return 0;
    if (s.observation_warning || s.worker_fault || (s.enabled && !s.running)) return 1;
    if (s.colour === 'purple' || s.output.includes('send error') || s.output.includes('not configured')) return 2;
    if (s.network_stats?.degraded || s.network_stats?.unavailable) return 3;
    return 4;
  }

  static label(s) {
    if (s.observation_warning) return s.observation_warning;
    if (s.worker_fault) return 'Network worker stopped';
    if (s.colour === 'red' || s.colour === 'purple' || !s.running) return s.status;
    if (s.output.includes('send error') || s.output.includes('not configured')) return s.output;
    if (s.network_stats?.degraded) return 'Network warning';
    if (s.network_stats?.unavailable) return 'Network check unavailable';
    return s.status;
  }

  updateBar(items, g, health) {
    const ordered = items.slice().sort((a,b) => ShowDesk.priority(a)-ShowDesk.priority(b));
    this.issues = ordered.filter(s => ShowDesk.priority(s)<4).map(s => s.id);
    if (!this.issues.includes(this.lastIssueId)) this.lastIssueId = null;
    const count = this.issues.length;
    const failed = items.filter(s => s.colour === 'red').length;
    const waiting = items.filter(s=>s.colour==='blue').length;
    const label = count ? 'Next issue · '+count : !items.length ? 'No cameras' :
      !items.some(s=>s.running) ? 'Monitoring idle' : waiting ? 'Initialising · '+waiting : 'No camera issues';
    if (this.next.textContent !== label) this.next.textContent = label;
    this.next.disabled = !count;
    this.next.classList.toggle('attention', count>0);
    this.next.classList.toggle('critical', failed>0);
    const totals = document.getElementById('issueCounts');
    const text = failed+' failed · '+items.filter(s=>s.colour==='purple').length+' pending';
    if (totals.textContent !== text) totals.textContent = text;
    this.global.hidden = !g.active && !g.latched;
    this.global.classList.toggle('critical', g.active);
    this.global.textContent = g.active ? 'Global ACTIVE' : 'Reset required';
    const options = [['','Jump to…'], ...items.map((s,i)=>[s.id,(i+1)+' · '+s.name+' — '+ShowDesk.label(s)])];
    if (this.local) {
      options.push(['healthDetails','System health'], ['incomingDetails','Incoming OSC']);
      if (document.getElementById('logSection').getClientRects().length) options.push(['eventDetails','Event log']);
      if (document.getElementById('remotePanel').getClientRects().length) options.push(['remotePanel','Remote access']);
      const button = document.getElementById('quickHealth');
      button.hidden = !health.warnings.length;
      button.textContent = 'System · '+health.warnings.length;
      button.onclick = () => this.focusPanel('healthDetails');
    }
    const key = JSON.stringify(options);
    if (this.lastOptions !== key) {
      this.jump.replaceChildren(...options.map(([value,text])=>new Option(text,value)));
      this.lastOptions = key;
    }
  }

  createEntry(id) {
    const card = document.createElement('article');
    card.className = 'camera';
    card.dataset.cameraId = id;
    card.tabIndex = -1;
    card.innerHTML = `
      <div class="strip"><span></span><span></span></div>
      <div class="inner">
        <div class="meta"><span class="pill"></span><span class="output"></span></div>
        <div class="signal"></div>
        <div class="actions"></div>
        <div class="source muted"></div>
        <div class="previewSlot"></div>
        <div class="statsSlot"></div>
        <div class="actions setup configActions"></div>
      </div>`;
    const panel = document.createElement('section');
    panel.className = 'panel detailPanel';
    panel.innerHTML = '<div class="bar"><strong></strong><button type="button" data-back>Back to camera</button></div>';
    panel.querySelector('button').dataset.back = id;
    const stats = document.createElement('div');
    stats.className = 'detailContent';
    return {card, panel, stats};
  }

  // Keep action buttons in the DOM while polling. Changing telemetry must not
  // interrupt a pointer press or move keyboard focus to another camera.
  html(container, markup) {
    if (container.lastMarkup === markup) return;
    container.innerHTML = markup;
    container.lastMarkup = markup;
  }

  updateCard(entry, s, options) {
    const {card,panel,stats} = entry;
    const {overview, operator, flash, episodes, preview, setup} = options;
    const get = selector => card.querySelector(selector);
    const text = (node,value) => { if (node.textContent !== value) node.textContent = value; };
    const strip = get('.strip');
    const status = s.observation_warning || s.status;
    card.setAttribute('aria-label', s.name+' · '+status);
    card.classList.toggle('new-failure', !!s.flash);
    card.classList.toggle('flash-phase', !!s.flash_phase && flash);
    card.classList.toggle('has-warning', !!(s.network_stats?.degraded || s.worker_fault));
    strip.className = 'strip '+(s.observation_warning?'grey':s.colour);
    text(strip.firstElementChild,s.name);
    text(strip.lastElementChild,status+(s.flash?' · NEW':''));
    text(get('.pill'),s.armed?'ARMED':'DISARMED');
    get('.pill').classList.toggle('is-armed',s.armed);
    text(get('.output'), s.output === 'Unknown' ? 'No output requested' : s.output);
    const reasons = [];
    if (s.observation_warning) reasons.push('Last state: '+s.status);
    else if (s.worker_fault) reasons.push('Network worker stopped');
    if (s.running && s.failure_reason) reasons.push(s.failure_reason);
    if (s.network_check?.label && overview) reasons.push(s.network_check.label);
    if (s.running && s.elapsed != null && (s.health==='failed'||s.colour==='amber'||s.colour==='purple')) {
      reasons.push(s.elapsed+'s since '+(s.health==='failed'?'failure':'recovery'));
    }
    if (s.network_stats?.degraded) reasons.push('Network: '+s.network_stats.reasons.join(', '));
    if (s.network_stats?.unavailable) reasons.push('Network check unavailable');
    const failures = s.failures+(s.failures===1?' recent failure':' recent failures');
    if (!reasons.length) reasons.push(s.method==='ndi'?'NDI frames':'IP reachability',failures);
    const episode = episodes?.[s.id];
    text(get('.signal'), reasons.join(' · '));
    const controls = [];
    if (operator) {
      const button = (action,label,attr='') => `<button type="button" data-action="${action}" data-id="${s.id}" ${attr}>${label}</button>`;
      controls.push(button(s.armed?'disarm':'arm',s.armed?'Disarm':'Arm',s.running?'':'disabled'));
      controls.push(button('restore','Restore'),button('failure','Fail','class="danger"'));
      if (!overview) controls.push(button('reset','Reset history'));
    }
    if (overview) controls.push('<button type="button" data-open-details>Details</button>');
    if (operator && episode) controls.push(`<button type="button" data-episode="${episode}" class="ackOne" aria-label="Acknowledge this alert">Ack</button>`);
    get('.actions').classList.toggle('manual',operator);
    this.html(get('.actions'), controls.join(''));
    const source = get('.source');
    const info = [];
    if (this.local) {
      info.push(s.method === 'ndi' ? s.ndi_name+' · '+(s.ndi_address||s.ip||'Address unavailable') : s.ip);
      if (s.error) info.push(s.error);
    }
    if (s.network_check?.label) info.push(s.network_check.label);
    if (this.local && s.network_check?.error) info.push(s.network_check.error);
    if (episode) info.push('Alert pending');
    if (!reasons.includes(failures)) info.push(failures);
    text(source,info.join(' · '));
    if (overview) {
      text(panel.querySelector('strong'),s.name);
      if (stats.parentNode !== panel) panel.append(stats);
      const more = panel.querySelector('.extra') || document.createElement('div');
      if (!more.parentNode) {
        more.className = 'extra muted';
        panel.insertBefore(more, stats);
      }
      text(more,info.join(' · '));
      let reset = panel.querySelector('[data-action=reset]');
      if (operator && !reset) {
        reset = document.createElement('button');
        reset.type = 'button';
        reset.dataset.action = 'reset';
        reset.dataset.id = s.id;
        reset.textContent = 'Reset history';
        panel.querySelector('.bar').append(reset);
      } else if (!operator) reset?.remove();
    } else {
      const slot = get('.statsSlot');
      if (stats.parentNode !== slot) slot.append(stats);
      panel.remove();
    }
    this.html(stats,this.details(s));
    const slot = get('.previewSlot') || panel.querySelector('.previewSlot');
    if (overview && slot.parentElement !== panel) panel.insertBefore(slot,stats);
    if (!overview && slot.parentElement !== get('.inner')) get('.inner').insertBefore(slot,get('.statsSlot'));
    this.html(slot,preview(s));
    this.html(get('.configActions'),setup ? setup(s) : '');
  }

  render(items, options) {
    this.ids = items.map(s => s.id);
    this.updateBar(items, options.global, options.health);
    const active = document.activeElement;
    const summaryId = active?.closest('details.stats')?.dataset.camera;
    const prior = active?.closest('article')?.dataset.cameraId;
    const present = new Set(this.ids);
    for (const [id,entry] of this.entries) {
      if (present.has(id)) continue;
      entry.card.remove();
      entry.panel.remove();
      this.expansion.delete(id);
      this.entries.delete(id);
    }
    document.body.classList.toggle('overview',options.overview);
    this.deck.hidden = !options.overview || !items.length;
    this.cards.classList.toggle('list',options.layout==='list');
    if (!items.length) {
      this.cards.textContent = this.local?'No cameras configured. Select Add camera to begin.':'No cameras configured.';
      return;
    }
    if (!this.entries.size) this.cards.replaceChildren();
    items.forEach((s,i) => {
      if (!this.entries.has(s.id)) this.entries.set(s.id,this.createEntry(s.id));
      const entry = this.entries.get(s.id);
      this.updateCard(entry,s,options);
      if (this.cards.children[i] !== entry.card) this.cards.insertBefore(entry.card,this.cards.children[i]||null);
      if (options.overview && this.deck.children[i] !== entry.panel) this.deck.insertBefore(entry.panel,this.deck.children[i]||null);
    });
    if (active !== document.body && document.activeElement === document.body) {
      const entry = this.entries.get(summaryId || prior);
      const target = active.isConnected ? active : summaryId ? entry?.stats.querySelector('summary') : entry?.card;
      target?.focus({preventScroll:true});
    }
  }
}

// Keep control requests single-shot. A timeout is ambiguous because the engine
// may already have dispatched the command. Discard any poll started before it.
class DashboardIO {
  constructor(request, stale) {
    this.request = request;
    this.stale = stale;
    this.sequence = 0;
    this.lastSuccess = 0;
    this.polling = false;
    document.addEventListener('visibilitychange', () => this.checkAge());
  }

  checkAge() {
    if (this.lastSuccess && Math.abs(Date.now()-this.lastSuccess)>4000) {
      this.lastSuccess = 0;
      this.stale();
    }
  }

  async read(path, options, timeout) {
    const abort = new AbortController();
    const timer = setTimeout(()=>abort.abort(), timeout);
    try {
      const response = await this.request(path,{
        ...options, signal:abort.signal, mode:'same-origin', redirect:'error', cache:'no-store'
      });
      return {response, data:await response.json()};
    } finally {
      clearTimeout(timer);
    }
  }

  async post(path, body) {
    this.sequence++;
    let result;
    try {
      result = await this.read(path, {
        method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
      }, path==='/api/ndi/scan'?16000:6000);
    } catch {
      this.stale();
      throw Error('No response. The command may have run. Verify status before trying again.');
    } finally {
      this.sequence++;
    }
    if (!result.response.ok) throw Error(result.data.error||'Request failed');
    return result.data;
  }

  async poll(busy, apply) {
    this.checkAge();
    if (busy() || this.polling) return;
    this.polling = true;
    const sequence = this.sequence;
    try {
      const {response,data} = await this.read('/api/status',{},3000);
      if (sequence!==this.sequence || busy()) return;
      if (!response.ok) {
        this.stale(response.status);
        return;
      }
      apply(data);
      this.lastSuccess = Date.now();
    } catch {
      if (sequence===this.sequence) this.stale();
    } finally {
      this.polling = false;
    }
  }
}
