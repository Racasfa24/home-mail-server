# Administración de perfiles · propuesta visual

Pantallas importables en Figma para el módulo de administración de Mail Archive:

- `administracion-escritorio.svg`: vista principal de 1440 × 1000 px.
- `administracion-movil.svg`: vista de 390 px de ancho con desplazamiento vertical.
- `confirmar-desactivacion.svg`: confirmación de la acción de desactivar.

La propuesta usa la paleta actual (`#533B4D`, `#B98389`, `#F8F4E3`, `#6C8EAD`, `#3F5E5A`), Inter y Manrope. Mantiene las acciones que ofrece el sistema: listar perfiles, crear uno con nombre y contraseña y desactivar perfiles normales. La confirmación y las tarjetas son propuestas de interacción; todavía no están implementadas en el frontend.

Para colocarla en el archivo de Figma, crea una página llamada **Administración de perfiles · Mail Archive** y arrastra los tres SVG al lienzo. Las figuras y textos del SVG se pueden editar tras importar, según el tratamiento de fuentes de Figma. Para regenerarlos, ejecuta `python design/perfiles-admin/generar.py` desde la raíz del repositorio.
