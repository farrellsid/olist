// Entry point. Classic script, loaded last: by the time this runs, data/cards.js has already
// set window.CARDS_DATA and every js/*.js above has registered its render function on `Demo`.
// No framework, no build step, no network beyond this page's own files.
window.Demo = window.Demo || {};

(function (Demo) {
  function main() {
    const cards = window.CARDS_DATA;
    if (!cards) throw new Error("window.CARDS_DATA is missing (data/cards.js did not load)");

    Demo.renderDamageCard(cards);
    Demo.renderFaultCard(cards);
    Demo.renderPaddingCard(cards);
    Demo.renderHowWeKnow(cards);
    Demo.initSqlPanel();
  }

  try {
    main();
  } catch (err) {
    document.getElementById("app-error").hidden = false;
    console.error(err);
  }
})(window.Demo);
