document.addEventListener('click', function (e) {
  const btn = e.target.closest('.add-comment-btn');
  if (!btn) return;

  const itemId = btn.dataset.itemId;
  const control = document.querySelector(`.review-control[data-item-id="${itemId}"]`);
  const form = control ? control.querySelector(`.add-comment-form[data-item-id="${itemId}"]`) : null;

  if (!control || !form) return;

  const isActive = btn.classList.contains('active');

  if (!isActive) {
    btn.classList.add('active');
    form.style.display = 'block';
    const ta = form.querySelector('textarea');
    if (ta) ta.focus();
} else {
    btn.classList.remove('active');
    form.style.display = 'none';
}
});
