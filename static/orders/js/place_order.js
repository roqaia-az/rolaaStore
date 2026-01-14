const provinceSelect = document.getElementById("provinceSelect");
const feeText = document.getElementById("deliveryFeeText");

provinceSelect.addEventListener("change", () => {
  const fee = provinceSelect.selectedOptions[0].dataset.fee;
  if (fee) {
    feeText.textContent = `Delivery fee: ${fee - 10} – ${Number(fee) + 10} EGP`;
  }
});

const radios = document.querySelectorAll("input[name='payment_method']");
const bankBox = document.getElementById("bankTransferBox");

radios.forEach(radio => {
  radio.addEventListener("change", () => {
    bankBox.style.display = radio.value === "bank_transfer" && radio.checked
      ? "block"
      : "none";
  });
});


// =======================
// POINTS DISCOUNT
// =======================
const subtotalText = document.getElementById("subtotal")?.innerText;
const finalTotalEl = document.getElementById("finalTotal");
const pointsInput = document.getElementById("pointsUsed");
const pointsRadios = document.querySelectorAll("input[name='points_option']");

if (subtotalText && pointsRadios.length > 0) {
  const subtotal = parseFloat(subtotalText);

  pointsRadios.forEach(radio => {
    radio.addEventListener("change", () => {
      const points = parseInt(radio.dataset.points);
      const percentage = parseInt(radio.dataset.percentage);

      const discount = subtotal * (percentage / 100);
      const finalTotal = subtotal - discount;

      pointsInput.value = points;
      finalTotalEl.innerText = finalTotal.toFixed(2) + " EGP";
    });
  });
}

