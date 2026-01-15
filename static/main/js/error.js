// العودة للصفحة السابقة
document.getElementById("back-btn").addEventListener("click", function() {
    window.history.back();
});

// Countdown timer مع blinking effect
let seconds = 30;
const countdownEl = document.getElementById("countdown");

const interval = setInterval(() => {
    seconds--;
    countdownEl.textContent = `${seconds}s`;

    // عند آخر 5 ثواني نضيف class لل-blink
    if (seconds <= 5) {
        countdownEl.classList.add("blink");
    }

    if (seconds <= 0) {
        clearInterval(interval);
        countdownEl.textContent = "now!";
        countdownEl.classList.remove("blink");
    }
}, 1000);
