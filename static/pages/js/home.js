document.addEventListener('DOMContentLoaded', function () {
  /* Slider auto-advance every 5s with dots + pause on hover/focus */
  const slidesWrap = document.querySelector('.slider .slides');
  if (slidesWrap) {
    const slides = Array.from(slidesWrap.children);
    const dotsContainer = document.querySelector('.slider-dots');
    let idx = 0;
    const total = slides.length;
    const INTERVAL = 5000;
    let timer = null;
    let isPaused = false;

    if (dotsContainer) {
      slides.forEach((_, i) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('aria-label', `Slide ${i + 1}`);
        b.addEventListener('click', () => { goTo(i); resetTimer(); });
        dotsContainer.appendChild(b);
      });
    }

    function updateDots() {
      if (!dotsContainer) return;
      Array.from(dotsContainer.children).forEach((btn, i) => btn.classList.toggle('active', i === idx));
    }
    function goTo(i) {
      idx = ((i % total) + total) % total;
      slidesWrap.style.transform = `translateX(-${idx * 100}%)`;
      updateDots();
    }
    function next() { goTo(idx + 1); }
    function startTimer() { timer = setInterval(() => { if (!isPaused) next(); }, INTERVAL); }
    function stopTimer() { clearInterval(timer); timer = null; }
    function resetTimer() { stopTimer(); startTimer(); }

    const sliderEl = document.querySelector('.slider');
    if (sliderEl) {
      sliderEl.addEventListener('mouseenter', () => { isPaused = true; });
      sliderEl.addEventListener('mouseleave', () => { isPaused = false; });
      sliderEl.addEventListener('focusin', () => { isPaused = true; });
      sliderEl.addEventListener('focusout', () => { isPaused = false; });
    }

    goTo(0);
    startTimer();
  }

  /* Flash Sale countdown (set data-end on #fs-enddate to override) */
  const countdownEl = document.getElementById('flash-countdown');
  const fsEndEl = document.getElementById('fs-enddate');
  if (countdownEl && fsEndEl) {
    let endDate = fsEndEl.dataset.end ? new Date(fsEndEl.dataset.end) : null;
    if (!endDate || isNaN(endDate.getTime())) {
      endDate = new Date();
      endDate.setDate(endDate.getDate() + 2);
      endDate.setHours(23,59,59,0);
    }
    fsEndEl.textContent = endDate.toLocaleString();
    function pad(n){return String(n).padStart(2,'0')}
    function refreshCountdown(){
      const diff = endDate - Date.now();
      if (diff <= 0) { countdownEl.textContent = '00:00:00'; return; }
      const hrs = Math.floor(diff/3600000);
      const mins = Math.floor((diff%3600000)/60000);
      const secs = Math.floor((diff%60000)/1000);
      countdownEl.textContent = `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
    }
    refreshCountdown();
    setInterval(refreshCountdown,1000);
  }

  /* Flash cards: pointer drag + snap */
  const scroller = document.querySelector('.flash-cards');
  if (scroller) {
    let isDown = false;
    let startX = 0;
    let startScroll = 0;
    let hasDragged = false;

    scroller.addEventListener('pointerdown', (e) => {
      // ⭐ لو ضغط على رابط → لا نبدأ drag
      if (e.target.closest('a')) return;

      isDown = true;
      hasDragged = false;
      startX = e.clientX;
      startScroll = scroller.scrollLeft;
    });

    scroller.addEventListener('pointermove', (e) => {
      if (!isDown) return;

      const dx = startX - e.clientX;

      // ⭐ اعتبره drag فقط لو الحركة واضحة
      if (Math.abs(dx) > 6) {
        hasDragged = true;
        scroller.scrollLeft = startScroll + dx;
      }
    });

    scroller.addEventListener('pointerup', () => {
      if (!isDown) return;
      isDown = false;

      if (hasDragged) {
        snapToNearest(scroller);
      }
    });

    scroller.addEventListener('pointercancel', () => {
      isDown = false;
    });

    function snapToNearest(container) {
      const cards = Array.from(container.querySelectorAll('.card'));
      if (!cards.length) return;

      const center = container.scrollLeft + container.clientWidth / 2;
      let nearest = cards[0], minDist = Infinity;

      cards.forEach(c => {
        const cCenter = c.offsetLeft + c.offsetWidth / 2;
        const dist = Math.abs(cCenter - center);
        if (dist < minDist) {
          minDist = dist;
          nearest = c;
        }
      });

      const targetLeft = Math.max(
        0,
        nearest.offsetLeft - (container.clientWidth - nearest.offsetWidth) / 2
      );

      container.scrollTo({ left: targetLeft, behavior: 'smooth' });
    }

    window.addEventListener('load', () =>
      setTimeout(() => snapToNearest(scroller), 160)
    );
  }


  /* For You: heart toggle & cart animation */
  document.querySelectorAll('.product-card').forEach(card => {
    const heart = card.querySelector('.btn.heart');
    const cart = card.querySelector('.btn.cart');
    if (heart) heart.addEventListener('click', ()=> heart.classList.toggle('active'));
    if (cart) cart.addEventListener('click', ()=> { card.classList.add('added'); setTimeout(()=> card.classList.remove('added'),700); });
  });
});