(() => {
  const nav = document.querySelector('.nav'), menu = document.querySelector('.menu');
  if (menu) menu.addEventListener('click', () => { const o = nav.classList.toggle('open'); menu.setAttribute('aria-expanded', o); });
  const io = 'IntersectionObserver' in window ? new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' }) : null;
  document.querySelectorAll('.reveal').forEach(el => io ? io.observe(el) : el.classList.add('in'));
  const lb = document.querySelector('.lb');
  if (lb) {
    const img = lb.querySelector('img');
    const close = () => { lb.classList.remove('on'); img.removeAttribute('src'); };
    document.querySelectorAll('[data-full]').forEach(b => b.addEventListener('click', () => { img.src = b.dataset.full; img.alt = b.querySelector('img').alt; lb.classList.add('on'); lb.querySelector('button').focus(); }));
    lb.addEventListener('click', e => { if (e.target !== img) close(); });
    addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  }
})();
