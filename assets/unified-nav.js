(() => {
  const header = document.querySelector('.global-header');
  const button = document.querySelector('.global-menu');
  if (!header || !button) return;
  button.addEventListener('click', () => {
    const open = header.classList.toggle('is-open');
    button.setAttribute('aria-expanded', String(open));
  });
})();
