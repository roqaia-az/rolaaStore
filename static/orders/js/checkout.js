const subtotalText = document.getElementById("subtotal").innerText;
const subtotal = parseFloat(subtotalText);

const finalTotalEl = document.getElementById("finalTotal");
const pointsInput = document.getElementById("pointsUsed");

document.querySelectorAll("input[name='points_option']").forEach(radio => {
  radio.addEventListener("change", () => {
    const percentage = parseInt(radio.dataset.percentage);

    let points = 0;
    if (percentage === 5) points = 50;
    if (percentage === 10) points = 100;

    const discount = subtotal * (percentage / 100);
    const finalTotal = subtotal - discount;

    finalTotalEl.innerText = finalTotal.toFixed(2) + " EGP";
    pointsInput.value = points;
  });
});
