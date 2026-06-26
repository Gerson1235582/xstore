// XStore — confirmación de pedido: revelar/copiar key y formulario de reclamo
document.addEventListener('DOMContentLoaded', () => {

  document.querySelectorAll('.btn-revelar').forEach(btn => {
    btn.addEventListener('click', () => {
      const span = btn.closest('.key-box').querySelector('.key-text');
      const oculta = span.textContent.includes('•');
      span.textContent = oculta ? span.dataset.key : '••••\u2011••••\u2011••••\u2011••••';
      btn.innerHTML = oculta
        ? '<i class="fas fa-eye-slash"></i> Ocultar'
        : '<i class="fas fa-eye"></i> Mostrar';
    });
  });

  document.querySelectorAll('.btn-copiar').forEach(btn => {
    btn.addEventListener('click', async () => {
      const span = btn.closest('.key-box').querySelector('.key-text');
      try {
        await navigator.clipboard.writeText(span.dataset.key);
        const original = btn.innerHTML;
        btn.innerHTML = '<i class="fas fa-check"></i> Copiada';
        setTimeout(() => { btn.innerHTML = original; }, 1600);
      } catch (err) {
        alert('No se pudo copiar automáticamente. Tu key es: ' + span.dataset.key);
      }
    });
  });

  document.querySelectorAll('[data-toggle-reclamo]').forEach(btn => {
    btn.addEventListener('click', () => {
      const form = document.getElementById('reclamo-' + btn.dataset.toggleReclamo);
      if (form) form.style.display = (form.style.display === 'none') ? 'block' : 'none';
    });
  });
});
