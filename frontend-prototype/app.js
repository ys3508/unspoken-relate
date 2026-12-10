const routes = [...document.querySelectorAll('[data-route]')];
const routeLinks = [...document.querySelectorAll('[data-route-link]')];
const topbar = document.querySelector('.topbar');
const navToggle = document.querySelector('.nav-toggle');

function showRoute() {
  const requested = location.hash.replace('#', '') || 'overview';
  const route = routes.some((item) => item.dataset.route === requested) ? requested : 'overview';
  routes.forEach((item) => { item.hidden = item.dataset.route !== route; });
  routeLinks.forEach((item) => item.classList.toggle('active', item.hash === `#${route}`));
  topbar.classList.remove('open');
  navToggle.setAttribute('aria-expanded', 'false');
  window.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

window.addEventListener('hashchange', showRoute);
navToggle.addEventListener('click', () => {
  const open = topbar.classList.toggle('open');
  navToggle.setAttribute('aria-expanded', String(open));
});

const investigationTabs = [...document.querySelectorAll('[data-investigation-tab]')];
const investigationViews = [...document.querySelectorAll('[data-investigation-view]')];
investigationTabs.forEach((tab) => tab.addEventListener('click', () => {
  investigationTabs.forEach((item) => item.classList.toggle('active', item === tab));
  investigationViews.forEach((view) => { view.hidden = view.dataset.investigationView !== tab.dataset.investigationTab; });
}));

document.querySelectorAll('.segmented button').forEach((button) => button.addEventListener('click', () => {
  document.querySelectorAll('.segmented button').forEach((item) => item.classList.toggle('active', item === button));
}));

document.querySelectorAll('.hypothesis:not(:disabled)').forEach((button) => button.addEventListener('click', () => {
  document.querySelectorAll('.hypothesis').forEach((item) => item.classList.toggle('selected', item === button));
}));

const receipt = document.querySelector('#receipt-dialog');
document.querySelectorAll('[data-open-receipt]').forEach((button) => button.addEventListener('click', () => receipt.showModal()));
document.querySelector('[data-close-receipt]').addEventListener('click', () => receipt.close());
receipt.addEventListener('click', (event) => {
  const bounds = receipt.getBoundingClientRect();
  const outside = event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom;
  if (outside) receipt.close();
});

showRoute();
