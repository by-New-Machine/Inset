"""Local search and the list-detail presentation of Tabs."""

JS_SEARCH = """\
  function readingNode(parent, tag, cls, text) {
    const node = document.createElement(tag);
    node.className = cls;
    if (text !== undefined) node.textContent = text;
    if (tag === "button") node.type = "button";
    parent?.appendChild(node);
    return node;
  }

  function lineIcon(d, viewBox = "0 0 20 20") {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "line-icon");
    svg.setAttribute("viewBox", viewBox);
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", d);
    svg.appendChild(path);
    return svg;
  }

  function searchField(parent, label, filter) {
    const box = readingNode(parent, "div", "search-field");
    box.appendChild(lineIcon("M14.4 8.6a5.8 5.8 0 1 1-11.6 0 5.8 5.8 0 0 1 11.6 0ZM13 13l4.4 4.4"));
    const input = readingNode(box, "input", "tbl-filter");
    input.type = "search";
    input.placeholder = label;
    input.setAttribute("aria-label", label);
    input.autocomplete = "off";
    const clear = readingNode(box, "button", "search-clear");
    clear.setAttribute("aria-label", uiText("Очистить поиск", "Clear search"));
    clear.appendChild(lineIcon("M5 5l10 10M5 15 15 5"));
    clear.hidden = true;
    function update() {
      clear.hidden = !input.value;
      filter(input.value.trim().toLowerCase());
    }
    function reset() {
      input.value = "";
      update();
      input.focus({ preventScroll: true });
    }
    input.addEventListener("input", update);
    input.addEventListener("keydown", e => {
      if (e.key !== "Escape" || !input.value || e.isComposing) return;
      e.preventDefault();
      e.stopPropagation();
      reset();
    });
    clear.addEventListener("click", reset);
    return input;
  }

  function emptySearch() {
    const message = readingNode(null, "div", "empty-search");
    message.setAttribute("role", "status");
    // A lens over two offset sheets, with the lines behind the lens omitted.
    const sheets = lineIcon("M23 37 15 33Q12 31 15 29L27 23M65 26 71 29Q74 31 71 33L46 46Q43 48 40 46L32 42M15 39 17 40M26 45 40 52Q43 54 46 52L71 39", "0 0 80 58");
    const lens = lineIcon("M65 18a17 12 0 1 1-34 0 17 12 0 1 1 34 0ZM31 18v3a17 12 0 0 0 6 9L12 44q-3 2 0 4t6 0l25-15a17 12 0 0 0 22-12v-3", "0 0 80 58");
    sheets.appendChild(lens.firstChild);
    message.appendChild(sheets);
    readingNode(message, "strong", "empty-title", uiText("Ничего не найдено", "No matches"));
    readingNode(message, "span", "empty-hint", uiText("Попробуй другое слово", "Try another search"));
    return message;
  }
"""

JS_LIST = """\
  let listSerial = 0;
  const listIcons = {
    radii: "M3 17v-6a8 8 0 0 1 8-8h6M7 17v-6a4 4 0 0 1 4-4h6",
    spring: "M10 2v1.5l-4.1 1.4a.6.6 0 0 0 .04 1.15l8.12 2.26a.62.62 0 0 1 0 1.2l-8.12 2.26a.62.62 0 0 0 0 1.2l8.12 2.26a.55.55 0 0 1 .04 1.04L10 17.5v.5",
    ease: "M7 1.75h6a2.25 2.25 0 0 1 2.25 2.25v12A2.25 2.25 0 0 1 13 18.25H7A2.25 2.25 0 0 1 4.75 16V4A2.25 2.25 0 0 1 7 1.75ZM5 11h10M9 14.5h2",
    Plot: "M2 13.5c2.5 0 3.8-7 6.5-7 2.3 0 2.9 4.25 5 4.25 2.35 0 3.4-5 4.5-7M2.5 16.5h15",
    Stack: "M10 2.5 18 7l-8 4.5L2 7zM2 10.5l8 4.25 8-4.25M2 14l8 4 8-4",
  };
  const listNote = "M5 2.5h7l4 4v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2ZM11.5 3v4h4M6.5 10h6M6.5 13h4";

  function listSearch(index, p, search) {
    let parent = index;
    if (elements[spec.root].props === p && spec.title && spec.title !== "EXPLAIN") {
      parent = readingNode(index, "div", "list-bar");
      readingNode(parent, "h2", "list-heading", spec.title);
    }
    return searchField(parent, uiText("Поиск", "Search"), search);
  }

  function revealEntry(scroll, row) {
    if (!row || !scroll.clientHeight) return;
    const box = scroll.getBoundingClientRect();
    const item = row.button.getBoundingClientRect();
    if (item.top < box.top || item.height > box.height) scroll.scrollTop += item.top - box.top;
    else if (item.bottom > box.bottom) scroll.scrollTop += item.bottom - box.bottom;
  }

  function listButton(parent, tab, icon) {
    const button = readingNode(parent, "button", "list-row");
    button.id = "iui-list-" + ++listSerial;
    button.setAttribute("aria-controls", button.id + "-pane");
    button.tabIndex = -1;
    if (icon) button.appendChild(lineIcon(icon));
    const text = readingNode(button, "span", "list-copy");
    readingNode(text, "span", "list-label", tab.label);
    if (tab.summary) readingNode(text, "span", "list-summary", tab.summary);
    return button;
  }

  function entrySearchText(tab, child, pane) {
    const heading = child.props?.title || pane.querySelector(":scope > .lab .lab-title, :scope > .iui-panel > .topbar .bracket")?.textContent;
    const text = child.type === "Text" ? child.props?.text : "";
    return [tab.label, tab.summary, tab.group, tab.bracket, heading, text].join(" ").toLowerCase();
  }

  function showListSource(pane, source) {
    if (!source) return;
    const note = readingNode(null, "span", "list-source", source);
    const title = pane.querySelector(":scope > .lab:only-child > .lab-head > .lab-title, :scope > .plot-wrap:only-child > .plot-meta > .plot-title");
    if (!title) {
      pane.prepend(note);
      return;
    }
    // Keep the content's own heading and spacing when identifying its source.
    const heading = readingNode(null, "div", "list-caption");
    title.replaceWith(heading);
    heading.append(title, note);
  }

  function hasOwnHeading(child) {
    if (String(child.props?.title || "").trim()) return true;
    const panel = child.type === "Stack" && child.props?.surface === "panel";
    const first = panel ? elements[child.children?.[0]] : child;
    return first?.type === "Topbar" && !first.visible && Boolean(String(first.props?.bracket || "").trim());
  }

  function listEntry(parent, detail, tab, fallback) {
    const child = elements[tab.child];
    const drawing = child.type === "Blueprint" && child.props?.figure;
    const button = listButton(parent, tab, listIcons[drawing || child.type] || fallback);
    const pane = readingNode(detail, "section", "list-page");
    pane.id = button.getAttribute("aria-controls");
    pane.setAttribute("aria-labelledby", button.id);
    if (child.type === "Text") pane.tabIndex = 0;
    pane.hidden = true;
    const heading = String(tab.bracket || "").trim();
    if (heading || !(drawing || hasOwnHeading(child))) {
      readingNode(pane, "h3", "list-title", heading || tab.label);
    }
    pane.appendChild(buildElement(tab.child));
    showListSource(pane, provenanceText(tab));
    return { tab, button, pane, index: entrySearchText(tab, child, pane) };
  }

  function listIndex(tabs, parent, detail) {
    const groups = [];
    // Keep a single text column even when search hides the only illustrated row.
    const fallback = tabs.some(tab => elements[tab.child].type !== "Text") ? listNote : null;
    const rows = tabs.map(tab => {
      let group = groups.at(-1);
      if (!group || group.name !== tab.group) {
        const node = readingNode(parent, "div", "list-group");
        group = { node, name: tab.group, rows: [] };
        if (tab.group) {
          node.setAttribute("role", "group");
          node.setAttribute("aria-label", tab.group);
          const label = readingNode(node, "div", "list-group-label", tab.group);
          group.count = readingNode(label, "span", "list-count");
        }
        groups.push(group);
      }
      const row = listEntry(group.node, detail, tab, fallback);
      group.rows.push(row);
      return row;
    });
    function filter(query) {
      const visible = rows.filter(row => {
        row.button.hidden = !row.index.includes(query);
        return !row.button.hidden;
      });
      for (const group of groups) {
        const count = group.rows.filter(row => !row.button.hidden).length;
        group.node.hidden = !count;
        if (group.count) group.count.textContent = String(count);
      }
      return visible;
    }
    return { rows, filter };
  }

  function listDestination(key, idx, last) {
    if (key === "ArrowDown") return Math.min(last, idx + 1);
    if (key === "ArrowUp") return idx < 0 ? last : Math.max(0, idx - 1);
    if (idx < 0) return -1;
    switch (key) {
      case "Home": return 0;
      case "End": return last;
      case "PageDown": return Math.min(last, idx + 10);
      case "PageUp": return Math.max(0, idx - 10);
      default: return -1;
    }
  }

  function listKeys(e, visible, field, open, focus) {
    if (e.defaultPrevented || e.isComposing || !visible.length || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target === field && e.key === "Enter") {
      e.preventDefault();
      open(visible[0]);
      return;
    }
    const idx = visible.findIndex(row => row.button === e.target);
    if (idx === -1 && e.target !== field) return;
    const next = listDestination(e.key, idx, visible.length - 1);
    if (next < 0) return;
    e.preventDefault();
    focus(visible[next]);
  }

  function buildList(p) {
    const wrap = readingNode(null, "div", "reader");
    const grid = readingNode(wrap, "div", "reader-grid");
    const index = readingNode(grid, "nav", "list-index");
    index.setAttribute("aria-label", spec.title || uiText("Разделы", "Sections"));
    const field = listSearch(index, p, search);
    const scroll = readingNode(index, "div", "list-scroll");
    const detail = readingNode(grid, "div", "list-detail");
    const back = readingNode(detail, "button", "list-back", uiText("К списку", "Back to list"));
    back.prepend(lineIcon("M12 4 6 10l6 6"));
    const empty = emptySearch();
    empty.classList.add("list-empty");
    grid.appendChild(empty);
    const { rows, filter } = listIndex(p.tabs, scroll, detail);
    const boundRow = () => p.bind && rows.find(row => row.tab.id === String(state[p.bind]));
    const narrow = () => getComputedStyle(back).display !== "none";
    let selected = boundRow() || rows[0], visible = rows, savedTop = 0;
    let tabStop, shown;
    const feedback = visualFeedback();

    function reveal(node, offset) {
      const start = { opacity: 0.72 };
      if (offset) start.transform = `translateX(${offset}px)`;
      feedback.play(node, [start, { opacity: 1, transform: "none" }], offset ? 160 : 120);
    }

    function setStop(row) {
      if (row === tabStop) return;
      if (tabStop) tabStop.button.tabIndex = -1;
      if (row) row.button.tabIndex = 0;
      tabStop = row;
    }

    function display(row) {
      setStop(row);
      if (shown === row) return;
      feedback.stop();
      empty.hidden = Boolean(row);
      detail.hidden = !row;
      if (shown) {
        shown.pane.hidden = true;
        shown.button.removeAttribute("aria-current");
      }
      if (row) {
        row.pane.hidden = false;
        row.button.setAttribute("aria-current", "true");
        back.setAttribute("aria-describedby", row.button.id);
      }
      shown = row;
    }

    function search(query) {
      feedback.stop();
      grid.classList.remove("reading");
      visible = filter(query);
      scroll.scrollTop = 0;
      // Filtering previews a match without changing a bound selection.
      display(visible.includes(selected) ? selected : visible[0]);
      revealEntry(scroll, shown);
    }

    function choose(row) {
      selected = row;
      display(row);
      if (p.bind && state[p.bind] !== row.tab.id) {
        state[p.bind] = row.tab.id;
        notify();
      }
    }

    function open(row, animate = false) {
      const changed = shown !== row;
      choose(row);
      if (document.activeElement === field) row.button.focus({ preventScroll: true });
      savedTop = scroll.scrollTop;
      grid.classList.add("reading");
      const small = narrow();
      if (small) back.focus({ preventScroll: true });
      if (!animate) feedback.stop();
      else if (small) reveal(detail, 6);
      else if (changed) reveal(detail, 0);
    }

    function close(event) {
      feedback.stop();
      grid.classList.remove("reading");
      scroll.scrollTop = savedTop;
      revealEntry(scroll, selected);
      selected.button.focus({ preventScroll: true });
      if (event?.detail) reveal(index, -6);
    }

    for (const row of rows) {
      row.button.addEventListener("click", e => open(row, e.detail !== 0));
      row.button.addEventListener("focus", () => setStop(row));
    }
    index.addEventListener("focusin", () => grid.classList.remove("reading"));
    index.addEventListener("keydown", e => listKeys(e, visible, field, open, row => {
      row.button.focus({ preventScroll: true });
      revealEntry(scroll, row);
      if (!narrow()) choose(row);
    }));
    back.addEventListener("click", close);
    detail.addEventListener("keydown", e => {
      if (e.target.closest(".reader") !== wrap || e.target.closest(".lab")) return;
      if (e.key === "Escape" && !e.defaultPrevented && !e.isComposing && narrow()) {
        e.stopPropagation();
        close();
      }
    });
    if (p.bind) subscribers.push(() => {
      const row = boundRow();
      if (!row || row === selected) return;
      selected = row;
      if (!visible.includes(row)) {
        field.value = "";
        field.dispatchEvent(new Event("input"));
      } else {
        display(row);
        revealEntry(scroll, row);
      }
    });
    display(selected);
    filter("");
    if (p.bind) requestAnimationFrame(() => revealEntry(scroll, shown));
    return wrap;
  }
"""
