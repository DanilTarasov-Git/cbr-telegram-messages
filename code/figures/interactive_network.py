"""Interactive channel network (companion to Figure 8 of the paper).

Reads the released node and edge tables and writes a self-contained HTML page in which channels are shown by their
Telegram channel id, not by name. Forwards and text copies can be switched on and off and filtered by the number of
links per channel pair (the paper's figures use at least two forwards or ten copies).

    python3 -I code/figures/interactive_network.py            # writes outputs/interactive_network.html
"""
import json
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
T = REPO / "data" / "tables" / "paper"
OUT = REPO / "outputs"
OUT.mkdir(exist_ok=True)

GROUP_EN = {"банки, брокеры и РБК": "banks, brokers and the RBC group", "сетка взаимных копий": "financial mutual-copy cluster",
            "агентства и СМИ": "news agencies and major media", "политические": "political and opinion channels",
            "прочие финансовые и крипто": "other financial and crypto channels", "Банк России": "the Bank of Russia"}
COLORS = {"banks, brokers and the RBC group": "#2E86AB", "financial mutual-copy cluster": "#C0392B",
          "news agencies and major media": "#7B4FB0", "political and opinion channels": "#E67E22",
          "other financial and crypto channels": "#27AE60", "the Bank of Russia": "#222831"}

nodes = pd.read_csv(T / "05_nodes.csv")
nodes["group"] = nodes["контур"].map(GROUP_EN)
assert nodes.group.notna().all(), nodes.loc[nodes.group.isna(), "контур"].unique()
fw = pd.read_csv(T / "05_forwards_edges_panel.csv").rename(columns={"src": "source", "channel_id": "target"})
cp = pd.read_csv(T / "05_copies_edges_panel.csv").rename(columns={"src_id": "source", "dst_id": "target"})
ids = set(nodes.channel_id)
links = ([dict(source=int(r.source), target=int(r.target), n=int(r.n), kind="forward") for r in fw.itertuples() if r.source in ids and r.target in ids]
         + [dict(source=int(r.source), target=int(r.target), n=int(r.n), kind="copy") for r in cp.itertuples() if r.source in ids and r.target in ids])
data = dict(nodes=[dict(id=int(r.channel_id), group=r.group, echo=None if pd.isna(r.эхо) else round(float(r.эхо), 3),
                        pairs=int(r.пар), subs=None if pd.isna(r.подписчики) else int(r.подписчики)) for r in nodes.itertuples()],
            links=links, colors=COLORS)

HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Channel network</title>
<style>
 body{margin:0;font:13px/1.4 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#222831;background:#fff}
 header{padding:12px 16px 4px} h1{font-size:17px;margin:0 0 4px} p{margin:2px 0;color:#5E6470;max-width:900px}
 #controls{display:flex;flex-wrap:wrap;gap:14px;align-items:center;padding:6px 16px}
 #legend{display:flex;flex-wrap:wrap;gap:10px;padding:2px 16px 6px} .sw{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px}
 svg{width:100%;height:calc(100vh - 170px);min-height:420px;display:block;border-top:1px solid #E3E6EA}
 #tip{position:fixed;pointer-events:none;background:#fff;border:1px solid #C9CDD3;border-radius:4px;padding:6px 8px;font-size:12px;display:none}
</style></head><body>
<header><h1>Forwards and text copies between the channels of the panel</h1>
<p>Companion to Figure 8 of Tarasov and Noskov (2026), <i>Three Hours of Echo</i>. Channels are shown by Telegram channel id;
names and types are in <code>data/channels.csv</code>. Arrows run from the source channel to the receiving channel.
Circle area is proportional to the channel's post–message observations; color is the network group (Table C1).
A text match can reflect a common source rather than copying between the two channels.</p></header>
<div id="controls">
 <label><input type="checkbox" id="showF" checked> forwards (solid)</label>
 <label>min forwards per pair <input type="range" id="minF" min="1" max="50" value="2"> <b id="vF">2</b></label>
 <label><input type="checkbox" id="showC" checked> copies (dashed)</label>
 <label>min copies per pair <input type="range" id="minC" min="1" max="200" value="10"> <b id="vC">10</b></label>
 <button id="reset">reset layout</button>
</div><div id="legend"></div>
<svg></svg><div id="tip"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"></script>
<script>
const DATA = __DATA__;
const svg = d3.select("svg"), tip = d3.select("#tip");
const W = () => svg.node().clientWidth, H = () => svg.node().clientHeight;
const g = svg.append("g");
svg.call(d3.zoom().scaleExtent([0.3, 6]).on("zoom", e => g.attr("transform", e.transform)));
svg.append("defs").selectAll("marker").data(["forward", "copy"]).join("marker").attr("id", d => "m" + d)
  .attr("viewBox", "0 -4 8 8").attr("refX", 8).attr("markerUnits", "userSpaceOnUse").attr("markerWidth", 7).attr("markerHeight", 7).attr("orient", "auto")
  .append("path").attr("d", "M0,-4L8,0L0,4").attr("fill", d => d === "forward" ? "#8A8F98" : "#A98BD1");
const leg = d3.select("#legend");
Object.entries(DATA.colors).forEach(([k, c]) => leg.append("span").html(`<span class="sw" style="background:${c}"></span>${k}`));
const r = d3.scaleSqrt().domain([0, d3.max(DATA.nodes, d => d.pairs)]).range([3, 22]);
const byId = new Map(DATA.nodes.map(d => [d.id, d]));
let sim, linkSel, nodeSel, labelSel;
function draw() {
  const showF = d3.select("#showF").property("checked"), showC = d3.select("#showC").property("checked");
  const minF = +d3.select("#minF").property("value"), minC = +d3.select("#minC").property("value");
  d3.select("#vF").text(minF); d3.select("#vC").text(minC);
  const L = DATA.links.filter(l => (l.kind === "forward" && showF && l.n >= minF) || (l.kind === "copy" && showC && l.n >= minC))
                      .map(l => ({...l, source: byId.get(l.source), target: byId.get(l.target)}));
  const active = new Set(L.flatMap(l => [l.source.id, l.target.id]));
  const N = DATA.nodes.filter(d => active.has(d.id));
  const w = d3.scaleLog().domain([1, d3.max(DATA.links, l => l.n)]).range([0.5, 5]);
  linkSel = g.selectAll("line").data(L, l => l.kind + l.source.id + "-" + l.target.id).join("line")
    .attr("stroke", l => l.kind === "forward" ? "#8A8F98" : "#A98BD1").attr("stroke-opacity", 0.55)
    .attr("stroke-width", l => w(l.n)).attr("stroke-dasharray", l => l.kind === "copy" ? "4 3" : null)
    .attr("marker-end", l => "url(#m" + l.kind + ")");
  nodeSel = g.selectAll("circle").data(N, d => d.id).join("circle").attr("r", d => r(d.pairs))
    .attr("fill", d => DATA.colors[d.group]).attr("stroke", "#fff").attr("stroke-width", 1)
    .on("mousemove", (e, d) => tip.style("display", "block").style("left", (e.clientX + 12) + "px").style("top", (e.clientY + 12) + "px")
      .html(`<b>channel ${d.id}</b><br>${d.group}<br>post–message observations: ${d.pairs.toLocaleString("en")}<br>` +
            `echo: ${d.echo === null ? "–" : Math.round(100 * d.echo) + "%"}<br>subscribers (May 2026): ${d.subs === null ? "–" : d.subs.toLocaleString("en")}<br>` +
            `links shown: ${L.filter(l => l.source.id === d.id).length} out, ${L.filter(l => l.target.id === d.id).length} in`))
    .on("mouseleave", () => tip.style("display", "none"))
    .call(d3.drag().on("start", (e, d) => { if (!e.active) sim.alphaTarget(0.2).restart(); d.fx = d.x; d.fy = d.y; })
                   .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
                   .on("end", (e, d) => { if (!e.active) sim.alphaTarget(0); }));
  labelSel = g.selectAll("text").data(N.filter(d => d.pairs >= 300), d => d.id).join("text")
    .attr("font-size", 9).attr("fill", "#5E6470").attr("pointer-events", "none").text(d => d.id);
  if (sim) sim.stop();
  sim = d3.forceSimulation(N).force("link", d3.forceLink(L).distance(70).strength(0.15))
    .force("charge", d3.forceManyBody().strength(-120)).force("center", d3.forceCenter(W() / 2, H() / 2))
    .force("collide", d3.forceCollide(d => r(d.pairs) + 2))
    .on("tick", () => {
      linkSel.each(function (l) {
        const dx = l.target.x - l.source.x, dy = l.target.y - l.source.y, len = Math.hypot(dx, dy) || 1, rt = r(l.target.pairs) + 2;
        d3.select(this).attr("x1", l.source.x).attr("y1", l.source.y).attr("x2", l.target.x - dx / len * rt).attr("y2", l.target.y - dy / len * rt);
      });
      nodeSel.attr("cx", d => d.x).attr("cy", d => d.y);
      labelSel.attr("x", d => d.x + r(d.pairs) + 2).attr("y", d => d.y + 3);
    });
}
d3.selectAll("#showF,#showC,#minF,#minC").on("input", draw);
d3.select("#reset").on("click", () => { DATA.nodes.forEach(d => { d.fx = d.fy = null; }); draw(); });
draw();
</script></body></html>
"""
(OUT / "interactive_network.html").write_text(HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False)), encoding="utf-8")
print(f"{len(data['nodes'])} channels, {len(links)} channel pairs -> {OUT / 'interactive_network.html'}")
