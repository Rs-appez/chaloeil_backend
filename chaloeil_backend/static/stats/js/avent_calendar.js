document
  .querySelectorAll("[data-dialog]")
  .forEach((btn) =>
    btn.addEventListener("click", () =>
      document.getElementById(btn.dataset.dialog).showModal(),
    ),
  );
document.querySelectorAll("dialog").forEach((dialog) =>
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) dialog.close();
  }),
);
