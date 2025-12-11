document.addEventListener('DOMContentLoaded', function () {
  const questions = document.querySelectorAll('.faq-list .question');

  questions.forEach(button => {
    // normalize initial aria-expanded
    const isExpanded = button.getAttribute('aria-expanded') === 'true';
    button.setAttribute('aria-expanded', isExpanded ? 'true' : 'false');

    // ensure answer visibility matches aria-expanded at load
    const answerId = button.getAttribute('aria-controls');
    const answer = answerId ? document.getElementById(answerId) : null;
    if (answer) {
      answer.hidden = !(button.getAttribute('aria-expanded') === 'true');
    }

    button.addEventListener('click', () => {
      const expanded = button.getAttribute('aria-expanded') === 'true';
      // toggle
      button.setAttribute('aria-expanded', String(!expanded));

      const ans = answer;
      if (!expanded) {
        // open immediately (make visible so CSS transition can run)
        if (ans) ans.hidden = false;
      } else {
        // closing: wait for the CSS transition then hide to keep layout smooth
        if (ans) {
          const transitionDuration = 300; // matches CSS duration ~280ms
          setTimeout(() => {
            ans.hidden = true;
          }, transitionDuration);
        }
      }
    });
  });
});