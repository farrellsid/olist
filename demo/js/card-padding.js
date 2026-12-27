// Card 3: the padding slider by state. cards.padding.by_state and cards.padding.breakeven share
// the (customer_state, high_late_month) grain (contract D9); rows below the n threshold carry
// only {customer_state, high_late_month, n, note: "too few orders"} and nothing else.
window.Demo = window.Demo || {};

(function (Demo) {
  function renderPaddingCard(cards) {
    const padding = cards.padding;
    const root = document.getElementById("card-padding");
    const stateSelect = root.querySelector("#padding-state");
    const hlmCheckbox = root.querySelector("#padding-hlm");
    const kSlider = root.querySelector("#padding-k");
    const kLabel = root.querySelector("#padding-k-label");
    const tooFew = root.querySelector("#padding-too-few");
    const lateShareOut = root.querySelector("#padding-late-share");
    const starsSavedOut = root.querySelector("#padding-stars-saved");
    const breakevenList = root.querySelector("#padding-breakeven");

    const key = (r) => `${r.customer_state}|${r.high_late_month}`;
    const byState = new Map(padding.by_state.map((r) => [key(r), r]));
    const breakevenByState = new Map(padding.breakeven.rows.map((r) => [key(r), r]));

    const states = [...new Set(padding.by_state.map((r) => r.customer_state))].sort();
    for (const st of states) {
      const opt = document.createElement("option");
      opt.value = st;
      opt.textContent = st;
      stateSelect.appendChild(opt);
    }
    stateSelect.value = states.includes("SP") ? "SP" : states[0];

    function render() {
      const st = stateSelect.value;
      const hlm = hlmCheckbox.checked;
      const row = byState.get(`${st}|${hlm}`);
      const k = Number(kSlider.value);
      kLabel.textContent = k;

      if (!row || row.note) {
        tooFew.hidden = false;
        lateShareOut.textContent = "";
        starsSavedOut.textContent = "";
        breakevenList.innerHTML = "";
        return;
      }
      tooFew.hidden = true;

      lateShareOut.textContent = `${(row.late_share_k0 * 100).toFixed(1)} % of ${st}'s orders are late today.`;

      let saved = 0;
      for (let i = 0; i < k && i < row.stars_saved_per_1000.length; i++) {
        saved += row.stars_saved_per_1000[i].cap7;
      }
      starsSavedOut.textContent = k === 0
        ? "Move the slider to add promised days and see how many stars they would likely save."
        : `Adding ${k} promised day${k > 1 ? "s" : ""} would save about ${saved.toFixed(0)} stars per 1,000 orders (using only the credible part of the curve).`;

      const beRow = breakevenByState.get(`${st}|${hlm}`);
      breakevenList.innerHTML = "";
      if (beRow && beRow.by_assumption) {
        for (const a of beRow.by_assumption) {
          const li = document.createElement("li");
          li.textContent = a.sentence;
          breakevenList.appendChild(li);
        }
      }
    }

    stateSelect.addEventListener("change", render);
    hlmCheckbox.addEventListener("change", render);
    kSlider.addEventListener("input", render);
    render();
  }

  Demo.renderPaddingCard = renderPaddingCard;
})(window.Demo);
