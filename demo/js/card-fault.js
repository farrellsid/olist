// Card 2: the seller-rating histogram (raw vs fault-adjusted), the "N of M sellers below 4.0
// would clear it" counter, the before-arrival line, and the fault-rule selector. The histogram
// itself only ships the "default" fault rule (sql/31_seller_rating_recompute.sql);
// the selector changes the counter and the guardrail numbers, not the bars.
window.Demo = window.Demo || {};

(function (Demo) {
  const { svg, el, scaleLinear, mount } = Demo.svgHelpers;

  function renderFaultCard(cards) {
    const fault = cards.fault;
    const timing = cards.timing;
    const root = document.getElementById("card-fault");
    const toggle = root.querySelector("#fault-toggle");
    const defSelect = root.querySelector("#fault-def");
    const counter = root.querySelector("#fault-counter");
    const chartHost = root.querySelector(".chart");
    const beforeLine = root.querySelector("#before-arrival-line");

    const tenths = Math.round(timing.review_timing.late_before_arrival_share * 10);
    beforeLine.textContent = `${tenths} in 10 late-order reviews were written before the parcel arrived.`;

    function draw() {
      const adjusted = toggle.checked;
      const bins = fault.histogram.bins;

      const w = 560, h = 200;
      const pad = { l: 26, r: 10, t: 10, b: 20 };
      const x = scaleLinear(1.0, 5.0, pad.l, w - pad.r);
      const maxCount = Math.max(...bins.map((b) => Math.max(b.raw_mean, b.adj_default)));
      const y = scaleLinear(0, maxCount, h - pad.b, pad.t);
      const barW = (w - pad.l - pad.r) / bins.length;

      const s = svg(w, h);
      s.appendChild(el("line", { x1: pad.l, y1: h - pad.b, x2: w - pad.r, y2: h - pad.b, class: "axis" }));

      for (const b of bins) {
        const v = adjusted ? b.adj_default : b.raw_mean;
        if (v === 0) continue;
        s.appendChild(el("rect", {
          x: x(b.bin) + 0.5, y: y(v), width: Math.max(barW - 1, 1), height: (h - pad.b) - y(v),
          class: "bar",
        }));
      }

      const x4 = x(4.0);
      s.appendChild(el("line", { x1: x4, y1: pad.t, x2: x4, y2: h - pad.b, class: "marker" }));
      s.appendChild(el("text", { x: x4 + 3, y: pad.t + 8, class: "marker-label" }, "4.0 stars"));
      for (const star of [1, 2, 3, 4, 5]) {
        s.appendChild(el("text", { x: x(star), y: h - pad.b + 12, class: "axis-label", "text-anchor": "middle" }, star));
      }

      mount(chartHost, s);

      const def = defSelect.value;
      const cross = fault.crossings[def].cross_40;
      const below = fault.crossings.below_40;
      counter.textContent = `${cross} of ${below} sellers below 4.0 would clear it.`;
    }

    toggle.addEventListener("change", draw);
    defSelect.addEventListener("change", draw);
    draw();
  }

  Demo.renderFaultCard = renderFaultCard;
})(window.Demo);
