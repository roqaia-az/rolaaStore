
const openSearchBtn = document.getElementById("openSearch");
const mobileSearchBar = document.getElementById("mobileSearchBar");

openSearchBtn.addEventListener("click", () => {
    mobileSearchBar.style.display =
        mobileSearchBar.style.display === "block" ? "none" : "block";
});


// ممكن نضيف أنميشن smooth slide بدل الـ show/hide العادي 

