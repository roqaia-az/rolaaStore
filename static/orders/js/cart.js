document.addEventListener("DOMContentLoaded", function() {
  // تحديث الكمية + / −
  document.querySelectorAll(".qty-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      console.log("Qty clicked", btn.dataset.id); 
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
      console.log("Remove clicked", btn.dataset.id);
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

  // checkbox total
  function updateTotal() {
    let total = 0;
    document.querySelectorAll(".select-item:checked").forEach(cb => {
      const price = parseFloat(cb.dataset.price);
      const qty = parseInt(cb.dataset.qty);
      total += price * qty;
    });
    document.getElementById("cartSubtotal").innerText = total + " EGP";
  }

  document.querySelectorAll(".select-item").forEach(cb => {
    cb.addEventListener("change", updateTotal);
  });

  updateTotal();

  // جمع المنتجات المحددة قبل submit
  const checkoutForm = document.getElementById("checkoutForm");
  if (checkoutForm) {
    checkoutForm.addEventListener("submit", function() {
      const ids = [];
      document.querySelectorAll(".select-item:checked").forEach(cb => {
        ids.push(cb.dataset.id);
      });
      document.getElementById("selectedItems").value = ids.join(",");
    });
  }
});
