// The "how we know" fold: send-rule check, density break, kink grid (honest CIs, donut),
// placebo kinks, fault-definition sensitivity, and the plainer baselines. Every number here is
// read straight off cards.timing / cards.baselines / cards.kink / cards.fault (each tagged with
// its results/*.json source), nothing is recomputed in this file.
window.Demo = window.Demo || {};

(function (Demo) {
  function pct(x, digits = 1) {
    return `${(x * 100).toFixed(digits)} %`;
  }

  function interval(est) {
    return `[${est.lo.toFixed(3)}, ${est.hi.toFixed(3)}]`;
  }

  function includesZero(est) {
    return est.lo <= 0 && est.hi >= 0 ? "includes 0" : "excludes 0";
  }

  function renderSendRule(timing) {
    const r = timing.survey_rule;
    document.getElementById("hwk-send-rule").textContent =
      `The satisfaction survey follows a fixed rule: send it the earlier of "delivered + 1 day" ` +
      `or "promised date + 2 days". Rebuilding that rule from the order dates alone matches the ` +
      `actual send date exactly for ${pct(r.exact_share)} of orders, and within a day for ` +
      `${pct(r.within1_share)}.`;
  }

  function renderDensity(density) {
    const table = document.getElementById("hwk-density-table");
    table.innerHTML = "";
    const maxN = Math.max(...density.counts.map((c) => c.n));
    for (const c of density.counts) {
      const tr = document.createElement("tr");
      const tdDay = document.createElement("td");
      tdDay.textContent = c.days_late;
      const tdN = document.createElement("td");
      const bar = document.createElement("span");
      bar.className = "hwk-density-bar";
      bar.style.width = `${Math.max((c.n / maxN) * 120, 2)}px`;
      tdN.appendChild(bar);
      tdN.append(` ${c.n}`);
      tr.append(tdDay, tdN);
      table.appendChild(tr);
    }
    document.getElementById("hwk-density").textContent =
      `Order counts drop sharply right at the cutoff: day +1 has ${pct(density.ratio_day1_over_day0, 0)} ` +
      `as many orders as day 0, while day 0 has ${pct(density.ratio_day0_over_day_minus1, 0)} as many as ` +
      `day -1, a much sharper drop than between the days around it. There are two possible ` +
      `explanations and this data cannot tell them apart: the carrier may prioritise an order due "today", or the delivered ` +
      `timestamp may be captured differently once an order is already late.`;
  }

  function renderKinkGrid(kink) {
    const rows = kink.grid.filter((r) => r.M_multiplier === 1.0);
    const table = document.getElementById("hwk-kink-table");
    table.innerHTML = "";
    for (const r of rows) {
      const tr = document.createElement("tr");
      const cells = [
        `${r.h} days`,
        r.donut ? "yes (days 0, +1 dropped)" : "no",
        r.kink.est.toFixed(3),
        interval(r.kink),
        includesZero(r.kink),
      ];
      for (const text of cells) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }

    const h5 = kink.grid.find((r) => r.h === 5 && !r.donut && r.M_multiplier === 1.0);
    document.getElementById("hwk-kink-headline").textContent =
      `At the window most of the checks use (5 days each side), the slope change is ` +
      `${h5.kink.est.toFixed(2)} stars per day and its interval excludes 0. Drop the two days ` +
      `closest to the cutoff (the stricter "donut" check) and the point estimate barely moves, ` +
      `but its interval widens enough to include 0. That is because the bound allows for a large ` +
      `bias near the cutoff; the estimate itself did not get noisier.`;

    document.getElementById("hwk-donut-sentence").textContent =
      "Being late clearly costs stars, but this data cannot say whether the very first late day already does.";

    document.getElementById("hwk-kink-prior").textContent =
      "This slope-change pattern around a delivery promise has been reported before on this same " +
      "public dataset (about -0.287 stars per day); see " +
      "github.com/jeffreyfan920-web/olist_delivery_delay_rdd. I report it here again and don't claim it as a new finding.";
  }

  function renderPlacebo(placebo) {
    const table = document.getElementById("hwk-placebo-table");
    table.innerHTML = "";
    for (const r of placebo.rows) {
      const tr = document.createElement("tr");
      const cells = [`day ${r.fake_cutoff}`, r.kink.est.toFixed(3), interval(r.kink), includesZero(r.kink)];
      for (const text of cells) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }
  }

  function renderFaultSensitivity(fault) {
    const table = document.getElementById("hwk-fault-table");
    table.innerHTML = "";
    for (const def of ["strict", "default", "lenient"]) {
      const tr = document.createElement("tr");
      const cells = [
        def,
        pct(fault.carrier_share[def]),
        `${fault.crossings[def].cross_40} / ${fault.crossings.below_40}`,
        pct(fault.one_star_share_carrier_late[def].share),
      ];
      for (const text of cells) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }
    document.getElementById("hwk-fault-guardrail").textContent = fault.guardrail_note;
  }

  function renderBaselines(baselines) {
    const n = baselines.naive;
    document.getElementById("hwk-naive").textContent =
      `The plain comparison, no adjustment of any kind: on-time orders average ` +
      `${n.on_time.mean_score.toFixed(2)} stars and late orders ${n.late.mean_score.toFixed(2)} stars, ` +
      `a gap of ${n.gap.toFixed(2)} stars. Most public write-ups of this dataset report this number.`;

    const il = baselines.ols_fe.is_late.coef.is_late;
    const ld = baselines.ols_fe.late_days.coef.late_days;
    document.getElementById("hwk-ols").textContent =
      `Controlling for distance, state and product category shrinks that gap a lot: being late at ` +
      `all is associated with ${Math.abs(il).toFixed(2)} fewer stars, and each extra late day with ` +
      `${Math.abs(ld).toFixed(3)} fewer stars. That is smaller than the day-by-day slope above, because ` +
      `these controls soak up some of the same variation. It is a different and cruder cut of the same ` +
      `data, and it does not replace the day-by-day estimate.`;

    const pd = baselines.balance.covariates.promised_days.jump;
    document.getElementById("hwk-balance").textContent =
      `Orders just before and just after the promise look similar on distance, price, freight and ` +
      `product mix, with one exception: the length of the promise itself shifts by ` +
      `${pd.lo.toFixed(2)} to ${pd.hi.toFixed(2)} days right at the cutoff. That limits how cleanly ` +
      `this comparison isolates the cost of waiting, but it isn't a reason to throw the comparison out.`;
  }

  function renderHowWeKnow(cards) {
    renderSendRule(cards.timing);
    renderDensity(cards.baselines.density);
    renderKinkGrid(cards.kink);
    renderPlacebo(cards.kink.placebo);
    renderFaultSensitivity(cards.fault);
    renderBaselines(cards.baselines);
  }

  Demo.renderHowWeKnow = renderHowWeKnow;
})(window.Demo);
