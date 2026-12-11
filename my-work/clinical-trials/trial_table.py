"""The results table: an HTML table drawn by the browser (Streamlit custom component, v2).

Why not st.dataframe: it draws on a canvas, so long text is cut without "…" and does not follow a
resized column. Here the browser cuts each cell exactly at the column edge with an ellipsis, the
full text shows on hover, the whole row is clickable (and reachable by keyboard: Tab, Enter), and a
click on a column header sorts by it.

Safety: all texts are inserted with textContent, never as HTML, because they come from the registry
and from an AI. Nothing in a trial text can run as code here.

    trial_table(columns, rows, key) -> the id of the row just clicked, or None
"""

import streamlit as st

CSS = """
/* A clean card: thin border, light header, hairlines between rows. */
.tt-wrap { max-height: 640px; overflow-y: auto; border: 1px solid #DDE3E1; border-radius: 0.75rem;
           box-shadow: 0 1px 2px rgba(21,33,30,0.04); font-family: var(--st-font, sans-serif); font-size: 0.92rem; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
th { position: sticky; top: 0; z-index: 1; background: #F7F9F8; color: #5C6B67; text-align: left;
     font-size: 0.8rem; font-weight: 550; padding: 0.6rem 0.75rem; border-bottom: 1px solid #DDE3E1;
     cursor: pointer; user-select: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
th:hover { color: #1D5C50; }
th { transition: color 140ms ease; }
th .arrow { color: #1D5C50; margin-left: 0.25rem; }
td { padding: 0.65rem 0.75rem; border-bottom: 1px solid #EDF1EF; white-space: nowrap; overflow: hidden;
     text-overflow: ellipsis; color: #15211E; transition: background-color 140ms ease, box-shadow 140ms ease; }
tbody tr:last-child td { border-bottom: none; }
tr.row { cursor: pointer; }
tr.row:hover td, tr.row:focus td { background: #F4F8F6; }
tr.row:hover td:first-child, tr.row:focus td:first-child { box-shadow: inset 2px 0 0 #1D5C50; }
tr.row:focus { outline: none; }
tr.row:focus-visible td { box-shadow: inset 0 1px 0 #1D5C50, inset 0 -1px 0 #1D5C50; }
td.num { color: #5C6B67; font-variant-numeric: tabular-nums; }
td.open { color: #63726E; }
td.restricted { font-weight: 500; }
.badge { display: inline-block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; vertical-align: middle;
         padding: 0.1rem 0.5rem; border-radius: 0.35rem; font-weight: 550; font-size: 0.8rem; }
.badge.new { background: #E8F2EE; color: #1D5C50; }
.badge.same { background: #EBF0F6; color: #34506E; }
/* When the list changes (filter or sort), the rows slide in quickly, one after the other: a clear sign
   that the list was updated. Short and small, and off for people who asked their device for less motion. */
@keyframes tt-in { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
tr.enter { animation: tt-in 260ms cubic-bezier(0.2, 0.7, 0.2, 1) both; }
@media (prefers-reduced-motion: reduce) { tr.enter { animation: none; } td, th { transition: none; } }
"""

JS = """
export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  let wrap = parentElement.querySelector('.tt-wrap');
  if (!wrap) {
    wrap = document.createElement('div');
    wrap.className = 'tt-wrap';
    wrap.sortKey = null;
    wrap.sortAsc = true;
    parentElement.appendChild(wrap);
  }

  function value(row, key) {
    const v = row[key];
    return (v && typeof v === 'object') ? v.text : v;
  }

  function sortedRows() {
    const rows = [...data.rows];
    if (!wrap.sortKey) return rows;
    const dir = wrap.sortAsc ? 1 : -1;
    return rows.sort((a, b) => {
      const x = value(a, wrap.sortKey), y = value(b, wrap.sortKey);
      if (x === null || x === undefined || x === '') return 1;   // Empty values always last.
      if (y === null || y === undefined || y === '') return -1;
      return (typeof x === 'number' && typeof y === 'number') ? (x - y) * dir
                                                              : String(x).localeCompare(String(y), 'de') * dir;
    });
  }

  function draw() {
    const table = document.createElement('table');
    const colgroup = document.createElement('colgroup');
    const head = document.createElement('tr');
    for (const col of data.columns) {
      const c = document.createElement('col');
      if (col.width) c.style.width = col.width;
      colgroup.appendChild(c);
      const th = document.createElement('th');
      th.textContent = col.label;
      if (col.help) th.title = col.help;
      if (wrap.sortKey === col.key) {
        const arrow = document.createElement('span');
        arrow.className = 'arrow';
        arrow.textContent = wrap.sortAsc ? '▲' : '▼';
        th.appendChild(arrow);
      }
      th.onclick = () => {
        wrap.sortAsc = (wrap.sortKey === col.key) ? !wrap.sortAsc : true;
        wrap.sortKey = col.key;
        draw();
      };
      head.appendChild(th);
    }
    const thead = document.createElement('thead');
    thead.appendChild(head);
    table.appendChild(colgroup);
    table.appendChild(thead);

    const tbody = document.createElement('tbody');
    const shown = sortedRows();
    const signature = shown.map(r => r.id).join(',');
    const changed = signature !== wrap.lastSignature;  // Animate only when the list really changed.
    wrap.lastSignature = signature;
    shown.forEach((row, i) => {
      const tr = document.createElement('tr');
      tr.className = changed ? 'row enter' : 'row';
      if (changed) tr.style.animationDelay = Math.min(i, 15) * 18 + 'ms';
      tr.tabIndex = 0;
      const open = () => setTriggerValue('opened', row.id);
      tr.onclick = open;
      tr.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } };
      for (const col of data.columns) {
        const td = document.createElement('td');
        const cell = row[col.key];
        const text = (cell && typeof cell === 'object') ? cell.text : (cell ?? '');
        if (col.kind === 'badge' && cell) {
          const span = document.createElement('span');
          span.className = 'badge ' + cell.style;
          span.textContent = text;
          td.appendChild(span);
        } else {
          td.textContent = (col.suffix && text !== '') ? text + col.suffix : text;
          if (cell && typeof cell === 'object' && cell.style) td.className = cell.style;
          if (col.kind === 'num') td.className = 'num';
        }
        td.title = String(text);  // Full text on hover.
        tr.appendChild(td);
      }
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.replaceChildren(table);
  }

  draw();
}
"""

_component = st.components.v2.component("trial_table", css=CSS, js=JS)


def trial_table(columns: list[dict], rows: list[dict], key: str) -> str | None:
    """Draw the table; returns the id of the row clicked in this rerun, else None.

    columns: [{"key", "label", "width" (CSS, optional), "help" (optional), "kind": "num"|"badge"|None,
               "suffix" (optional, e.g. " km")}]
    rows: [{"id": ..., <column key>: text | number | {"text": ..., "style": css class}}]
    """
    result = _component(data={"columns": columns, "rows": rows}, key=key, on_opened_change=lambda: None)
    return getattr(result, "opened", None)
