/* The solar dashboard of Creavision for Home Assistant.
 *
 * One card, `custom:creavision-solar`, with three views: now, today and energy. The dashboard strategy
 * `custom:creavision-solar` shows it as a whole page. Everything is drawn here; nothing is loaded from elsewhere.
 */

const LIGHT = {
  bg: "#f3f4f1", card: "#ffffff", sunk: "#e8ebe7", line: "#dfe3de", ink: "#13201a", mut: "#56635d", pri: "#1b322a",
  onpri: "#fafbfa", soft: "#e4f3e5", onsoft: "#1b322a", sun: "#d97706", sunsoft: "#fbe3c0", bat: "#2a78d6",
  house: "#2b7a4b", grid: "#7a5bc7", warn: "#935700", warnsoft: "#fff1dc", heat: "#1b322a",
};
const DARK = {
  bg: "#0b110e", card: "#151d19", sunk: "#222c27", line: "#2b3731", ink: "#edf2ee", mut: "#a9b6b0", pri: "#9ed8a1",
  onpri: "#10241a", soft: "#1f3a2a", onsoft: "#c8ecc9", sun: "#c98a1b", sunsoft: "#4a3612", bat: "#4a8fdc",
  house: "#3f9d63", grid: "#9a7fe0", warn: "#f0b45a", warnsoft: "#3a2a10", heat: "#9ed8a1",
};

const ICONS = {
  sun: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3 7 7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7"/>',
  house: '<path d="M3.5 11.5 12 4l8.5 7.5M6 9.8V20h12V9.8M10 20v-5.5h4V20"/>',
  bat: '<rect x="3" y="7.5" width="16" height="9.5" rx="2"/><path d="M21.5 10.8v3M6.5 10.8v3M10 10.8v3"/>',
  grid: '<path d="M8 21 11 3h2l3 18M5 8h14M6.5 12.5h11M9 17l6.4-4.5M15 17l-6.4-4.5"/>',
  plug: '<path d="M8.5 3v5M15.5 3v5M6 8h12v3.5a6 6 0 0 1-12 0ZM12 17.5V21"/>',
  climate: '<rect x="2.8" y="5" width="18.4" height="8" rx="2"/><path d="M6 10h12M7 16.5c0 1.5-1.5 1.5-1.5 3M12 16.5c0 1.5-1 1.5-1 3M17 16.5c0 1.5 1.5 1.5 1.5 3"/>',
};

const TEXT = {
  en: {
    now: "Now", today: "Today", energy: "Energy", week: "Week", month: "Month", year: "Year",
    sun: "Sun", house: "House", battery: "Battery", grid: "Grid", other: "Other", rest: "Rest of house",
    charging: "charging", discharging: "in use", resting: "resting", ups: "UPS", keep: "Keep",
    to_spare: "to spare", above: "above the level to keep", none_spare: "Nothing to spare", kept: "below the level to keep",
    devices: "Devices", order: "in this order", off: "off", unknown: "no value",
    w_run: "Would run now: {kwh} to spare", w_try: "Would be tried: the battery is full, there may be more sun",
    r_starting: "Starting", r_missing: "Would stay off: a reading is missing", r_hours: "Would stay off: outside its hours",
    r_ups: "Would stay off: the battery is near the UPS level", r_buying: "Would stay off: the house is buying",
    r_inverter: "Would stay off: too much for the inverter", r_wait: "Would wait a little before starting",
    r_level: "Would stay off: the battery percent is not known", r_keep: "Would stay off: keeping the battery",
    r_surplus: "Would run now: on sun that would be sold", r_next: "Would stay off: next in line", r_sun: "Would stay off: not enough sun",
    c_surplus: "On: sun that would be sold", c_spare: "On: {kwh} to spare", c_full: "On: the battery is full, trying for more sun", c_now: "On until {t}, because you asked",
    c_starting: "Starting", c_missing: "Off: a reading is missing", c_hours: "Off: outside its hours",
    c_ups: "Off: the battery is near the UPS level", c_buying: "Off: the house is buying", c_inverter: "Off: too much for the inverter",
    c_wait: "Waits a little before starting", c_level: "Off: the battery percent is not known", c_keep: "Off: keeping the battery",
    c_next: "Off: next in line", c_sun: "Off: not enough sun", c_stopped: "Stopped until tomorrow",
    c_hand: "Changed by hand, so left alone until tomorrow", c_silent: "The device does not answer",
    run: "Run 1 hour", stop: "Stop until tomorrow", resume: "Follow the sun", let: "Let it control", only_watched: "Only watched.",
    other_now: "Another automation controls it now.",
    watching: "It only watches. It switches nothing and sends nothing.",
    watching_acc: "It only watches. Controlling plugs and climate devices comes with the solar plan.",
    controls: "It switches only the devices that you let it control.",
    lock_t: "7 days, month and year come with the solar plan",
    lock_1: "You would see here where the energy of each day or month came from, where it went, and how much of it was sun.",
    lock_2: "Nothing is lost: Home Assistant goes on storing these numbers, and shows them in its own pages too. They are here as soon as the plan starts.",
    lock_acc: "The plan belongs to a Creavision account. Connect one under Settings, Devices & services, Creavision, Configure.",
    lock_no: "Start the plan, or a free trial of 30 days, on the page of your home in the Creavision app.",
    account: "Your account last answered at {t}.",
    account_none: "Your account has not answered yet.", expected: "Expected sun",
    missing: "No value now: {names}. Nothing would run until it is back.",
    battery_level: "battery percent", solar_power: "sun", house_power: "house", battery_power: "battery power", grid_power: "grid",
    made: "Made", used: "Used", bought: "Bought", heat: "Devices from sun", sun_house: "Sun and house",
    house_dev: "House and devices", level_keep: "Level to keep", may_run: "Devices run only while the battery is above the level to keep.",
    when: "When devices ran", ran: "Ran", would: "Would have run", not_yet: "not yet", min: "min", h: "h",
    flow: "Energy flow", until: "until {t}", last7: "last 7 days", so_far: "{p} so far", to_battery: "To battery", to_grid: "To grid",
    from_sun: "From the sun, {p}", of_used: "of all you used. Your devices took {kwh} of it straight from the sun.",
    of_used0: "of all you used.", per_day: "Used per day", per_month: "Used per month", from_the_sun: "From the sun",
    no_data: "Nothing measured yet. The first numbers come within a few minutes.",
    not_set: "Creavision is not set up yet. Add it under Settings, Devices & services.", loading: "Loading",
    failed: "The history could not be read. It is tried again in a minute.", views: "Views", period: "Period",
    desc: "Your sun, battery and house, and spare sun for your heaters.",
  },
  ro: {
    now: "Acum", today: "Azi", energy: "Energie", week: "Săptămână", month: "Lună", year: "An",
    sun: "Soare", house: "Casă", battery: "Baterie", grid: "Rețea", other: "Altele", rest: "Restul casei",
    charging: "se încarcă", discharging: "în folosință", resting: "stă", ups: "UPS", keep: "Păstrat",
    to_spare: "în plus", above: "peste nivelul de păstrat", none_spare: "Nimic în plus", kept: "sub nivelul de păstrat",
    devices: "Dispozitive", order: "în această ordine", off: "oprit", unknown: "fără valoare",
    w_run: "Ar merge acum: {kwh} în plus", w_try: "Ar fi încercat: bateria e plină, poate fi mai mult soare",
    r_starting: "Pornește", r_missing: "Ar sta oprit: lipsește o citire", r_hours: "Ar sta oprit: în afara orelor permise",
    r_ups: "Ar sta oprit: bateria e aproape de nivelul UPS", r_buying: "Ar sta oprit: casa cumpără curent",
    r_inverter: "Ar sta oprit: prea mult pentru invertor", r_wait: "Ar aștepta puțin înainte să pornească",
    r_level: "Ar sta oprit: procentul bateriei nu se știe", r_keep: "Ar sta oprit: se păstrează bateria",
    r_surplus: "Ar merge acum: pe soare care s-ar vinde", r_next: "Ar sta oprit: urmează la rând", r_sun: "Ar sta oprit: nu e destul soare",
    c_surplus: "Pornit: soare care s-ar vinde", c_spare: "Pornit: {kwh} în plus", c_full: "Pornit: bateria e plină, se încearcă mai mult soare", c_now: "Pornit până la {t}, la cererea ta",
    c_starting: "Pornește", c_missing: "Oprit: lipsește o citire", c_hours: "Oprit: în afara orelor permise",
    c_ups: "Oprit: bateria e aproape de nivelul UPS", c_buying: "Oprit: casa cumpără curent", c_inverter: "Oprit: prea mult pentru invertor",
    c_wait: "Așteaptă puțin înainte să pornească", c_level: "Oprit: procentul bateriei nu se știe", c_keep: "Oprit: se păstrează bateria",
    c_next: "Oprit: urmează la rând", c_sun: "Oprit: nu e destul soare", c_stopped: "Oprit până mâine",
    c_hand: "Schimbat de mână, deci lăsat în pace până mâine", c_silent: "Dispozitivul nu răspunde",
    run: "Pornește 1 oră", stop: "Oprește până mâine", resume: "Urmează soarele", let: "Permite comanda", only_watched: "Doar privit.",
    other_now: "Îl comandă acum altă automatizare.",
    watching: "Doar privește. Nu comută nimic și nu trimite nimic.",
    watching_acc: "Doar privește. Comanda prizelor și a aparatelor de climă vine cu planul solar.",
    controls: "Comută doar dispozitivele pe care îi permiți să le comande.",
    lock_t: "7 zile, luna și anul vin cu planul solar",
    lock_1: "Ai vedea aici de unde a venit energia din fiecare zi sau lună, unde s-a dus și cât din ea a fost soare.",
    lock_2: "Nu se pierde nimic: Home Assistant păstrează mai departe aceste numere și le arată și în paginile lui. Apar aici imediat ce începe planul.",
    lock_acc: "Planul ține de un cont Creavision. Conectează unul din Setări, Dispozitive și servicii, Creavision, Configurare.",
    lock_no: "Pornește planul, sau o probă gratuită de 30 de zile, pe pagina casei tale din aplicația Creavision.",
    account: "Contul tău a răspuns ultima dată la {t}.",
    account_none: "Contul tău nu a răspuns încă.", expected: "Soare așteptat",
    missing: "Fără valoare acum: {names}. Nimic nu ar porni până revine.",
    battery_level: "procentul bateriei", solar_power: "soare", house_power: "casă", battery_power: "puterea bateriei", grid_power: "rețea",
    made: "Produs", used: "Consumat", bought: "Cumpărat", heat: "Dispozitive din soare", sun_house: "Soare și casă",
    house_dev: "Casă și dispozitive", level_keep: "Nivel de păstrat", may_run: "Dispozitivele merg doar cât bateria e peste nivelul de păstrat.",
    when: "Când au mers dispozitivele", ran: "A mers", would: "Ar fi mers", not_yet: "încă nu", min: "min", h: "h",
    flow: "Fluxul energiei", until: "până la {t}", last7: "ultimele 7 zile", so_far: "{p} până acum", to_battery: "În baterie", to_grid: "În rețea",
    from_sun: "De la soare, {p}", of_used: "din tot ce ai consumat. Dispozitivele tale au luat {kwh} direct de la soare.",
    of_used0: "din tot ce ai consumat.", per_day: "Consum pe zi", per_month: "Consum pe lună", from_the_sun: "De la soare",
    no_data: "Nimic măsurat încă. Primele numere vin în câteva minute.",
    not_set: "Creavision nu este configurat încă. Adaugă-l din Setări, Dispozitive și servicii.", loading: "Se încarcă",
    failed: "Istoricul nu a putut fi citit. Se încearcă din nou într-un minut.", views: "Vederi", period: "Perioadă",
    desc: "Soarele, bateria și casa ta, și soarele în plus pentru încălzire.",
  },
};

const FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif";
const VIEWS = ["now", "today", "energy"];
const PERIODS = ["today", "week", "month", "year"];
const HOUR = 3600e3;
const REFRESH = 60e3;

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const sum = (a) => a.reduce((x, y) => x + y, 0);
const n1 = (v) => Number(v).toFixed(1);
const icon = (name, color, size = 22) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" style="flex:none">${ICONS[name]}</svg>`;

/* Change the page only where it differs, so that moving dots go on moving. */
function morph(from, to) {
  if (from.nodeType !== to.nodeType || from.nodeName !== to.nodeName) return from.replaceWith(to.cloneNode(true));
  if (from.nodeType === 3) {
    if (from.data !== to.data) from.data = to.data;
    return;
  }
  for (const a of [...from.attributes]) if (!to.hasAttribute(a.name)) from.removeAttribute(a.name);
  for (const a of to.attributes) if (from.getAttribute(a.name) !== a.value) from.setAttribute(a.name, a.value);
  const old = [...from.childNodes];
  const next = [...to.childNodes];
  next.forEach((node, i) => (old[i] ? morph(old[i], node) : from.append(node.cloneNode(true))));
  old.slice(next.length).forEach((node) => node.remove());
}

class CreavisionSolar extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._view = "now";
    this._period = "today";
    this._data = {};
    this._width = 0;
  }

  setConfig(config) {
    if (config.view && !VIEWS.includes(config.view)) throw new Error(`view must be one of: ${VIEWS.join(", ")}`);
    this._config = config;
    this._view = config.view || "now";
  }

  static getStubConfig() {
    return { view: "now" };
  }

  getCardSize() {
    return 10;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6 };
  }

  connectedCallback() {
    this.style.display = "block"; // an inline element has no width to draw in
    this._sizes = new ResizeObserver((e) => {
      const width = Math.floor(e[0].contentRect.width);
      if (width && width !== this._width) {
        this._width = width;
        this._draw();
      }
    });
    this._sizes.observe(this);
    this._timer = setInterval(() => this._ask(), REFRESH); // also the plan, which the account renews
    this.shadowRoot.addEventListener("click", this._click);
    this.shadowRoot.addEventListener("pointermove", this._point);
    this.shadowRoot.addEventListener("pointerleave", this._point, true);
  }

  disconnectedCallback() {
    this._sizes.disconnect();
    clearInterval(this._timer);
    this.shadowRoot.removeEventListener("click", this._click);
    this.shadowRoot.removeEventListener("pointermove", this._point);
    this.shadowRoot.removeEventListener("pointerleave", this._point, true);
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!this._info) return void this._ask();
    if (this._info.gone) return void this._draw();
    const watched = [...Object.values(this._info.entities), ...this._info.devices.map((d) => d.entity)];
    if (!old || old.themes !== hass.themes || old.locale !== hass.locale || watched.some((e) => old.states[e] !== hass.states[e]))
      this._draw();
  }

  async _ask() {
    if (this._asking || !this._hass) return;
    this._asking = true;
    const again = !!this._info;
    try {
      this._info = (await this._hass.callWS({ type: "creavision/solar" })) || { gone: true };
    } catch (_e) {
      this._info ||= { gone: true };
    }
    this._asking = false;
    this._draw();
    this._load(again);
  }

  _click = (event) => {
    const hit = event.composedPath().find((e) => e.dataset && (e.dataset.view || e.dataset.period || e.dataset.press || e.dataset.more));
    if (!hit) return;
    if (hit.dataset.press) {
      // Home Assistant shows the reason when it is refused
      this._hass.callService("button", "press", { entity_id: hit.dataset.press }).catch(() => {});
      return;
    }
    if (hit.dataset.more) {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: hit.dataset.more } }),
      );
      return;
    }
    if (hit.dataset.view) this._view = hit.dataset.view;
    if (hit.dataset.period) this._period = hit.dataset.period;
    this._draw();
    this._load();
  };

  /* A line and the values under the finger or the mouse. */
  _point = (event) => {
    const svg = event.type === "pointermove" && event.composedPath().find((e) => e.dataset && e.dataset.chart);
    this.shadowRoot.querySelectorAll("[data-tip]").forEach((e) => (e.style.display = "none"));
    if (!svg) return;
    const box = svg.getBoundingClientRect();
    const c = this._charts && this._charts[svg.dataset.chart];
    if (!c) return;
    const hour = ((event.clientX - box.left - c.left) / (box.width - c.left - c.right)) * 24;
    if (hour < 0 || hour > 24) return;
    const lines = c.series
      .map((s) => {
        const p = s.points.reduce((a, b) => (a && Math.abs(a[0] - hour) <= Math.abs(b[0] - hour) ? a : b), null);
        return p && Math.abs(p[0] - hour) < 0.2 ? `${s.name} <b>${c.format(p[1])}</b>` : null;
      })
      .filter(Boolean);
    const tip = svg.parentElement.querySelector("[data-tip]");
    if (!lines.length || !tip) return;
    tip.innerHTML = `<b>${this._clock(hour)}</b><br>${lines.join("<br>")}`;
    tip.style.display = "block";
    const x = event.clientX - box.left;
    tip.style.left = `${Math.max(0, Math.min(box.width - tip.offsetWidth, x > box.width / 2 ? x - tip.offsetWidth - 14 : x + 14))}px`;
  };

  // ---- words and numbers

  get _lang() {
    return (this._hass.locale?.language || this._hass.language || "en").startsWith("ro") ? "ro" : "en";
  }

  _t(key, fill = {}) {
    return TEXT[this._lang][key].replace(/\{(\w+)\}/g, (_, k) => fill[k]);
  }

  _n(value, digits) {
    return new Intl.NumberFormat(this._hass.locale?.language || "en", {
      minimumFractionDigits: digits, maximumFractionDigits: digits,
    }).format(value);
  }

  _kw(w) {
    return Math.abs(w) < 5 ? "0" : this._n(Math.abs(w) / 1000, 2);
  }

  _kwh(v) {
    return this._n(v, v < 100 ? 1 : 0);
  }

  _clock(hour) {
    const m = Math.round(hour * 60);
    return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  }

  _id(key) {
    return this._info.entities[key];
  }

  _value(key) {
    const s = this._hass.states[this._id(key)];
    const v = s ? parseFloat(s.state) : NaN;
    return Number.isFinite(v) ? v : null;
  }

  // ---- history

  _start(period) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    if (period === "week") d.setDate(d.getDate() - 6);
    if (period === "month") d.setDate(1);
    if (period === "year") d.setMonth(0, 1);
    return d;
  }

  _stats(keys, start, period, types, end) {
    const ids = keys.map((k) => this._id(k)).filter(Boolean);
    const msg = { type: "recorder/statistics_during_period", start_time: start.toISOString(), period, types, statistic_ids: ids };
    if (end) msg.end_time = end.toISOString();
    msg.units = { energy: "kWh", power: "W" };
    return this._hass.callWS(msg).then((r) => Object.fromEntries(keys.map((k) => [k, r[this._id(k)] || []])));
  }

  /* What is older than today comes with the solar plan. */
  get _locked() {
    return this._view === "energy" && this._period !== "today" && !this._info.account?.paid;
  }

  get _counts() {
    const names = ["solar", "house", "grid_import", "grid_export", "battery_charge", "battery_discharge", "sun_to_house", "grid_to_house", "heat_from_sun"];
    return [...names, ...this._info.devices.map((d) => `device_${d.key}`)].map((n) => `${n}_energy`);
  }

  async _load(again = false) {
    if (!this._hass || !this._info || this._info.gone || this._view === "now") return;
    if (this._locked) return;
    const what = this._view === "today" ? "day" : this._period;
    const have = this._data[what];
    if (have && !have.failed && !again && Date.now() - have.at < REFRESH) return;
    try {
      const data = what === "day" ? await this._loadDay() : await this._loadPeriod(what);
      this._data[what] = { ...data, at: Date.now() };
    } catch (_e) {
      if (!have || have.failed) this._data[what] = { failed: true, at: Date.now() };
    }
    this._draw();
  }

  async _loadDay() {
    const start = this._start("today");
    const device = this._info.devices.map((d) => `device_${d.key}_power`);
    const wishes = this._info.devices.map((d) => `device_${d.key}_wish`);
    const ids = wishes.map((k) => this._id(k)).filter(Boolean);
    const [means, energy, past] = await Promise.all([
      this._stats(["solar_power", "house_power", "battery_level", "keep_level", ...device], start, "5minute", ["mean"]),
      this._stats(this._counts, start, "5minute", ["change"]),
      ids.length
        ? this._hass.callWS({
            type: "history/history_during_period", start_time: start.toISOString(), end_time: new Date().toISOString(),
            entity_ids: ids, minimal_response: true, no_attributes: true,
          })
        : {},
    ]);
    const hour = (t) => (t - start.getTime()) / HOUR;
    const lines = Object.fromEntries(
      Object.entries(means).map(([k, rows]) => [
        k, rows.filter((r) => r.mean !== null).map((r) => [hour((r.start + r.end) / 2), r.mean]),
      ]),
    );
    const total = Object.fromEntries(Object.entries(energy).map(([k, rows]) => [k, sum(rows.map((r) => r.change || 0))]));
    const would = {};
    wishes.forEach((k) => {
      const rows = past[this._id(k)] || [];
      would[k] = rows
        .map((r, i) => [r.s, hour(r.lu * 1000), rows[i + 1] ? hour(rows[i + 1].lu * 1000) : hour(Date.now())])
        .filter((r) => r[0].startsWith("would"))
        .map((r) => [Math.max(0, r[1]), r[2]]);
    });
    return { lines, total, would };
  }

  /* The long-term numbers end at the last full hour, so today always comes from the five-minute ones. */
  async _loadPeriod(period) {
    const day = this._start("today");
    const today = await this._stats(this._counts, day, "5minute", ["change"]);
    const add = (rows) => sum(rows.map((r) => r.change || 0));
    const total = Object.fromEntries(this._counts.map((k) => [k, add(today[k])]));
    if (period === "today") return { total };
    const start = this._start(period);
    const before = start < day ? await this._stats(this._counts, start, "day", ["change"], day) : {};
    // Home Assistant also returns the day that begins at the end, which would count today twice
    for (const k of this._counts) before[k] = (before[k] || []).filter((r) => r.start < day.getTime());
    for (const k of this._counts) total[k] += add(before[k]);
    const slots = [];
    const slot = (d) => (period === "year" ? d.getMonth() : Math.round((new Date(d).setHours(0, 0, 0, 0) - start) / (24 * HOUR)));
    const count = period === "year" ? 12 : period === "week" ? 7 : new Date(day.getFullYear(), day.getMonth() + 1, 0).getDate();
    for (let i = 0; i < count; i += 1) slots.push({ used: 0, bought: 0 });
    const put = (rows, name) => rows.forEach((r) => {
      const s = slots[slot(new Date(r.start))];
      if (s) s[name] += r.change || 0;
    });
    for (const rows of [before, today]) {
      put(rows.house_energy || [], "used");
      put(rows.grid_to_house_energy || [], "bought");
    }
    return { total, slots, start };
  }

  // ---- drawing

  _draw() {
    if (!this._hass || !this._width) return;
    const c = (this._c = this._hass.themes?.darkMode ? DARK : LIGHT);
    const phone = (this._phone = this._width < 860);
    const pad = phone ? 16 : 32;
    this._gap = phone ? 14 : 20;
    this._inner = Math.min(this._width, 1280) - 2 * pad;
    this._charts = {};
    let body;
    if (!this._info) body = this._note(this._t("loading"));
    else if (this._info.gone) body = this._note(this._t("not_set"));
    else body = this[`_${this._view}`]();
    const tabs = this._config?.view ? "" : this._head();
    const html = `<style>
      :host{display:block}
      *{box-sizing:border-box}
      .mv{animation:mv 2s linear infinite}
      @keyframes mv{to{stroke-dashoffset:-24px}}
      @media (prefers-reduced-motion:reduce){.mv{animation:none}}
      button{font-family:inherit;cursor:pointer}
      button:focus-visible{outline:3px solid ${c.bat};outline-offset:2px}
      [data-more]{cursor:pointer}
      </style>
      <div style="background:${c.bg};color:${c.ink};font-family:${FONT};min-height:${this._config?.view ? "0" : "calc(100vh - 56px)"};padding:${pad + 4}px ${pad}px;${this._config?.view ? "border-radius:28px" : ""}">
      <div style="width:${this._inner}px;margin:0 auto;display:flex;flex-direction:column;gap:${this._gap}px">${tabs}${body}</div></div>`;
    const next = document.createElement("template");
    next.innerHTML = html;
    if (!this.shadowRoot.childNodes.length) return void this.shadowRoot.append(next.content);
    const old = [...this.shadowRoot.childNodes];
    [...next.content.childNodes].forEach((n, i) => (old[i] ? morph(old[i], n) : this.shadowRoot.append(n.cloneNode(true))));
  }

  _note(text) {
    return this._card(`<p style="margin:0;font-size:16px;line-height:1.5">${text}</p>`);
  }

  _card(inner, extra = "") {
    return `<section style="background:${this._c.card};border-radius:24px;padding:18px;display:flex;flex-direction:column;gap:14px;min-width:0;${extra}">${inner}</section>`;
  }

  _title(left, right = "") {
    return `<div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px"><h2 style="margin:0;font-size:17px;font-weight:600">${left}</h2><span style="font-size:14px;color:${this._c.mut};text-align:right">${right}</span></div>`;
  }

  _stack(parts, extra = "") {
    return `<div style="display:flex;flex-direction:column;gap:${this._gap}px;${extra}">${parts.join("")}</div>`;
  }

  _num(value, unit, size) {
    return `<span style="font-size:${size}px;font-weight:600;letter-spacing:-.02em;line-height:1.1;white-space:nowrap">${value}<span style="font-size:${Math.max(14, Math.round(size / 2))}px;font-weight:500;color:${this._c.mut};letter-spacing:0"> ${unit}</span></span>`;
  }

  _head() {
    const c = this._c;
    const tabs = VIEWS.map((v) => {
      const on = v === this._view;
      return `<button type="button" data-view="${v}" aria-pressed="${on}" style="min-height:44px;padding:0 18px;border:0;border-radius:14px;font-size:15px;font-weight:600;background:${on ? c.pri : "transparent"};color:${on ? c.onpri : c.mut}">${this._t(v)}</button>`;
    }).join("");
    return `<nav aria-label="${this._t("views")}" style="display:flex;gap:4px;background:${c.sunk};border-radius:18px;padding:4px;${this._phone ? "justify-content:space-between" : "align-self:flex-start"}">${tabs}</nav>`;
  }

  _warning() {
    const s = this._hass.states[this._id("missing_reading")];
    const names = s?.state === "on" ? s.attributes.readings || [] : [];
    if (!names.length) return "";
    const said = names.map((n) => this._t(n)).join(", ");
    return `<section role="status" style="background:${this._c.warnsoft};color:${this._c.warn};border-radius:18px;padding:14px 18px;font-size:15px;line-height:1.45;font-weight:600">${this._t("missing", { names: said })}</section>`;
  }

  // ---- now

  _devices() {
    return this._info.devices.map((d) => {
      const wish = this._hass.states[this._id(`device_${d.key}_wish`)];
      const src = this._hass.states[d.entity];
      const temp = src?.attributes.current_temperature;
      const power = this._value(`device_${d.key}_power`) || 0;
      return {
        ...d, power, on: power > 5, icon: d.entity.startsWith("climate.") ? "climate" : "plug",
        wish: wish?.state, reason: wish?.attributes.reason, controlled: !!wish?.attributes.controlled,
        paused: !!wish?.attributes.paused, until: wish?.attributes.run_until,
        side: power > 5 ? `${this._kw(power)} kW` : temp !== undefined && temp !== null ? `${this._n(temp, 1)} °C` : this._t("off"),
      };
    });
  }

  _now() {
    const devices = this._devices();
    const time = this._clock(new Date().getHours() + new Date().getMinutes() / 60);
    const fw = this._phone ? this._inner - 36 : Math.round(this._inner * 0.605) - 36;
    const flow = this._card(this._title(this._t("now"), time) + this._flow(fw, devices));
    const side = [this._battery()];
    if (devices.length) side.push(this._wishes(devices));
    side.push(`<p style="margin:0;font-size:14px;line-height:1.45;color:${this._c.mut};text-align:center">${this._account()}</p>`);
    const body = this._phone
      ? this._stack([flow, ...side])
      : `<div style="display:flex;gap:${this._gap}px;align-items:flex-start"><div style="width:${fw + 36}px;flex:none">${flow}</div>${this._stack(side, "flex:1;min-width:0")}</div>`;
    return this._warning() + body;
  }

  _account() {
    if (!this._info.account?.connected) return this._t("watching");
    const does = this._t(this._info.account.paid ? "controls" : "watching_acc");
    const at = new Date(this._hass.states[this._id("last_call")]?.state);
    if (Number.isNaN(at.getTime())) return `${does} ${this._t("account_none")}`;
    const near = Math.abs(Date.now() - at) < 20 * HOUR;
    const t = at.toLocaleString(this._hass.locale?.language, {
      ...(near ? {} : { day: "numeric", month: "long" }), hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    });
    return `${does} ${this._t("account", { t })}`;
  }

  /* The coming hours of the plan, in points close enough for one line. Nothing without a plan. */
  _coming(now) {
    const plan = this._info.plan;
    const keep = [];
    const sun = [];
    if (!plan) return { keep, sun };
    const from = (new Date(plan.from) - this._start("today")) / HOUR;
    const on = (list, i) => {
      const a = Math.floor(i);
      return i < 0 || i > list.length - 1 ? null : list[a] + ((list[a + 1] ?? list[a]) - list[a]) * (i - a);
    };
    for (let h = now; h <= 24; h += 0.1) {
      const k = on(plan.keep, h - from);
      const w = on(plan.sun, h - from - 0.5); // an hour's energy is its power in the middle of that hour
      if (k !== null) keep.push([h, k]);
      if (w !== null) sun.push([h, w / 1000]);
    }
    return { keep, sun };
  }

  _flow(W, devices) {
    const c = this._c;
    const small = W < 520;
    const v = (k) => this._value(k);
    const sun = Math.max(v("solar_power") || 0, 0);
    const house = Math.max(v("house_power") || 0, 0);
    const bat = v("battery_power") || 0;
    const grid = v("grid_power") || 0;
    const level = v("battery_level");
    const real = (w) => (w > 20 ? w / 1000 : 0);
    // the same split as rules.py: the sun feeds the house first
    const sunHouse = Math.min(sun, house);
    const sunBat = Math.min(sun - sunHouse, Math.max(bat, 0));
    const sunGrid = Math.min(sun - sunHouse - sunBat, Math.max(-grid, 0));
    const batHouse = Math.min(Math.max(-bat, 0), house - sunHouse);
    const gridHouse = Math.min(Math.max(grid, 0), house - sunHouse - batHouse);
    const gridBat = Math.min(Math.max(grid, 0) - gridHouse, Math.max(bat, 0) - sunBat);
    const batGrid = Math.min(Math.max(-bat, 0) - batHouse, Math.max(-grid, 0) - sunGrid);
    const n = devices.length;
    const g = small
      ? { S: [W / 2, 56, 52], G: [50, 158, 48], B: [W - 50, 158, 48], O: [W / 2, 262, 60], hy: 404, hr: 31, rw: 6, fs: 21, sm: 13, big: 25, edge: 50, H: n ? 478 : 336 }
      : { S: [W / 2, 84, 78], G: [104, 232, 70], B: [W - 104, 232, 70], O: [W / 2, 352, 88], hy: 546, hr: 42, rw: 9, fs: 31, sm: 15, big: 38, edge: n > 3 ? 90 : 150, H: n ? 640 : 456 };
    const { S, G, B, O } = g;
    const hx = devices.map((_, i) => (n === 1 ? W / 2 : n === 2 && !small ? W * (0.3 + 0.4 * i) : g.edge + ((W - 2 * g.edge) * i) / (n - 1)));
    let out = "";
    const grad = (name, color, o) =>
      `<radialGradient id="g-${name}"><stop offset=".45" stop-color="${color}" stop-opacity="${o}"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></radialGradient>`;
    const defs = grad("sun", c.sun, 0.42) + grad("bat", c.bat, 0.3) + grad("grid", c.grid, 0.3) + grad("heat", c.sun, 0.36);
    const halo = (name, [x, y, r], on) => `<circle cx="${n1(x)}" cy="${y}" r="${n1(r * 1.42)}" fill="url(#g-${name})" opacity="${on ? 1 : 0}"/>`;
    const line = (path, color, w) => {
      const kw = real(w);
      const width = 5 + Math.min(kw, 3.5) * (small ? 1.3 : 2);
      const time = Math.max(0.9, 3.2 - kw * 1.2).toFixed(1);
      return `<path d="${path}" fill="none" stroke="${kw ? color : c.line}" stroke-opacity="${kw ? 0.3 : 1}" stroke-width="${kw ? n1(width + 3) : 2.5}" stroke-linecap="round"/><path class="mv" d="${path}" fill="none" stroke="${color}" stroke-width="${kw ? n1(width) : 0}" stroke-linecap="round" stroke-dasharray="0.1 23.9" style="animation-duration:${time}s"/>`;
    };
    out += halo("sun", S, real(sun) > 0.5) + halo("bat", B, real(Math.abs(bat))) + halo("grid", G, real(Math.abs(grid)));
    devices.forEach((d, i) => (out += halo("heat", [hx[i], g.hy, g.hr], d.on)));
    // each line is drawn in the direction in which the power goes
    const gridIn = `M${G[0]} ${G[1] + G[2]}C${G[0]} ${O[1] - 8} ${G[0] + 18} ${O[1]} ${n1(O[0] - O[2])} ${O[1]}`;
    const batIn = `M${B[0]} ${B[1] + B[2]}C${B[0]} ${O[1] - 8} ${B[0] - 18} ${O[1]} ${n1(O[0] + O[2])} ${O[1]}`;
    const sunBatLine = `M${n1(S[0] + S[2])} ${S[1]}C${B[0] - 10} ${S[1]} ${B[0]} ${S[1] + 8} ${B[0]} ${B[1] - B[2]}`;
    const sunGridLine = `M${n1(S[0] - S[2])} ${S[1]}C${G[0] + 10} ${S[1]} ${G[0]} ${S[1] + 8} ${G[0]} ${G[1] - G[2]}`;
    const across = [`M${G[0] + G[2]} ${G[1]}H${B[0] - B[2]}`, `M${B[0] - B[2]} ${B[1]}H${G[0] + G[2]}`];
    if (real(gridBat)) out += line(across[0], c.grid, gridBat);
    else if (real(batGrid)) out += line(across[1], c.bat, batGrid);
    if (real(sunGrid)) out += line(sunGridLine, c.sun, sunGrid);
    out += line(gridIn, c.grid, gridHouse) + line(batIn, c.bat, batHouse) + line(sunBatLine, c.sun, sunBat);
    out += line(`M${n1(S[0])} ${S[1] + S[2]}V${O[1] - O[2]}`, c.sun, sunHouse);
    const oy = O[1] + O[2];
    const mid = Math.round((oy + g.hy - g.hr) / 2);
    const most = [[sunHouse, c.sun], [batHouse, c.bat], [gridHouse, c.grid]].sort((a, b) => b[0] - a[0])[0][1];
    [...devices.keys()].sort((a, b) => devices[a].on - devices[b].on).forEach((i) => {
      out += line(`M${n1(O[0])} ${oy}C${n1(O[0])} ${mid + 8} ${n1(hx[i])} ${mid - 8} ${n1(hx[i])} ${g.hy - g.hr}`, most, devices[i].power);
    });
    const disc = ([x, y, r], color, w) => `<circle cx="${n1(x)}" cy="${y}" r="${r - w / 2}" fill="${c.card}" stroke="${color}" stroke-width="${w}"/>`;
    const arc = ([x, y, r], a, b, color, w, cap = "butt") => {
      if (b - a <= 0.001) return "";
      if (b - a > 0.99) return `<circle cx="${n1(x)}" cy="${y}" r="${r}" fill="none" stroke="${color}" stroke-width="${w}"/>`;
      const p = (q) => `${n1(x + r * Math.cos(q * 2 * Math.PI - Math.PI / 2))} ${n1(y + r * Math.sin(q * 2 * Math.PI - Math.PI / 2))}`;
      return `<path d="M${p(a)}A${r} ${r} 0 ${b - a > 0.5 ? 1 : 0} 1 ${p(b)}" fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="${cap}"/>`;
    };
    out += disc(S, real(sun) ? c.sun : c.line, g.rw) + disc(G, real(Math.abs(grid)) ? c.grid : c.line, g.rw) + disc(O, c.line, g.rw + 2);
    const parts = [[sunHouse, c.sun], [batHouse, c.bat], [gridHouse, c.grid]].filter((p) => house > 0 && p[0] / house > 0.01);
    const whole = sum(parts.map((p) => p[0]));
    const ring = [O[0], O[1], O[2] - (g.rw + 2) / 2];
    const space = parts.length > 1 ? 0.006 : 0;
    let at = 0;
    for (const [w, color] of parts) {
      out += arc(ring, at + space, at + w / whole - space, color, g.rw + 2);
      at += w / whole;
    }
    out += disc(B, c.sunk, g.rw) + arc([B[0], B[1], B[2] - g.rw / 2], 0, (level || 0) / 100, c.bat, g.rw, "round");
    for (const q of [this._info.settings.ups_level, v("keep_level")]) {
      if (q === null || q === undefined) continue;
      const a = (q / 100) * 2 * Math.PI - Math.PI / 2;
      const r1 = B[2] - g.rw - 3;
      const r2 = B[2] + 3;
      out += `<path d="M${n1(B[0] + r1 * Math.cos(a))} ${n1(B[1] + r1 * Math.sin(a))}L${n1(B[0] + r2 * Math.cos(a))} ${n1(B[1] + r2 * Math.sin(a))}" stroke="${c.ink}" stroke-width="2"/>`;
    }
    devices.forEach((d, i) => (out += disc([hx[i], g.hy, g.hr], d.on ? most : c.line, g.rw - 2)));
    const label = ([x, y, r], ico, color, value, unit, name, size, key) =>
      `<div data-more="${this._id(key) || ""}" style="position:absolute;left:${n1(x - r)}px;top:${y - r}px;width:${2 * r}px;height:${2 * r}px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:${small ? 1 : 3}px;text-align:center;line-height:1.15">${icon(ico, color, small ? 20 : 30)}<span style="font-size:${size}px;font-weight:650;letter-spacing:-.02em;white-space:nowrap">${value}<span style="font-size:${g.sm}px;font-weight:600;letter-spacing:0"> ${unit}</span></span><span style="font-size:${g.sm}px;color:${c.mut}">${name}</span></div>`;
    const show = (key, w) => (v(key) === null ? "–" : this._kw(w));
    let over = label(S, "sun", real(sun) ? c.sun : c.mut, show("solar_power", sun), "kW", this._t("sun"), g.fs + 1, "solar_power");
    over += label(G, "grid", real(Math.abs(grid)) ? c.grid : c.mut, show("grid_power", grid), "kW", this._t("grid"), g.fs, "grid_power");
    over += label(B, "bat", c.bat, level === null ? "–" : this._n(level, 0), "%", this._t("battery"), g.fs, "battery_level");
    over += label(O, "house", c.ink, show("house_power", house), "kW", this._t("house"), g.big, "house_power");
    const moving = real(Math.abs(bat)) ? `${bat > 0 ? "+" : "−"}${this._kw(bat)} kW` : "";
    over += `<span style="position:absolute;right:0;top:${B[1] - B[2] - (small ? 44 : 56)}px;width:${small ? 40 : 84}px;font-size:${g.sm}px;line-height:1.2;text-align:right;font-weight:600">${moving}</span>`;
    const cell = n > 1 ? Math.min(140, (W - 2 * g.edge) / (n - 1) - 4) : 200;
    devices.forEach((d, i) => {
      over += `<div data-more="${esc(d.entity)}" style="position:absolute;left:${n1(hx[i] - g.hr)}px;top:${g.hy - g.hr}px;width:${2 * g.hr}px;height:${2 * g.hr}px;display:flex;align-items:center;justify-content:center">${icon(d.icon, d.on ? most : c.mut, small ? 26 : 34)}</div>`;
      over += `<div style="position:absolute;left:${n1(hx[i] - cell / 2)}px;top:${g.hy + g.hr + 6}px;width:${n1(cell)}px;text-align:center;font-size:${g.sm + 1}px;line-height:1.3"><b style="font-weight:600;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(d.name)}</b><span style="color:${c.mut}">${d.side}</span></div>`;
    });
    const said = `${this._t("sun")} ${this._kw(sun)} kW, ${this._t("grid")} ${this._kw(grid)} kW, ${this._t("battery")} ${level === null ? "–" : this._n(level, 0)} %, ${this._t("house")} ${this._kw(house)} kW`;
    return `<div style="position:relative;width:${W}px;height:${g.H}px"><svg role="img" aria-label="${said}" width="${W}" height="${g.H}" viewBox="0 0 ${W} ${g.H}" style="position:absolute;left:0;top:0;overflow:visible"><defs>${defs}</defs>${out}</svg>${over}</div>`;
  }

  _battery() {
    const c = this._c;
    const level = this._value("battery_level");
    const keep = this._value("keep_level");
    const spare = this._value("spare_energy");
    const bat = this._value("battery_power") || 0;
    const ups = this._info.settings.ups_level;
    const doing = Math.abs(bat) < 20 ? "resting" : bat > 0 ? "charging" : "discharging";
    const mark = (p) => `<div style="position:absolute;left:${p}%;top:-5px;width:2px;height:38px;background:${c.ink}"></div>`;
    const near = keep !== null && ((keep - ups) / 100) * (this._phone ? this._inner - 36 : 400) < 50;
    const name = (p, text, side) =>
      `<span style="position:absolute;left:${p}%;transform:translateX(${near ? (side ? "0" : "-100%") : p > 88 ? "-80%" : "-50%"});text-align:center;white-space:nowrap">${text}<br><b style="color:${c.ink};font-weight:600">${this._n(p, 0)} %</b></span>`;
    const right = spare
      ? `<strong style="font-weight:650">${this._n(spare, 1)} kWh</strong> ${this._t("to_spare")}<br><span style="color:${c.mut}">${this._t("above")}</span>`
      : spare === null ? "" : `${this._t("none_spare")}<br><span style="color:${c.mut}">${this._t("kept")}</span>`;
    return this._card(
      `${this._title(this._t("battery"), this._t(doing))}<div style="display:flex;align-items:flex-end;justify-content:space-between;gap:12px">${this._num(level === null ? "–" : this._n(level, 0), "%", 40)}<span style="font-size:15px;text-align:right">${right}</span></div><div><div style="position:relative;height:28px;border-radius:9px;background:${c.sunk}"><div style="width:${level || 0}%;height:28px;border-radius:9px;background:${c.bat}"></div>${mark(ups)}${keep === null ? "" : mark(keep)}</div><div style="position:relative;height:40px;margin-top:10px;font-size:13px;line-height:1.35;color:${c.mut}">${name(ups, this._t("ups"), 0)}${keep === null ? "" : name(keep, this._t("keep"), 1)}</div></div>`,
    );
  }

  _wishes(devices) {
    const c = this._c;
    const spare = `${this._n(this._value("spare_energy") || 0, 1)} kWh`;
    const rows = devices.map((d, i) => {
      const yes = ["would_run", "would_try", "runs"].includes(d.wish);
      const line = i < devices.length - 1 ? `padding-bottom:16px;border-bottom:1px solid ${c.line}` : "";
      return `<div style="display:flex;flex-direction:column;gap:12px;${line}"><div style="display:flex;gap:12px;align-items:center"><span style="width:44px;height:44px;border-radius:14px;display:flex;align-items:center;justify-content:center;background:${yes ? c.sunsoft : c.sunk};flex:none">${icon(d.icon, yes ? c.warn : c.mut, 24)}</span><div style="flex:1;min-width:0"><div style="display:flex;justify-content:space-between;gap:10px;font-size:17px;font-weight:600"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(d.name)}</span><span style="white-space:nowrap;${d.on ? "" : `color:${c.mut};font-weight:500`}">${d.side}</span></div><div style="font-size:15px;line-height:1.4;color:${c.mut}">${this._why(d, spare)}</div></div></div>${this._buttons(d)}</div>`;
    });
    return this._card(this._title(this._t("devices"), this._t("order")) + rows.join(""), "gap:16px");
  }

  _why(d, kwh) {
    if (!d.controlled) {
      if (d.wish === "would_run" && d.reason !== "surplus") return this._t("w_run", { kwh });
      if (d.wish === "would_try") return this._t("w_try");
      return d.reason ? this._t(`r_${d.reason}`) : this._t("unknown");
    }
    const until = new Date(d.until);
    return this._t(`c_${d.reason}`, { kwh, t: this._clock(until.getHours() + until.getMinutes() / 60) });
  }

  /* Only with the solar plan. A device is let in on the page of its switch, where Home Assistant asks nothing twice. */
  _buttons(d) {
    if (!this._info.account?.paid) return "";
    const c = this._c;
    const style = `min-height:44px;padding:0 14px;border:0;border-radius:14px;font-size:15px;font-weight:600;background:${c.sunk};color:${c.ink}`;
    const row = (inner) => `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:15px;color:${c.mut}">${inner}</div>`;
    const may = this._id(`device_${d.key}_may`);
    if (!d.controlled) {
      const other = this._hass.states[may]?.attributes.why_not === "other_controls";
      return may ? row(`<span>${this._t(other ? "other_now" : "only_watched")}</span><button type="button" data-more="${may}" style="${style}">${this._t("let")}</button>`) : "";
    }
    const press = (what) => {
      const id = this._id(`device_${d.key}_${what}`);
      return id ? `<button type="button" data-press="${id}" style="${style}">${this._t(what)}</button>` : "";
    };
    return row(d.paused ? press("resume") + press("run") : d.until ? press("resume") + press("stop") : press("run") + press("stop"));
  }

  // ---- today

  _legend(items) {
    const mark = (color, kind) =>
      kind === "fill"
        ? `<span style="width:14px;height:12px;border-radius:3px;background:${color}"></span>`
        : kind === "ring"
          ? `<span style="width:14px;height:12px;border-radius:3px;border:2px solid ${color}"></span>`
          : `<svg aria-hidden="true" width="20" height="8"><path d="M0 4H20" stroke="${color}" stroke-width="2.5"${kind === "dash" ? ' stroke-linecap="round" stroke-dasharray="1 6"' : ""}/></svg>`;
    return `<div style="display:flex;flex-wrap:wrap;gap:6px 16px;font-size:14px;color:${this._c.mut}">${items.map(([text, color, kind]) => `<span style="display:flex;align-items:center;gap:7px">${mark(color, kind)}${text}</span>`).join("")}</div>`;
  }

  _hours(W, left, right, y) {
    const list = W < 500 ? [0, 6, 12, 18, 24] : [0, 3, 6, 9, 12, 15, 18, 21, 24];
    return list
      .map((h) => `<text x="${n1(left + ((W - left - right) * h) / 24)}" y="${y}" font-size="13" fill="${this._c.mut}" text-anchor="${h === 0 ? "start" : h === 24 ? "end" : "middle"}">${this._clock(h)}</text>`)
      .join("");
  }

  /* Lines over the day. A pause of more than 12 minutes is a gap, not a straight line. */
  _chart(name, W, H, top, ticks, series, format) {
    const c = this._c;
    const [l, r, tp, b] = [34, 2, 12, 26];
    const X = (h) => l + ((W - l - r) * h) / 24;
    const Y = (v) => tp + (H - tp - b) * (1 - Math.max(0, Math.min(v, top)) / top);
    let out = ticks
      .map((v) => `<path d="M${l} ${n1(Y(v))}H${W - r}" stroke="${c.line}"/><text x="${l - 8}" y="${n1(Y(v) + 4)}" font-size="13" fill="${c.mut}" text-anchor="end">${this._n(v, v % 1 ? 1 : 0)}</text>`)
      .join("");
    for (const s of series) {
      const runs = [];
      s.points.forEach((p, i) => (i && p[0] - s.points[i - 1][0] < 0.2 ? runs[runs.length - 1].push(p) : runs.push([p])));
      for (const run of runs) {
        const d = `M${run.map((p) => `${n1(X(p[0]))} ${n1(Y(p[1]))}`).join("L")}`;
        if (s.fill) out += `<path d="${d}L${n1(X(run[run.length - 1][0]))} ${n1(Y(0))}L${n1(X(run[0][0]))} ${n1(Y(0))}Z" fill="${s.color}" fill-opacity="${s.fill}"/>`;
        out += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"${s.dash ? ' stroke-dasharray="1 6"' : ""}/>`;
      }
    }
    const now = new Date().getHours() + new Date().getMinutes() / 60;
    const late = now > 20.5;
    out += `<path d="M${n1(X(now))} ${tp}V${H - b}" stroke="${c.ink}" stroke-width="1.5"/><text x="${n1(X(now) + (late ? -6 : 6))}" y="${tp + 9}" font-size="13" font-weight="600" fill="${c.ink}" stroke="${c.card}" stroke-width="4" paint-order="stroke" text-anchor="${late ? "end" : "start"}">${this._clock(now)}</text>`;
    this._charts[name] = { left: l, right: r, series, format };
    const tip = `<div data-tip style="display:none;position:absolute;top:8px;background:${c.ink};color:${c.card};border-radius:10px;padding:8px 10px;font-size:13px;line-height:1.45;pointer-events:none;white-space:nowrap"></div>`;
    return `<div style="position:relative"><svg data-chart="${name}" role="img" aria-label="${series.map((s) => s.name).join(", ")}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="display:block;touch-action:pan-y">${out}${this._hours(W, l, r, H - 6)}</svg>${tip}</div>`;
  }

  _figures(items, columns) {
    const c = this._c;
    return `<div style="display:grid;grid-template-columns:repeat(${columns},minmax(0,1fr));gap:14px">${items
      .map(([ico, name, v]) => `<div style="background:${c.card};border-radius:20px;padding:14px 16px;display:flex;flex-direction:column;gap:6px"><span style="display:flex;align-items:center;gap:7px;font-size:15px;line-height:1.2;color:${c.mut}">${icon(ico, c.mut, 18)}${name}</span>${this._num(this._kwh(v), "kWh", 28)}</div>`)
      .join("")}</div>`;
  }

  _wait(what) {
    const d = this._data[what];
    if (!d) return this._note(this._t("loading"));
    if (d.failed) return this._note(this._t("failed"));
    return null;
  }

  _today() {
    const wait = this._wait("day");
    if (wait) return wait;
    const c = this._c;
    const { lines, total, would } = this._data.day;
    const kw = (rows) => rows.map(([h, w]) => [h, Math.max(0, w) / 1000]);
    const sun = kw(lines.solar_power);
    const house = kw(lines.house_power);
    const now = (Date.now() - this._start("today")) / HOUR;
    const coming = this._coming(now);
    const most = Math.max(0.5, ...[...sun, ...house, ...coming.sun].map((p) => p[1]));
    const top = [1, 2, 4, 6, 8, 10, 14, 20, 30, 50, 100, 200].find((v) => v >= most) || most;
    const keep = [...lines.keep_level];
    const last = this._value("keep_level");
    const planned = coming.keep.length ? now : 25;
    if (last !== null) for (let h = keep.length ? keep[keep.length - 1][0] : 0; h <= Math.min(24, planned); h += 0.1) keep.push([h, last]);
    keep.push(...coming.keep);
    const W = this._phone ? this._inner - 36 : Math.round(this._inner * 0.64) - 36;
    const empty = !sun.length && !house.length;
    const power = this._card(
      this._title(this._t("sun_house"), "kW") +
        (empty ? `<p style="margin:0;color:${c.mut}">${this._t("no_data")}</p>` : "") +
        this._chart("power", W, this._phone ? 220 : 240, top, [0, top / 2, top], [
          { name: this._t("sun"), color: c.sun, fill: 0.26, points: sun },
          { name: this._t("house_dev"), color: c.house, points: house },
          ...(coming.sun.length ? [{ name: this._t("expected"), color: c.sun, dash: true, points: coming.sun }] : []),
        ], (v) => `${this._n(v, 2)} kW`) +
        this._legend([[this._t("sun"), c.sun, "fill"], [this._t("house_dev"), c.house, "line"], ...(coming.sun.length ? [[this._t("expected"), c.sun, "dash"]] : [])]),
    );
    const level = this._card(
      this._title(this._t("battery"), "%") +
        this._chart("level", W, this._phone ? 190 : 200, 100, [0, 50, 100], [
          { name: this._t("level_keep"), color: c.mut, fill: 0.16, points: keep },
          { name: this._t("battery"), color: c.bat, points: lines.battery_level },
        ], (v) => `${this._n(v, 0)} %`) +
        this._legend([[this._t("battery"), c.bat, "line"], [this._t("level_keep"), c.mut, "fill"]]) +
        `<p style="margin:0;font-size:15px;line-height:1.45;color:${c.mut}">${this._t("may_run")}</p>`,
    );
    const figures = this._figures(
      [["sun", this._t("made"), total.solar_energy], ["house", this._t("used"), total.house_energy], ["grid", this._t("bought"), total.grid_import_energy], ["plug", this._t("heat"), total.heat_from_sun_energy]],
      this._phone ? 2 : 4,
    );
    const RW = this._phone ? W : this._inner - W - 36 - this._gap - 36;
    const runs = this._info.devices.length ? this._runs(RW, lines, would) : "";
    if (this._phone) return this._warning() + this._stack([figures, power, level, runs]);
    return (
      this._warning() + figures +
      `<div style="display:flex;gap:${this._gap}px;align-items:flex-start"><div style="width:${W + 36}px;flex:none">${this._stack([power, level])}</div><div style="flex:1;min-width:0">${runs}</div></div>`
    );
  }

  _runs(W, lines, would) {
    const c = this._c;
    const time = (hours) => (hours < 1 ? `${Math.round(hours * 60)} ${this._t("min")}` : `${this._n(hours, 1)} ${this._t("h")}`);
    const rows = this._info.devices.map((d) => {
      const ran = lines[`device_${d.key}_power`].filter((p) => p[1] > 5).map((p) => [p[0] - 1 / 24, p[0] + 1 / 24]);
      const wish = would[`device_${d.key}_wish`] || [];
      const bar = (a, b, style) => `<div style="position:absolute;left:${((a / 24) * 100).toFixed(2)}%;width:${Math.max(0.4, ((b - a) / 24) * 100).toFixed(2)}%;${style}"></div>`;
      const bars = wish.map(([a, b]) => bar(a, b, `top:0;height:18px;border:2px solid ${c.sun};border-radius:4px`)).join("") + ran.map(([a, b]) => bar(a, b, `top:4px;height:10px;background:${c.heat}`)).join("");
      const text = [ran.length ? `${this._t("ran")} ${time(ran.length / 12)}` : "", wish.length ? `${this._t("would")} ${time(sum(wish.map(([a, b]) => b - a)))}` : ""].filter(Boolean).join(" · ");
      return `<div style="display:flex;flex-direction:column;gap:6px"><div style="font-size:15px;display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 10px"><span style="font-weight:600">${esc(d.name)}</span><span style="color:${c.mut}">${text || this._t("not_yet")}</span></div><div style="position:relative;height:18px;border-radius:4px;background:${c.sunk};overflow:hidden">${bars}</div></div>`;
    });
    return this._card(
      this._title(this._t("when")) + rows.join("") + `<svg aria-hidden="true" width="${W}" height="16" viewBox="0 0 ${W} 16">${this._hours(Math.min(W, 499), 0, 0, 13).replace(/x="([\d.]+)"/g, (_, x) => `x="${n1((x / Math.min(W, 499)) * W)}"`)}</svg>` +
        this._legend([[this._t("ran"), c.heat, "fill"], [this._t("would"), c.sun, "ring"]]),
    );
  }

  // ---- energy

  _energy() {
    const c = this._c;
    const p = this._period;
    const tabs = `<nav aria-label="${this._t("period")}" style="display:flex;gap:4px;background:${c.sunk};padding:4px;border-radius:16px;${this._phone ? "" : "width:440px"}">${PERIODS.map((n) => `<button type="button" data-period="${n}" aria-pressed="${n === p}" style="flex:1;min-height:44px;padding:0 2px;border:0;border-radius:12px;font-size:${this._phone ? 14 : 15}px;font-weight:600;background:${n === p ? c.card : "transparent"};color:${n === p ? c.ink : c.mut}">${this._t(n)}</button>`).join("")}</nav>`;
    if (this._locked) return tabs + this._lock();
    const wait = this._wait(p);
    if (wait) return tabs + wait;
    const { total, slots, start } = this._data[p];
    const lang = this._hass.locale?.language || "en";
    const now = new Date();
    const when =
      p === "today" ? this._t("until", { t: this._clock(now.getHours() + now.getMinutes() / 60) })
      : p === "week" ? this._t("last7")
      : this._t("so_far", { p: p === "year" ? now.getFullYear() : new Intl.DateTimeFormat(lang, { month: "long" }).format(now) });
    const used = total.house_energy;
    if (used + total.solar_energy < 0.02) return tabs + this._note(this._t("no_data"));
    const share = used > 0 ? Math.round((1 - Math.min(1, total.grid_to_house_energy / used)) * 100) : 0;
    const heat = total.heat_from_sun_energy;
    const big = `<section style="background:${c.soft};color:${c.onsoft};border-radius:24px;padding:20px;display:flex;flex-direction:column;gap:6px"><span style="font-size:15px">${this._t("from_sun", { p: when })}</span><span style="font-size:48px;font-weight:650;letter-spacing:-.03em;line-height:1.05">${share}<span style="font-size:24px;font-weight:600"> %</span></span><span style="font-size:15px;line-height:1.45">${heat >= 0.05 ? this._t("of_used", { kwh: `${this._kwh(heat)} kWh` }) : this._t("of_used0")}</span></section>`;
    const bars = (W, H) =>
      slots
        ? this._card(this._title(this._t(p === "year" ? "per_month" : "per_day"), "kWh") + this._bars(W, H, slots, start, p) + this._legend([[this._t("from_the_sun"), c.sun, "fill"], [this._t("bought"), c.grid, "fill"]]))
        : "";
    const flow = (W) => this._card(this._title(this._t("flow"), `kWh, ${when}`) + this._sankey(W, total));
    if (this._phone) return tabs + flow(this._inner - 36) + big + bars(this._inner - 36, 200);
    const right = 340;
    const left = this._inner - right - this._gap;
    const figures = this._figures([["sun", this._t("made"), total.solar_energy], ["house", this._t("used"), used], ["grid", this._t("bought"), total.grid_import_energy]], 1);
    return `${tabs}<div style="display:flex;gap:${this._gap}px;align-items:stretch"><div style="width:${left}px;flex:none">${flow(left - 36)}</div>${this._stack([big, figures], "flex:1;min-width:0")}</div>${bars(this._inner - 36, 230)}`;
  }

  _lock() {
    const text = (key) => `<p style="margin:0;font-size:16px;line-height:1.5;color:${this._c.mut}">${this._t(key)}</p>`;
    const how = this._info.account?.connected ? "lock_no" : "lock_acc";
    return this._card(this._title(this._t("lock_t")) + text("lock_1") + text("lock_2") + text(how), this._phone ? "" : "max-width:720px");
  }

  /* Sources, then the house and what is stored or sold, then where it went. Down on a phone, to the right on a computer. */
  _sankey(W, t) {
    const c = this._c;
    const down = W < 560;
    const used = t.house_energy;
    const sunHouse = Math.min(t.sun_to_house_energy, used);
    const gridHouse = Math.min(t.grid_to_house_energy, used - sunHouse);
    const batHouse = Math.max(0, used - sunHouse - gridHouse);
    const sold = t.grid_export_energy;
    const sunLeft = Math.max(0, t.solar_energy - sunHouse);
    const gridBat = Math.max(0, t.grid_import_energy - gridHouse);
    const sunSold = Math.min(sold, sunLeft);
    const batSold = Math.max(0, sold - sunSold);
    const sunBat = Math.min(sunLeft - sunSold, t.battery_charge_energy);
    const tiny = Math.max(used + sunLeft, 0.01) * 0.004;
    const H = down ? 412 : 400;
    const C = down ? W : H;
    const th = down ? 16 : 18;
    const [v0, v1, v2] = down ? [66, 196, H - 64] : [118, W * 0.47, W - 150];
    const keepOut = [["battery", sunBat + gridBat, c.bat], ["grid", sold, c.grid]].filter((x) => x[1] > tiny);
    const targets = { house: used, battery: sunBat + gridBat, grid: sold };
    const total = used + sum(keepOut.map((x) => x[1]));
    const scale = (C - 28 * keepOut.length - (down ? 0 : 16)) / total;
    let u = 0;
    const place = { house: [0, c.house] };
    let edge = used * scale;
    keepOut.forEach(([k, v, color], i) => {
      const from = down ? C - sum(keepOut.slice(i).map((x) => x[1] * scale)) - 28 * (keepOut.length - 1 - i) : edge + (i ? 28 : 40);
      place[k] = [from, color];
      edge = from + v * scale;
    });
    const sources = [
      ["bat", "battery", [["house", batHouse], ["grid", batSold]], c.bat],
      ["grid", "grid", [["house", gridHouse], ["battery", gridBat]], c.grid],
      ["sun", "sun", [["house", sunHouse], ["battery", sunBat], ["grid", sunSold]], c.sun],
    ].map((s) => [...s, sum(s[2].map((x) => x[1]))]).filter((s) => s[4] > tiny);
    let out = "";
    let defs = "";
    let over = "";
    let id = 0;
    const P = (a, b) => (down ? `${n1(a)} ${n1(b)}` : `${n1(b)} ${n1(a)}`);
    const rect = (at, w, v, color) => {
      const wide = Math.max(w, 2);
      return down
        ? `<rect x="${n1(at)}" y="${n1(v)}" width="${n1(wide)}" height="${th}" rx="4" fill="${color}"/>`
        : `<rect x="${n1(v)}" y="${n1(at)}" width="${th}" height="${n1(wide)}" rx="4" fill="${color}"/>`;
    };
    const ribbon = (a, b, w, from, to, c1, c2) => {
      id += 1;
      const m = (from + to) / 2;
      const wide = Math.max(w, 1.2);
      defs += `<linearGradient id="r-${id}"${down ? ' x1="0" y1="0" x2="0" y2="1"' : ""}><stop offset="0" stop-color="${c1}" stop-opacity=".62"/><stop offset="1" stop-color="${c2}" stop-opacity=".38"/></linearGradient>`;
      return `<path d="M${P(a, from)}C${P(a, m)} ${P(b, m)} ${P(b, to)}L${P(b + wide, to)}C${P(b + wide, m)} ${P(a + wide, m)} ${P(a + wide, from)}Z" fill="url(#r-${id})"/>`;
    };
    const label = (mid, v, name, value, before, wide) => {
      const text = this._kwh(value);
      if (down) {
        const y = before ? v - 62 : v + th + 6;
        return `<div style="position:absolute;left:${n1(mid - wide / 2)}px;top:${n1(y)}px;width:${n1(wide)}px;height:56px;display:flex;flex-direction:column;align-items:center;justify-content:${before ? "flex-end" : "flex-start"};text-align:center;line-height:1.25"><span style="font-size:13px;color:${c.mut};max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${name}</span><b style="font-size:17px;font-weight:650">${text}</b></div>`;
      }
      const side = before ? `right:${n1(W - v + 12)}px;text-align:right` : `left:${n1(v + th + 12)}px;max-width:${150 - th - 12}px`;
      return `<div style="position:absolute;${side};top:${n1(mid - 24)}px;height:48px;display:flex;flex-direction:column;justify-content:center;line-height:1.25;white-space:nowrap"><span style="font-size:15px;color:${c.mut};overflow:hidden;text-overflow:ellipsis">${name}</span><b style="font-size:19px;font-weight:650">${text}</b></div>`;
    };
    // sources
    const all = sum(sources.map((s) => s[4]));
    const free = Math.max(0, C - all * scale);
    const gap = sources.length > 1 ? Math.min(free / (sources.length - 1), down ? 1e9 : 40) : 0;
    const filled = { house: 0, battery: 0, grid: 0 };
    const spots = [];
    for (const [, name, to, color, value] of sources) {
      const first = u;
      for (const [k, v] of to) {
        if (v <= 0) continue;
        if (place[k]) out += ribbon(u, place[k][0] + filled[k], v * scale, v0 + th, v1, color, place[k][1]);
        filled[k] += v * scale;
        u += v * scale;
      }
      out += rect(first, value * scale, v0, color);
      spots.push([first + (value * scale) / 2, this._t(name), value]);
      u += gap;
    }
    const apart = down ? 84 : 50;
    const spread = (list, low, high) => {
      const x = list.map((v) => Math.max(low, Math.min(high, v)));
      for (let i = x.length - 2; i >= 0; i -= 1) x[i] = Math.min(x[i], x[i + 1] - apart);
      for (let i = 0; i < x.length; i += 1) x[i] = Math.max(x[i], i ? x[i - 1] + apart : low);
      return x;
    };
    spread(spots.map((s) => s[0]), down ? 42 : 24, down ? C - 42 : C - 24).forEach((x, i) => (over += label(x, v0, spots[i][1], spots[i][2], true, 84)));
    // the middle
    out += rect(0, used * scale, v1, c.house);
    for (const [k] of keepOut) out += rect(place[k][0], targets[k] * scale, v1, place[k][1]);
    const chip = (style, text) => `<span style="position:absolute;${style};font-size:14px;font-weight:600;white-space:nowrap;line-height:1.3">${text}</span>`;
    const usedText = `${this._t("used")} ${this._kwh(used)}`;
    const outText = keepOut.map(([k, v]) => `${this._t(`to_${k}`)} ${this._kwh(v)}`);
    if (down) {
      over += chip(`left:0;top:${v1 + th + 5}px`, usedText);
      if (outText.length) over += chip(`right:0;top:${v1 - (outText.length > 1 ? 24 : -th - 5)}px;${outText.length > 1 ? `background:${c.card};border-radius:6px;padding:0 4px` : ""}`, outText.join(" · "));
    } else {
      over += chip(`left:${n1(v1 + th + 10)}px;top:8px`, usedText);
      keepOut.forEach(([k, v], i) => (over += chip(`left:${n1(v1 + th + 10)}px;top:${n1(place[k][0] + (v * scale) / 2 - 9)}px`, outText[i])));
    }
    // where it went
    const each = this._info.devices.map((d) => [esc(d.name), t[`device_${d.key}_energy`] || 0, c.sun]);
    const most = sum(each.map((e) => e[1]));
    const fit = most > used && most > 0 ? used / most : 1; // a device's usual power can be more than the house measured
    const ends = [...each.map(([a, b, k]) => [a, b * fit, k]), [this._t(down ? "other" : "rest"), Math.max(0, used - most), c.house]];
    const n = ends.length;
    let centre;
    if (down) {
      centre = ends.map((_, i) => (C / n) * (i + 0.5));
      let right = C;
      for (let i = n - 1; i >= 0; i -= 1) {
        const w = Math.max(ends[i][1] * scale, 2);
        centre[i] = Math.min(centre[i], right - w / 2);
        right = centre[i] - w / 2 - 5;
      }
      let low = 0;
      for (let i = 0; i < n; i += 1) {
        const w = Math.max(ends[i][1] * scale, 2);
        centre[i] = Math.max(centre[i], low + w / 2);
        low = centre[i] + w / 2 + 2;
      }
    } else {
      const space = Math.min(46, (C - used * scale) / Math.max(1, n - 1));
      let y = 0;
      centre = ends.map(([, v]) => {
        const m = y + (v * scale) / 2;
        y += v * scale + space;
        return m;
      });
      centre = spread(centre, 0, C);
      const over_ = centre[n - 1] + (ends[n - 1][1] * scale) / 2 - C;
      if (over_ > 0) centre = centre.map((m) => m - over_);
      const under = centre[0] - (ends[0][1] * scale) / 2;
      if (under < 0) centre = centre.map((m, i) => (i ? Math.min(m - under, C - (ends[i][1] * scale) / 2) : m - under));
    }
    const start = v1 + th + (down ? 28 : 0);
    if (down) out += `<rect x="0" y="${v1 + th - 3}" width="${n1(used * scale)}" height="31" fill="${c.house}" fill-opacity=".16"/>`;
    let from = 0;
    ends.forEach(([name, v, color], i) => {
      const w = v * scale;
      const m = centre[i];
      if (v > 0) out += ribbon(from, m - w / 2, w, start, v2, c.house, color);
      out += rect(m - Math.max(w, 2) / 2, w, v2, v > 0 ? color : c.line);
      over += label(down ? (C / n) * (i + 0.5) : Math.max(24, m), v2, name, v, false, C / n);
      from += w;
    });
    const said = `${this._t("sun")} ${this._kwh(t.solar_energy)} kWh, ${this._t("bought")} ${this._kwh(t.grid_import_energy)} kWh, ${this._t("used")} ${this._kwh(used)} kWh`;
    return `<div style="position:relative;width:${W}px;height:${H}px"><svg role="img" aria-label="${said}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="position:absolute;left:0;top:0;overflow:visible"><defs>${defs}</defs>${out}</svg>${over}</div>`;
  }

  _bars(W, H, slots, start, period) {
    const c = this._c;
    const lang = this._hass.locale?.language || "en";
    const n = slots.length;
    const [b, tp] = [26, 20];
    const most = Math.max(1, ...slots.map((s) => s.used));
    const step = 10 ** Math.floor(Math.log10(most));
    const top = [1, 2, 3, 4, 5, 6, 8, 10].map((k) => k * step).find((v) => v >= most);
    const l = 20 + 8 * this._n(top, 0).length;
    const Y = (v) => tp + (H - tp - b) * (1 - v / top);
    let out = [0, top / 2, top].map((v) => `<path d="M${l} ${n1(Y(v))}H${W}" stroke="${c.line}"/><text x="${l - 8}" y="${n1(Y(v) + 4)}" font-size="13" fill="${c.mut}" text-anchor="end">${this._n(v, v % 1 ? 1 : 0)}</text>`).join("");
    const s = (W - l) / n;
    const bw = Math.min(56, s * 0.64);
    const bar = (x, low, high, color, round) => {
      const [y, y2] = [Y(high), Y(low)];
      if (y2 - y < 0.3) return "";
      const r = round ? Math.min(4, bw / 2, (y2 - y) / 2) : 0;
      return `<path d="M${n1(x)} ${n1(y2)}V${n1(y + r)}Q${n1(x)} ${n1(y)} ${n1(x + r)} ${n1(y)}H${n1(x + bw - r)}Q${n1(x + bw)} ${n1(y)} ${n1(x + bw)} ${n1(y + r)}V${n1(y2)}Z" fill="${color}"/>`;
    };
    slots.forEach((slot, i) => {
      const x = l + s * i + (s - bw) / 2;
      const day = new Date(start);
      if (period === "year") day.setMonth(i, 1);
      else day.setDate(day.getDate() + i);
      const bought = Math.min(slot.bought, slot.used);
      const sun = slot.used - bought;
      const space = (2 * top) / (H - tp - b);
      const split = bought > space && sun > 0;
      const full = new Intl.DateTimeFormat(lang, period === "year" ? { month: "long" } : { weekday: "long", day: "numeric", month: "long" }).format(day);
      out += `<g><title>${full}: ${this._t("from_the_sun")} ${this._kwh(sun)} kWh, ${this._t("bought")} ${this._kwh(bought)} kWh</title><rect x="${n1(l + s * i)}" y="${tp}" width="${n1(s)}" height="${H - tp - b}" fill="transparent"/>${bar(x, 0, sun, c.sun, !split)}${split || !sun ? bar(x, sun ? sun + space : 0, slot.used, c.grid, true) : ""}</g>`;
      if (n === 7 && slot.used > 0) out += `<text x="${n1(x + bw / 2)}" y="${n1(Y(slot.used) - 6)}" font-size="13" font-weight="600" fill="${c.ink}" text-anchor="middle">${this._kwh(slot.used)}</text>`;
      const name = period === "month" ? String(i + 1) : new Intl.DateTimeFormat(lang, period === "year" ? { month: "narrow" } : { weekday: "short" }).format(day);
      if (n < 13 || i === 0 || (i + 1) % 5 === 0) out += `<text x="${n1(Math.min(x + bw / 2, W - 8))}" y="${H - 6}" font-size="13" fill="${c.mut}" text-anchor="middle">${name}</text>`;
    });
    return `<svg role="img" aria-label="${this._t(period === "year" ? "per_month" : "per_day")}" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${out}</svg>`;
  }
}

class CreavisionSolarStrategy extends HTMLElement {
  static getCreateSuggestions() {
    return { title: "Solar", icon: "mdi:solar-power" };
  }

  static async generate() {
    return {
      title: "Solar",
      views: [{ title: "Solar", path: "solar", type: "panel", cards: [{ type: "custom:creavision-solar" }] }],
    };
  }
}
CreavisionSolarStrategy.noEditor = true;

/* Home Assistant puts its own registry of elements in place while it starts. What was registered before is lost to it,
 * so wait for its first element. The two lists are read later, and may be filled at once. */
const lang = (document.documentElement.lang || navigator.language || "en").startsWith("ro") ? "ro" : "en";
window.customCards = window.customCards || [];
window.customStrategies = window.customStrategies || [];
if (!window.customCards.some((c) => c.type === "creavision-solar")) {
  window.customCards.push({ type: "creavision-solar", name: "Creavision Solar", description: TEXT[lang].desc });
  window.customStrategies.push({
    type: "creavision-solar", strategyType: "dashboard", name: "Creavision Solar", description: TEXT[lang].desc,
    documentationURL: "https://github.com/CreavisionTechnology/creavision-ha",
  });
}
customElements.whenDefined("home-assistant").then(() => {
  if (window.customElements.get("creavision-solar")) return;
  window.customElements.define("creavision-solar", CreavisionSolar);
  window.customElements.define("ll-strategy-dashboard-creavision-solar", CreavisionSolarStrategy);
});
