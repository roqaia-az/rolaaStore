document.addEventListener("DOMContentLoaded", function() {
  // تحديث الكمية + / −
  document.querySelectorAll(".qty-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      // لو الزر disabled (out of stock) تجاهل
      if (btn.disabled) return;

      const itemId = btn.dataset.id;
      const action = btn.classList.contains("plus") ? "plus" : "minus";

      fetch("/orders/cart/update/", {
        method: "POST",
        headers: {
          "X-CSRFToken": getCookie("csrftoken"),
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ item_id: itemId, action })
      })
      .then(res => res.json())
      .then(() => location.reload());
    });
  });

  // حذف منتج من السلة
  document.querySelectorAll(".remove-item").forEach(btn => {
    btn.addEventListener("click", () => {
      fetch("/orders/cart/remove/", {
        method: "POST",
        headers: {
          "X-CSRFToken": getCookie("csrftoken"),
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ item_id: btn.dataset.id })
      })
      .then(res => res.json())
      .then(() => location.reload());
    });
  });

  // ===== Helpers =====
  function getItemQtyFromDom(cb) {
    // الكرت هو أقرب parent يحمل .cart-item
    const card = cb.closest(".cart-item");
    if (!card) return 0;

    const qtyEl = card.querySelector(".qty");
    if (!qtyEl) return parseInt(cb.dataset.qty || "0", 10);

    const q = parseInt(qtyEl.textContent.trim(), 10);
    return Number.isFinite(q) ? q : 0;
  }

  // checkbox total
  function updateTotal() {
    let total = 0;

    document.querySelectorAll(".select-item:checked").forEach(cb => {
      // احتياط: لو checkbox disabled لا نحسبه (حتى لو كان checked بالـ DOM)
      if (cb.disabled) return;

      const price = parseFloat(cb.dataset.price);
      const qty = getItemQtyFromDom(cb);

      if (Number.isFinite(price) && Number.isFinite(qty)) {
        total += price * qty;
      }
    });

    const subtotalEl = document.getElementById("cartSubtotal");
    if (subtotalEl) subtotalEl.innerText = total + " EGP";
  }

  document.querySelectorAll(".select-item").forEach(cb => {
    cb.addEventListener("change", updateTotal);
  });

  updateTotal();

  // جمع المنتجات المحددة قبل submit
  const checkoutForm = document.getElementById("checkoutForm");
  if (checkoutForm) {
    checkoutForm.addEventListener("submit", function(e) {
      const ids = [];
      document.querySelectorAll(".select-item:checked").forEach(cb => {
        if (!cb.disabled) ids.push(cb.dataset.id);
      });

      if (ids.length === 0) {
        e.preventDefault();
        alert("Please select at least one item to checkout.");
        return;
      }

      document.getElementById("selectedItems").value = ids.join(",");
    });
  }
});
