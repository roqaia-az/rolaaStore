
// the added code
// Dropdown القوائم
document.addEventListener("DOMContentLoaded", function () {

  const dropdowns = document.querySelectorAll("#productsPage .dropdown");

  dropdowns.forEach(dropdown => {
    const trigger = dropdown.querySelector("button, .filter-btn");

    if (!trigger) return;

    trigger.addEventListener("click", function (e) {
      e.preventDefault();
      e.stopPropagation();

      // اغلاق باقي القوائم
      dropdowns.forEach(d => {
        if (d !== dropdown) d.classList.remove("active");
      });

      dropdown.classList.toggle("active");
    });
  });

  // اغلاق عند الضغط خارج الفلاتر
  document.addEventListener("click", function () {
    dropdowns.forEach(d => d.classList.remove("active"));
  });

});




document.addEventListener("DOMContentLoaded", () => {
  const cards = document.querySelectorAll(".product-card");

  cards.forEach(card => {
    const end = card.dataset.end;
    if (!end) return;

    const timerBox = card.querySelector(".timer");
    const endDate = new Date(end).getTime();

    const interval = setInterval(() => {
      const now = Date.now();
      const diff = endDate - now;

      if (diff <= 0) {
        timerBox.innerHTML = "Ended";
        clearInterval(interval);
        return;
      }

      const h = Math.floor((diff / 1000 / 60 / 60));
      const m = Math.floor((diff / 1000 / 60) % 60);
      const s = Math.floor((diff / 1000) % 60);

      timerBox.innerHTML = `${h}h ${m}m ${s}s`;
    }, 1000);
  });
});
