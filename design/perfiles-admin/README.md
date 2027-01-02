# Administración de perfiles · propuesta visual

Pantallas importables en Figma para el módulo de administración de Mail Archive:

- `administracion-escritorio.svg`: vista principal de 1440 × 1000 px.
- `administracion-movil.svg`: vista de 390 px de ancho con desplazamiento vertical.
- `confirmar-desactivacion.svg`: confirmación de la acción de desactivar.

La propuesta usa la paleta actual (`#FAF3E8`, `#FFFCF7`, `#F2D5C6`, `#DFE6D4`, `#F6E3B5`, `#A34332`, `#3A2A24`), Inter y Manrope. Estos SVG son referencias visuales; la interfaz funcional está en las plantillas y estilos de `app/mail_archive_ui`.

Para colocarla en el archivo de Figma, crea una página llamada **Administración de perfiles · Mail Archive** y arrastra los tres SVG al lienzo. Las figuras y textos del SVG se pueden editar tras importar, según el tratamiento de fuentes de Figma. Para regenerarlos, ejecuta `python design/perfiles-admin/generar.py` desde la raíz del repositorio.
