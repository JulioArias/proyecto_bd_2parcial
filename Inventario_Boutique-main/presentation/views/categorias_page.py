# views/categorias_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.categorias_hook import categorias_hook
from presentation.hooks.access_control_hook import access_control_hook


def _display_interactive_table(df: pd.DataFrame):
    """
    Función de ayuda para mostrar una tabla con filtros, paginación y cabeceras normalizadas.
    """
    st.header("Listado de Categorías")

    search_term = st.text_input("Buscar por nombre...", key="search_cat")
    if search_term:
        df = df[df['nombre'].str.contains(search_term, case=False, na=False)]

    if df.empty:
        st.info("No se encontraron categorías que coincidan con la búsqueda.")
        return df

    items_per_page = st.selectbox("Items por página", [10, 25, 50], index=0, key="items_cat")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1, key="page_cat")

    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy()
    column_map = {
        'id': 'ID',
        'nombre': 'Nombre',
        'descripcion': 'Descripción',
        'activa': 'Activa',
        'categoria_padre_nombre': 'Categoría Padre'
    }
    df_display.rename(columns={k: v for k, v in column_map.items() if k in df_display.columns}, inplace=True)

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} categorías.")
    display_columns = ['ID', 'Nombre', 'Descripción', 'Categoría Padre', 'Activa']
    existing_display_columns = [col for col in display_columns if col in df_display.columns]

    st.dataframe(df_display.iloc[start_index:end_index][existing_display_columns], use_container_width=True,
                 hide_index=True)
    return df


def mostrar_categorias_page():
    st.title("🗂️ Gestión de Categorías")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')

    # --- Permisos Requeridos ---
    can_view = access_control_hook.user_has_permission(usuario_id, 'ver_categorias')
    can_create = access_control_hook.user_has_permission(usuario_id, 'crear_categoria')
    can_edit = access_control_hook.user_has_permission(usuario_id, 'editar_categoria')
    can_delete = access_control_hook.user_has_permission(usuario_id, 'eliminar_categoria')

    if not can_view:
        st.error("⛔ No tienes permiso para ver las categorías.")
        return

    # --- Cargar datos si no están en cache ---
    if 'categorias_data' not in st.session_state:
        st.session_state.categorias_data = categorias_hook.get_all()

    categorias_list = st.session_state.categorias_data
    df_categorias_full = pd.DataFrame(categorias_list)

    # --- Pestañas para la interfaz ---
    tab_view, tab_add_edit = st.tabs(["Ver Categorías", "Añadir / Editar Categoría"])

    with tab_view:
        if not df_categorias_full.empty:
            df_filtered = _display_interactive_table(df_categorias_full)

            st.subheader("Acciones")
            col1, col2 = st.columns([2, 1])
            with col1:
                categoria_options = {
                    f"ID: {row['id']} - {row['nombre']}": row['id']
                    for index, row in df_filtered.iterrows()
                }
                selected_option = st.selectbox("Selecciona una categoría para una acción",
                                               options=list(categoria_options.keys()))
                selected_id = categoria_options.get(selected_option)

            with col2:
                st.write("")  # Espaciador
                if st.button("✏️ Editar Seleccionada", disabled=not can_edit or not selected_id):
                    categoria_a_editar = next((c for c in categorias_list if c['id'] == selected_id), None)
                    if categoria_a_editar:
                        st.session_state.categoria_a_editar = categoria_a_editar
                        st.info(f"Datos de '{categoria_a_editar['nombre']}' cargados en el formulario.")
                        # No se necesita rerun aquí

                if st.button("🗑️ Eliminar Seleccionada", disabled=not can_delete or not selected_id, type="primary"):
                    success, message = categorias_hook.delete(selected_id, perfil.get('sesion_id'), usuario_id)
                    if success:
                        st.success(message)
                        del st.session_state.categorias_data
                        st.rerun()
                    else:
                        st.error(message)
        else:
            st.info("No hay categorías registradas.")

    with tab_add_edit:
        is_editing = 'categoria_a_editar' in st.session_state and st.session_state.categoria_a_editar is not None
        header_text = "Editar Categoría Existente" if is_editing else "Añadir Nueva Categoría"
        st.header(header_text)

        categoria_data = st.session_state.get('categoria_a_editar', {})

        # Opciones para el selectbox de categoría padre
        cat_options_map = {cat['id']: cat['nombre'] for cat in categorias_list}
        cat_options_map[0] = "Ninguna (Categoría Principal)"
        parent_ids = sorted(cat_options_map.keys())

        default_index = parent_ids.index(
            categoria_data.get('categoria_padre_id', 0)) if is_editing and categoria_data.get(
            'categoria_padre_id') in parent_ids else 0

        with st.form(key="categoria_form", clear_on_submit=False):
            nombre = st.text_input("Nombre de la Categoría*", value=categoria_data.get('nombre', ''))
            descripcion = st.text_area("Descripción", value=categoria_data.get('descripcion', ''))
            selected_parent_id = st.selectbox("Categoría Padre", options=parent_ids,
                                              format_func=lambda id: cat_options_map[id], index=default_index)
            activa = st.checkbox("Activa", value=categoria_data.get('activa', True))

            submitted = st.form_submit_button("Guardar Categoría")

            if submitted:
                categoria_padre_id = selected_parent_id if selected_parent_id != 0 else None
                if is_editing:
                    if can_edit:
                        success, message = categorias_hook.update(categoria_data['id'], nombre, descripcion, activa,
                                                                  categoria_padre_id, perfil.get('sesion_id'),
                                                                  usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.categoria_a_editar
                            del st.session_state.categorias_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para editar categorías.")
                else:  # Creando
                    if can_create:
                        success, message = categorias_hook.create(nombre, descripcion, categoria_padre_id,
                                                                  perfil.get('sesion_id'), usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.categorias_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para crear categorías.")

        if is_editing:
            if st.button("Cancelar Edición"):
                del st.session_state.categoria_a_editar
                st.rerun()
