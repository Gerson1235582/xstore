// XStore — checkout: alterna los campos según el medio de pago elegido
document.addEventListener('DOMContentLoaded', () => {
  const radios        = document.querySelectorAll('input[name="metodo_pago"]');
  const camposTarjeta  = document.getElementById('camposTarjeta');
  const camposBillet   = document.getElementById('camposBillet');

  function actualizarCampos() {
    const seleccionado = document.querySelector('input[name="metodo_pago"]:checked');
    const valor = seleccionado ? seleccionado.value : 'tarjeta';

    if (camposTarjeta) camposTarjeta.style.display = (valor === 'tarjeta') ? 'block' : 'none';
    if (camposBillet) camposBillet.style.display = (valor === 'yape' || valor === 'plin') ? 'block' : 'none';

    document.querySelectorAll('.pay-method-card').forEach(card => {
      const input = card.querySelector('input');
      card.classList.toggle('selected', input && input.checked);
    });
  }

  radios.forEach(r => r.addEventListener('change', actualizarCampos));
  actualizarCampos();

  // Formato simple del número de tarjeta en grupos de 4
  const numeroTarjeta = document.querySelector('input[name="numero_tarjeta"]');
  if (numeroTarjeta) {
    numeroTarjeta.addEventListener('input', () => {
      let v = numeroTarjeta.value.replace(/\D/g, '').slice(0, 16);
      numeroTarjeta.value = v.replace(/(.{4})/g, '$1 ').trim();
    });
  }
});
