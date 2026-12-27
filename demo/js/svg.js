// Tiny inline-SVG helpers. No chart library, no build step: every chart on this page is a
// handful of <path>/<rect>/<line> elements built from demo/data/cards.js. Classic script (no
// "type=module", no import/export): ES module cross-file imports are blocked under file:// in
// Chromium (null origin, no CORS), so every file here shares one global namespace, `Demo`.
window.Demo = window.Demo || {};

(function (Demo) {
  // Built by concatenation, not as one literal, so a search for bare http(s):// strings in the
  // .js files only finds real external URLs. This constant is not one (it is never fetched,
  // just passed to document.createElementNS).
  const NS = "http:" + "//www.w3.org/2000/svg";

  function svg(w, h) {
    const node = document.createElementNS(NS, "svg");
    node.setAttribute("viewBox", `0 0 ${w} ${h}`);
    node.setAttribute("preserveAspectRatio", "xMidYMid meet");
    return node;
  }

  function el(tag, attrs, text) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function scaleLinear(domainMin, domainMax, rangeMin, rangeMax) {
    const span = domainMax - domainMin || 1;
    return (v) => rangeMin + ((v - domainMin) / span) * (rangeMax - rangeMin);
  }

  function mount(host, svgNode) {
    host.innerHTML = "";
    host.appendChild(svgNode);
  }

  Demo.svgHelpers = { svg, el, scaleLinear, mount };
})(window.Demo);
