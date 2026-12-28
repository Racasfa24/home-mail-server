"use strict";

const list = document.querySelector("[data-profile-list]");
if (list) {
  const cards = [...list.querySelectorAll(".profile-card")];
  function select(card) {
    for (const item of cards) {
      if (item !== card) item.open = false;
      item.inert = Boolean(card && item !== card);
    }
    list.classList.toggle("is-selected", Boolean(card));
    card?.querySelector('input[type="password"]').focus({preventScroll: true});
  }
  for (const card of cards) {
    card.addEventListener("toggle", () => {
      if (card.open) select(card);
      else if (!cards.some(item => item.open)) select(null);
    });
  }
  select(cards.find(card => card.open) || null);
  document.addEventListener("keydown", event => {
    const current = cards.find(card => card.open);
    if (event.key === "Escape" && current) {
      current.open = false;
      current.querySelector("summary").focus();
    }
  });
}
