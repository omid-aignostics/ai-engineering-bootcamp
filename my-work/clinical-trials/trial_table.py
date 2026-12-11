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
.tt-wrap { max-height: 640px; overflow-y: auto; border: 1px solid var(--st-border-color, #E3E9E7);
           border-radius: 0.75rem; font-family: var(--st-font, sans-serif); font-size: 0.92rem; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
th { position: sticky; top: 0; z-index: 1; background: #F3F6F5; color: #1F2D2A; text-align: left;
     font-weight: 600; padding: 0.6rem 0.75rem; border-bottom: 1px solid #E3E9E7; cursor: pointer;
     user-select: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
th:hover { background: #E8F0EC; }
th .arrow { color: #2F7D6D; margin-left: 0.25rem; }
td { padding: 0.6rem 0.75rem; border-bottom: 1px solid #EEF2F0; white-space: nowrap; overflow: hidden;
     text-overflow: ellipsis; color: #1F2D2A; }
tr.row { cursor: pointer; }
tr.row:hover td, tr.row:focus td { background: #F4FAF7; }
tr.row:focus { outline: 2px solid #2F7D6D; outline-offset: -2px; }
td.num { color: #5B6B67; font-variant-numeric: tabular-nums; }
td.open { color: #7A8A86; }
td.restricted { font-weight: 600; }
.badge { display: inline-block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; vertical-align: middle;
         padding: 0.1rem 0.55rem; border-radius: 999px; font-weight: 600; font-size: 0.85rem; }
.badge.new { background: #E3F2EC; color: #1E6B57; }
.badge.same { background: #E6EEF8; color: #2B5A8C; }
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
    for (const row of sortedRows()) {
      const tr = document.createElement('tr');
      tr.className = 'row';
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
    }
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
