// XStore — catálogo: búsqueda, filtros avanzados y reseñas/calificaciones
document.addEventListener('DOMContentLoaded', () => {

  // ── BÚSQUEDA + FILTROS ──────────────────────────────────────
  const input          = document.getElementById('buscador');
  const grid            = document.getElementById('catalogGrid');
  const cards           = grid ? Array.from(grid.querySelectorAll('.prod-card')) : [];
  const chips           = document.querySelectorAll('#filtroPlataforma .filter-chip');
  const selCategoria    = document.getElementById('filtroCategoria');
  const selOrden        = document.getElementById('filtroOrden');
  const chkOfertas      = document.getElementById('filtroOfertas');
  const contador        = document.getElementById('filtroResumenTexto');
  const vacio           = document.getElementById('filtroVacio');

  let plataformaActiva = 'todos';

  function aplicarFiltros() {
    const q = (input?.value || '').toLowerCase().trim();
    const categoria = selCategoria ? selCategoria.value : 'todos';
    const soloOfertas = chkOfertas ? chkOfertas.checked : false;
    let visibles = 0;

    cards.forEach(card => {
      const nombre = card.querySelector('.prod-title')?.textContent.toLowerCase() || '';
      const desc   = card.querySelector('.prod-desc')?.textContent.toLowerCase() || '';
      const plat   = card.dataset.plataforma;
      const cat    = card.dataset.categoria;
      const oferta = card.dataset.oferta === '1';

      const coincideBusqueda  = !q || nombre.includes(q) || desc.includes(q);
      const coincidePlataforma = plataformaActiva === 'todos' || plat === plataformaActiva;
      const coincideCategoria  = categoria === 'todos' || cat === categoria;
      const coincideOferta     = !soloOfertas || oferta;

      const mostrar = coincideBusqueda && coincidePlataforma && coincideCategoria && coincideOferta;
      card.style.display = mostrar ? '' : 'none';
      if (mostrar) visibles++;
    });

    if (contador) contador.textContent = `${visibles} juego${visibles !== 1 ? 's' : ''} encontrado${visibles !== 1 ? 's' : ''}`;
    if (vacio) vacio.style.display = visibles === 0 ? 'block' : 'none';
  }

  function aplicarOrden() {
    if (!selOrden || !grid) return;
    const valor = selOrden.value;
    const ordenadas = [...cards];

    if (valor === 'precio_asc') {
      ordenadas.sort((a, b) => parseFloat(a.dataset.precio) - parseFloat(b.dataset.precio));
    } else if (valor === 'precio_desc') {
      ordenadas.sort((a, b) => parseFloat(b.dataset.precio) - parseFloat(a.dataset.precio));
    } else if (valor === 'rating') {
      ordenadas.sort((a, b) => parseFloat(b.dataset.rating) - parseFloat(a.dataset.rating));
    } else {
      ordenadas.sort((a, b) => parseInt(a.dataset.id) - parseInt(b.dataset.id));
    }
    ordenadas.forEach(card => grid.appendChild(card));
  }

  if (input) input.addEventListener('input', aplicarFiltros);
  if (selCategoria) selCategoria.addEventListener('change', aplicarFiltros);
  if (chkOfertas) chkOfertas.addEventListener('change', aplicarFiltros);
  if (selOrden) selOrden.addEventListener('change', aplicarOrden);

  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      chips.forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      plataformaActiva = chip.dataset.plataforma;
      aplicarFiltros();
    });
  });

  // ── MODAL DE RESEÑAS Y CALIFICACIONES ───────────────────────
  const modal         = document.getElementById('modalResenas');
  const modalTitulo    = document.getElementById('modalTitulo');
  const modalResumen   = document.getElementById('modalResumen');
  const modalLista     = document.getElementById('modalLista');
  const modalFormWrap  = document.getElementById('modalFormWrap');
  const modalLoginHint = document.getElementById('modalLoginHint');
  const modalError     = document.getElementById('modalError');
  const cerrarModal    = document.getElementById('cerrarModal');
  const starInput      = document.getElementById('starInput');
  const comentarioBox  = document.getElementById('comentarioResena');
  const btnEnviar      = document.getElementById('btnEnviarResena');

  let juegoActivoId = null;
  let calificacionElegida = 0;

  function pintarEstrellasInput() {
    if (!starInput) return;
    starInput.querySelectorAll('i').forEach(i => {
      i.classList.toggle('active', parseInt(i.dataset.val) <= calificacionElegida);
    });
  }

  if (starInput) {
    starInput.querySelectorAll('i').forEach(i => {
      i.addEventListener('click', () => {
        calificacionElegida = parseInt(i.dataset.val);
        pintarEstrellasInput();
      });
    });
  }

  async function cargarResenas(juegoId, juegoNombre) {
    juegoActivoId = juegoId;
    calificacionElegida = 0;
    pintarEstrellasInput();
    if (comentarioBox) comentarioBox.value = '';
    if (modalError) modalError.style.display = 'none';
    if (modalTitulo) modalTitulo.textContent = `Reseñas — ${juegoNombre}`;
    if (modalLista) modalLista.innerHTML = '<p class="modal-empty">Cargando reseñas...</p>';
    modal.classList.add('open');

    try {
      const res = await fetch(`/api/resenas/${juegoId}`);
      const data = await res.json();

      if (modalResumen) {
        modalResumen.innerHTML = data.total
          ? `<span class="stars" style="--rating:${data.promedio}"></span> <b>${data.promedio}</b> / 5 · ${data.total} reseña${data.total !== 1 ? 's' : ''}`
          : 'Sé el primero en calificar este juego.';
      }

      if (modalFormWrap) modalFormWrap.style.display = data.logueado ? 'block' : 'none';
      if (modalLoginHint) modalLoginHint.style.display = data.logueado ? 'none' : 'block';

      if (modalLista) {
        if (!data.resenas.length) {
          modalLista.innerHTML = '<p class="modal-empty">Aún no hay reseñas para este juego.</p>';
        } else {
          modalLista.innerHTML = data.resenas.map(r => `
            <div class="resena-item">
              <div class="resena-head">
                <span class="resena-user">${escapeHtml(r.usuario)}</span>
                <span class="stars" style="--rating:${r.calificacion}"></span>
              </div>
              <div class="resena-fecha">${escapeHtml(r.fecha)}</div>
              ${r.comentario ? `<p class="resena-comment">${escapeHtml(r.comentario)}</p>` : ''}
            </div>
          `).join('');
        }
      }
    } catch (err) {
      if (modalLista) modalLista.innerHTML = '<p class="modal-empty">No se pudieron cargar las reseñas.</p>';
    }
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  document.querySelectorAll('.prod-rating').forEach(btn => {
    btn.addEventListener('click', () => {
      cargarResenas(btn.dataset.juegoId, btn.dataset.juegoNombre);
    });
  });

  if (cerrarModal) cerrarModal.addEventListener('click', () => modal.classList.remove('open'));
  if (modal) {
    modal.addEventListener('click', (e) => { if (e.target === modal) modal.classList.remove('open'); });
  }

  if (btnEnviar) {
    btnEnviar.addEventListener('click', async () => {
      if (!calificacionElegida) {
        if (modalError) { modalError.textContent = 'Selecciona una calificación de 1 a 5 estrellas.'; modalError.style.display = 'block'; }
        return;
      }
      const formData = new FormData();
      formData.append('juego_id', juegoActivoId);
      formData.append('calificacion', calificacionElegida);
      formData.append('comentario', comentarioBox?.value || '');

      try {
        const res = await fetch('/resena', { method: 'POST', body: formData });
        const data = await res.json();
        if (data.ok) {
          const titulo = modalTitulo.textContent.replace('Reseñas — ', '');
          cargarResenas(juegoActivoId, titulo);
        } else if (modalError) {
          modalError.textContent = data.error || 'No se pudo enviar tu reseña.';
          modalError.style.display = 'block';
        }
      } catch (err) {
        if (modalError) { modalError.textContent = 'Error de conexión al enviar tu reseña.'; modalError.style.display = 'block'; }
      }
    });
  }

  aplicarFiltros();
});
