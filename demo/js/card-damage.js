// Card 1: average review score by days late, the promised day marked. cards.damage_curve
// comes straight from the damage_curve view (contract D8), days -10..14.
window.Demo = window.Demo || {};

(function (Demo) {
  const { svg, el, scaleLinear, mount } = Demo.svgHelpers;

  function renderDamageCard(cards) {
    const days = cards.damage_curve.days;
    const host = document.querySelector("#card-damage .chart");

    const w = 560, h = 220;
    const pad = { l: 34, r: 14, t: 16, b: 24 };
    const x = scaleLinear(days[0].d, days[days.length - 1].d, pad.l, w - pad.r);
    const y = scaleLinear(1, 5, h - pad.b, pad.t);

    const s = svg(w, h);

    for (const star of [1, 2, 3, 4, 5]) {
      s.appendChild(el("line", { x1: pad.l, y1: y(star), x2: w - pad.r, y2: y(star), class: "grid" }));
      s.appendChild(el("text", { x: pad.l - 6, y: y(star) + 3, class: "axis-label", "text-anchor": "end" }, star));
    }
    s.appendChild(el("line", { x1: pad.l, y1: h - pad.b, x2: w - pad.r, y2: h - pad.b, class: "axis" }));

    const x0 = x(0);
    s.appendChild(el("line", { x1: x0, y1: pad.t, x2: x0, y2: h - pad.b, class: "marker" }));
    s.appendChild(el("text", { x: x0 + 4, y: pad.t + 8, class: "marker-label" }, "promised day"));

    const pathD = days.map((row, i) => `${i === 0 ? "M" : "L"} ${x(row.d).toFixed(1)} ${y(row.mean_score).toFixed(1)}`).join(" ");
    s.appendChild(el("path", { d: pathD, class: "line" }));

    for (const row of days) {
      s.appendChild(el("circle", {
        cx: x(row.d), cy: y(row.mean_score), r: row.d === 0 ? 3.5 : 2,
        class: row.d === 0 ? "dot dot-today" : "dot",
      }));
    }

    for (const d of [-10, -5, 0, 5, 10, 14]) {
      s.appendChild(el("text", { x: x(d), y: h - pad.b + 14, class: "axis-label", "text-anchor": "middle" }, d));
    }

    mount(host, s);
  }

  Demo.renderDamageCard = renderDamageCard;
})(window.Demo);
