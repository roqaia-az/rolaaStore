document.querySelectorAll('.profile-menu a').forEach(link => {
    link.addEventListener('click', () => {
        link.classList.add('active-tap');
        setTimeout(() => link.classList.remove('active-tap'), 150);
    });
});
