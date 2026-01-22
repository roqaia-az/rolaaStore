document.addEventListener("DOMContentLoaded", function () {
    const items = document.querySelectorAll(".notification-item"); // جلب كل الإشعارات

    if (items) {
        items.forEach(function (item) {
            item.addEventListener("click", function () {
                // إزالة صنف unread من الإشعار
                this.classList.remove("unread");

                // تحديث العدّاد الأحمر في الجرس مباشرة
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
