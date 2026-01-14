document.querySelectorAll(".fav-btn").forEach(btn => {
  btn.addEventListener("click", e => {
    e.preventDefault();
    e.stopPropagation();

    const variantId = btn.dataset.variant;
    if (!variantId) {
      console.error("Missing variant id");
      return;
    }

    fetch("/orders/wishlist/toggle/", {
      method: "POST",
      headers: {
        "X-CSRFToken": getCookie("csrftoken"),
        "Content-Type": "application/x-www-form-urlencoded"
      },
      body: new URLSearchParams({
        variant_id: variantId
      })
    })
    .then(res => res.json())
    .then(data => {
      // toggle heart state
      btn.classList.toggle("active", data.added);

      // فقط في صفحة wishlist نشيل الكارد
      if (!data.added) {
        const card = btn.closest(".product-card");
        if (card) card.remove();
        // ✨ لو كنا في صفحة wishlist فقط
        if (document.querySelector(".wishlist-page")) {
        location.reload();
        }
      }
    })
    .catch(err => console.error(err));
  });
});
