document.addEventListener("DOMContentLoaded", function () {
    const items = document.querySelectorAll(".notification-item");

    if (items) {
        items.forEach(function (item) {
            item.addEventListener("click", function () {
                // إزالة صنف unread عند الضغط
                if (this.classList.contains("unread")) {
                    this.classList.remove("unread");
                }

                // تحديث عداد الجرس
                const badge = document.querySelector(".bell-icon .badge");
                if (badge) {
                    let count = parseInt(badge.textContent);
                    if (!isNaN(count) && count > 0) {
                        count -= 1;
                        badge.textContent = count;
                        if (count === 0) badge.style.display = "none";
                    }
                }
            });
        });
    }
});

const seeMoreBtn = document.getElementById("seeMoreBtn");
const olderNotifications = document.getElementById("olderNotifications");

if (seeMoreBtn && olderNotifications) {
    seeMoreBtn.addEventListener("click", function () {
        olderNotifications.style.display = "block";
        this.style.display = "none";
    });
}
