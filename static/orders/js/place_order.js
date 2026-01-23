const provinceSelect = document.getElementById("provinceSelect");
const feeText = document.getElementById("deliveryFeeText");

// Bank transfer toggle (زي كودك)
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
// DELIVERY + POINTS DISCOUNT (FIXED)
// =======================
const subtotalEl = document.getElementById("subtotal");
const finalTotalEl = document.getElementById("finalTotal");
const deliveryFeeEl = document.getElementById("deliveryFee");
const discountAmountEl = document.getElementById("discountAmount");

const pointsInput = document.getElementById("pointsUsed");
const pointsRadios = document.querySelectorAll("input[name='points_option']");

function parseMoney(text) {
  // "123.45 EGP" -> 123.45
  return parseFloat((text || "").replace("EGP", "").trim()) || 0;
}

function getDeliveryFee() {
  const opt = provinceSelect?.selectedOptions?.[0];
  return parseFloat(opt?.dataset?.fee || "0") || 0;
}

function getDiscountFromSelectedOption(subtotal) {
  const checked = document.querySelector("input[name='points_option']:checked");
  if (!checked) return { points: 0, discount: 0 };

  const points = parseInt(checked.dataset.points || "0", 10) || 0;
  const percentage = parseFloat(checked.dataset.percentage || "0") || 0;

  if (points <= 0 || percentage <= 0) return { points: 0, discount: 0 };

  const discount = subtotal * (percentage / 100);
  return { points, discount };

}

function recalcTotals() {
  if (!subtotalEl || !finalTotalEl) return;

  const subtotal = parseMoney(subtotalEl.innerText);
  const delivery = getDeliveryFee();

  // delivery fee text تحت العنوان (ثابت)
  if (feeText) {
    feeText.textContent = delivery ? `Delivery fee: ${delivery.toFixed(2)} EGP` : "";
  }

  // points discount
  const { points, discount } = getDiscountFromSelectedOption(subtotal);
  if (pointsInput) pointsInput.value = points;

  const total = subtotal + delivery - discount;

  if (deliveryFeeEl) deliveryFeeEl.innerText = `${delivery.toFixed(2)} EGP`;
  if (discountAmountEl) discountAmountEl.innerText = `${discount.toFixed(2)} EGP`;
  finalTotalEl.innerText = `${total.toFixed(2)} EGP`;
}

// listeners
if (provinceSelect) provinceSelect.addEventListener("change", recalcTotals);
pointsRadios.forEach(r => r.addEventListener("change", recalcTotals));

// initial
recalcTotals();
