
const openSearchBtn = document.getElementById("openSearch");
const mobileSearchBar = document.getElementById("mobileSearchBar");

openSearchBtn.addEventListener("click", () => {
    mobileSearchBar.style.display =
        mobileSearchBar.style.display === "block" ? "none" : "block";
});

// hide header scrolling down, show header scrolling up
document.addEventListener("DOMContentLoaded", function () {

    let lastScrollTop = 0;
    const header = document.querySelector("header");

    if (!header) return;

    window.addEventListener("scroll", function () {
        let scrollTop = window.pageYOffset || document.documentElement.scrollTop;

        if (scrollTop > lastScrollTop) {
            // المستخدم ينزل
            header.classList.remove("show-header");
            header.classList.add("hide-header");
        } else {
            // المستخدم يطلع
            header.classList.remove("hide-header");
            header.classList.add("show-header");
        }

        lastScrollTop = scrollTop <= 0 ? 0 : scrollTop;
    });

});



// ممكن نضيف أنميشن smooth slide بدل الـ show/hide العادي 

