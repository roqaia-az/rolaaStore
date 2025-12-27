
const products = document.querySelectorAll(".product-card");
const loadMoreBtn = document.getElementById("loadMore");

let visible = 6;

products.forEach((p, i) => {
  if (i >= visible) p.style.display = "none";
});

if (loadMoreBtn) {
  loadMoreBtn.addEventListener("click", () => {
    visible += 6;
    products.forEach((p, i) => {
      if (i < visible) p.style.display = "block";
    });
  });
}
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