// load variants safely from embedded JSON
const variantsEl = document.getElementById('variants-data');
window.variants = variantsEl ? JSON.parse(variantsEl.textContent) : [];

// change main image
document.querySelectorAll(".thumb").forEach(t => {
  t.addEventListener("click", () => {
    document.getElementById("mainImage").src = t.dataset.src;
  });
});

// qty
let qty = 1;
const qtyVal = document.getElementById("qtyValue");

document.getElementById("qtyPlus").onclick = () => {
  if (!currentVariant) return;

  if (qty < currentVariant.stock) {
    qty++;
    qtyVal.textContent = qty;
  }
////////////////tooooooooooo hereeeeeeeeeeeeee
//////e7taid
/////////////////tt
  validateQty();
};

document.getElementById("qtyMinus").onclick = () => {
  if (qty > 1) {
    qty--;
    qtyVal.textContent = qty;
  }

  validateQty();
};





// variant selection logic
const sizeBtns = document.querySelectorAll(".size-btn");
const scentBtns = document.querySelectorAll(".scent-btn");

let selectedSize = null;
let selectedScent = null;

const addToCartBtn = document.getElementById("addToCartBtn");
const variantMsg = document.getElementById("variantMsg");

const wish = document.getElementById("wishlistBtn");

const hasSizeOptions = sizeBtns.length > 0;
const hasScentOptions = scentBtns.length > 0;

const stockMsg = document.createElement("p");
stockMsg.className = "out-stock-msg";
stockMsg.textContent = "This variant is out of stock";
document.getElementById("priceArea").after(stockMsg);
stockMsg.style.display = "none";

let currentVariant = null;


function updateVariant() {
  if (!window.variants.length) return;

  // حوّل القيم لأرقام
  const sizeId = selectedSize ? parseInt(selectedSize) : null;
  const scentId = selectedScent ? parseInt(selectedScent) : null;

  // ابحث عن Variant مطابق
  let variant = window.variants.find(v => {
    const sizeMatch = sizeId ? v.size === sizeId : true;
    const scentMatch = scentId ? v.scent === scentId : true;
    return sizeMatch && scentMatch;
  });

  // لو ما لقينا تطابق كامل → خذ أقرب Variant
  //if (!variant) {
    //variant = window.variants.find(v =>
      //(sizeId && v.size === sizeId) ||
      //(scentId && v.scent === scentId)
    //);
  //}

  //if (!variant) return;
  
   // إذا ما لاقى أي variant، خذ أول واحد متاح
  if (!variant) {
    variant = window.variants[0];  // ← هنا مهم جداً
  }

  // ⭐ خزّني الـ variant الحالي
  currentVariant = variant;

  /* ========= السعر ========= */
  const priceArea = document.getElementById("priceArea");

  if (variant.has_sale) {
    priceArea.innerHTML = `
      <span class="price new">${variant.discount_price} EGP</span>
      <span class="price old">${variant.price} EGP</span>
      <div class="timer sale-timer"
           data-end="${variant.end_time}"
           id="detailTimer"></div>
    `;
    startTimer("detailTimer", variant.end_time);
  } else {
    priceArea.innerHTML = `<span class="price">${variant.price} EGP</span>`;
  }

  /* ========= الوصف ========= */
  document.getElementById("descArea").textContent =
    variant.description || "";

  /* ========= الصورة ========= */
  if (variant.default_image) {
    document.getElementById("mainImage").src = variant.default_image;
  }

  /* ========= إعادة ضبط الكمية ========= */
  qty = 1;
  qtyVal.textContent = qty;
/*hereeeeeeeeeeeeeeeeeeeeeeeeeeeeee*/
  if (wish && currentVariant) {
    wish.dataset.variant = currentVariant.id;
  }
/* to hereeeeeeeee edited for wishlist */

  // تفعيل زر Add to cart فقط لو الاختيار كامل
  
  /* ========= التحقق من الاختيار والمخزون ========= */
  const sizeOk = !hasSizeOptions || selectedSize;
  const scentOk = !hasScentOptions || selectedScent;
  const inStock = variant.stock > 0;

  if (sizeOk && scentOk && inStock) {
    addToCartBtn.disabled = false;
    addToCartBtn.classList.remove("disabled");
    variantMsg.style.display = "none";
    stockMsg.style.display = "none";
  } else {
    addToCartBtn.disabled = true;
    addToCartBtn.classList.add("disabled");

    if (!inStock) {
      stockMsg.textContent = "This variant is out of stock";
      stockMsg.style.display = "block";
      variantMsg.style.display = "none";
    } else if (hasSizeOptions || hasScentOptions) {
      stockMsg.style.display = "none";
      variantMsg.style.display = "block";
    }
  }

  // ⭐ تحقق من الكمية مقابل المخزون
  validateQty();


}

// --- تفعيل تلقائي للمنتجات بدون خيارات ---
if (!hasSizeOptions && !hasScentOptions) {
  currentVariant = window.variants[0]; // أهم خطوة
  addToCartBtn.disabled = false;
  addToCartBtn.classList.remove("disabled");
  if (variantMsg) variantMsg.style.display = "none";
}



function validateQty() {
  if (!currentVariant) return;

  if (qty > currentVariant.stock) {
    addToCartBtn.disabled = true;
    addToCartBtn.classList.add("disabled");
    stockMsg.textContent = `Only ${currentVariant.stock} left in stock`;
    stockMsg.style.display = "block";
  }
}



function updateOptionAvailability() {
  sizeBtns.forEach(btn => {
    const sizeId = Number(btn.dataset.size);

    const available = window.variants.some(v =>
      v.size === sizeId && v.stock > 0
    );

    btn.classList.toggle("disabled", !available);
  });

  scentBtns.forEach(btn => {
    const scentId = Number(btn.dataset.scent);

    const available = window.variants.some(v =>
      v.scent === scentId && v.stock > 0
    );

    btn.classList.toggle("disabled", !available);
  });
}

// تعطيل الخيارات غير المتوفرة عند تحميل الصفحة
updateOptionAvailability();



// لو المنتج بدون size وبدون scent → فعّل مباشرة
//if (!hasSizeOptions && !hasScentOptions) {
  //updateVariant();
//}

// لو المنتج بدون أي خيارات → فعّل الزر مباشرة
if (!hasSizeOptions && !hasScentOptions && window.variants.length) {
  currentVariant = window.variants[0]; // اختر أول variant
  addToCartBtn.disabled = false;
  addToCartBtn.classList.remove("disabled");
  if (variantMsg) variantMsg.style.display = "none";
  console.log("Product has no options, currentVariant:", currentVariant);
}





// ✅ NEW: نخزن interval عشان ما يصير أكثر من عدّاد شغال
window.__saleTimerIntervals = window.__saleTimerIntervals || {};

function startTimer(id, end) {
  if (!end) return;
  const el = document.getElementById(id);
  if (!el) return;

  // ✅ NEW: وقف أي عداد سابق لنفس العنصر
  if (window.__saleTimerIntervals[id]) {
    clearInterval(window.__saleTimerIntervals[id]);
  }

  const endTime = new Date(end).getTime();

  const tick = () => {
    const diff = endTime - Date.now();
    if (diff <= 0) {
      el.innerHTML = "Ended";
      clearInterval(window.__saleTimerIntervals[id]);
      window.__saleTimerIntervals[id] = null;
      return;
    }
    const h = Math.floor(diff / 1000 / 60 / 60);
    const m = Math.floor((diff / 1000 / 60) % 60);
    const s = Math.floor((diff / 1000) % 60);
    el.innerHTML = `${h}h ${m}m ${s}s`;
  };

  // ✅ NEW: نفذ أول تحديث فورًا بدل ما ينتظر 1 ثانية
  tick();

  window.__saleTimerIntervals[id] = setInterval(tick, 1000);
}

/*added to here */



sizeBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    sizeBtns.forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedSize = btn.dataset.size;
    updateVariant();
  });
});

scentBtns.forEach(btn => {
  btn.addEventListener("click", () => {
    scentBtns.forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedScent = btn.dataset.scent;
    updateVariant();
  });
});


// ✅ NEW: شغّل updateVariant مرة عند تحميل الصفحة عشان التايمر يشتغل بدون ما يضغط المستخدم
document.addEventListener("DOMContentLoaded", () => {
  if (hasSizeOptions || hasScentOptions) {
    updateVariant();
  } else if (currentVariant && currentVariant.has_sale && currentVariant.end_time) {
    startTimer("detailTimer", currentVariant.end_time);
  }
});



// for add to cart button

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
      cookie = cookie.trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}


function showToast(message, isError = false) {
  let toast = document.getElementById("toastMsg");

  if (!toast) {
    toast = document.createElement("div");
    toast.id = "toastMsg";
    document.body.appendChild(toast);
  }

  toast.textContent = message;
  toast.className = "toast " + (isError ? "toast-error" : "toast-success");

  // إظهار
  toast.style.opacity = "1";
  toast.style.pointerEvents = "none";

  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    toast.style.opacity = "0";
  }, 1800);
}



addToCartBtn.addEventListener("click", () => {
  console.log("Clicked Add to cart, currentVariant:", currentVariant);
  //if (!currentVariant) return;
  if (!currentVariant || !currentVariant.id) {
    console.error("No variant selected or missing ID!", currentVariant);
    return;
  }
  
  addToCartBtn.disabled = true; // منع spam clicks

  fetch(addToCartBtn.dataset.url, {
    method: "POST",
    headers: {
      "X-CSRFToken": getCookie("csrftoken"),
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: new URLSearchParams({
      variant_id: currentVariant.id,
      quantity: qty
    })
  })
  .then(res => res.json())
  .then(data => {
    if (data.success) {
      showToast("Successfully added to cart 🛒");

      // (اختياري) تحديث عدّاد السلة لو عندك عنصر له id="cartCount"
      if (data.cart_count !== undefined) {
        const cartCountEl = document.getElementById("cartCount");
        if (cartCountEl) cartCountEl.textContent = data.cart_count;
      }

      // رجّع الزر يشتغل بعد الإضافة
      addToCartBtn.disabled = false;

    } else {
      showToast(data.error || "please try again", true);
      addToCartBtn.disabled = false;
    }


  //if (data.success) {
    //  showToast("Added to cart 🛒");
      //setTimeout(() => {
        //window.location.href = "/orders/cart/";
      //}, 800);
    //}

  })
  .catch(() => {
    alert("Network error");
    addToCartBtn.disabled = false;
  });
});


// ===== View all reviews toggle =====
const viewAllBtn = document.getElementById('viewAllReviews');
if (viewAllBtn) {
  viewAllBtn.addEventListener('click', function(e){
    e.preventDefault();
    const more = document.getElementById('moreReviews');
    if (!more) return;
    if (more.style.display === 'none') {
      more.style.display = 'block';
      viewAllBtn.textContent = 'Hide reviews ›';
    } else {
      more.style.display = 'none';
      viewAllBtn.textContent = 'View all ›';
    }
  });
}

document.addEventListener('click', function(e){
  const btn = e.target.closest('.like-btn');
  if (!btn) return;
  e.preventDefault();
  const reviewId = btn.dataset.reviewId;
  fetch(`/reviews/${reviewId}/toggle-like/`, {
    method: 'POST',
    headers: {
      'X-CSRFToken': getCookie('csrftoken')
    }
  }).then(r => r.json()).then(data => {
    if (!data.success) return;
    const heart = btn.querySelector('.heart');
    const countEl = btn.querySelector('.likes-count');
    if (heart) {
      // بدّل لون القلب بدل الرمز
      if (data.liked) {
        heart.classList.add('active');    // الأحمر
      } else {
        heart.classList.remove('active'); // أسود
      }
    }
    if (countEl) countEl.textContent = data.likes_count;
  }).catch(()=>{});
});
