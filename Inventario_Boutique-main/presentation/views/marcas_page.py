# views/marcas_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.marcas_hook import marcas_hook
from presentation.hooks.access_control_hook import access_control_hook


def _display_interactive_table(df: pd.DataFrame):
    st.header("Listado de Marcas")

    search_term = st.text_input("Buscar por nombre...", key="search_marca")
    if search_term:
        df = df[df['nombre'].str.contains(search_term, case=False, na=False)]

    if df.empty:
        st.info("No se encontraron marcas que coincidan con la búsqueda.")
        return df

    items_per_page = st.selectbox("Items por página", [10, 25, 50], index=0, key="items_marca")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1, key="page_marca")
    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy()
    column_map = {'id': 'ID', 'nombre': 'Nombre', 'descripcion': 'Descripción', 'activa': 'Activa'}
    df_display.rename(columns=column_map, inplace=True)

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} marcas.")
    display_columns = ['ID', 'Nombre', 'Descripción', 'Activa']
    st.dataframe(df_display.iloc[start_index:end_index][display_columns], use_container_width=True, hide_index=True)
    return df


def mostrar_marcas_page():
    st.title("🏷️ Gestión de Marcas")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')

    # Permisos
    can_view = access_control_hook.user_has_permission(usuario_id, 'ver_marcas')
    can_create = access_control_hook.user_has_permission(usuario_id, 'crear_marca')
    can_edit = access_control_hook.user_has_permission(usuario_id, 'editar_marca')
    can_delete = access_control_hook.user_has_permission(usuario_id, 'eliminar_marca')

    if not can_view:
        st.error("⛔ No tienes permiso para ver las marcas.")
        return

    if 'marcas_data' not in st.session_state:
        st.session_state.marcas_data = marcas_hook.get_all()

    marcas_list = st.session_state.marcas_data
    df_marcas_full = pd.DataFrame(marcas_list)

    tab_view, tab_add_edit = st.tabs(["Ver Marcas", "Añadir / Editar Marca"])

    with tab_view:
        if not df_marcas_full.empty:
            df_filtered = _display_interactive_table(df_marcas_full)

            st.subheader("Acciones")
            col1, col2 = st.columns([2, 1])
            with col1:
                marca_options = {f"ID: {row['id']} - {row['nombre']}": row['id'] for index, row in
                                 df_filtered.iterrows()}
                selected_option = st.selectbox("Selecciona una marca para una acción",
                                               options=list(marca_options.keys()))
                selected_id = marca_options.get(selected_option)

            with col2:
                st.write("")
                if st.button("✏️ Editar Seleccionada", disabled=not can_edit or not selected_id):
                    marca_a_editar = next((m for m in marcas_list if m['id'] == selected_id), None)
                    if marca_a_editar:
                        st.session_state.marca_a_editar = marca_a_editar
                        st.info(f"Datos de '{marca_a_editar['nombre']}' cargados en el formulario.")

                if st.button("🗑️ Eliminar Seleccionada", disabled=not can_delete or not selected_id, type="primary"):
                    success, message = marcas_hook.delete(selected_id, perfil.get('sesion_id'), usuario_id)
                    if success:
                        st.success(message)
                        del st.session_state.marcas_data
                        st.rerun()
                    else:
                        st.error(message)
        else:
            st.info("No hay marcas registradas.")

    with tab_add_edit:
        is_editing = 'marca_a_editar' in st.session_state and st.session_state.marca_a_editar is not None
        st.header("Editar Marca Existente" if is_editing else "Añadir Nueva Marca")
        marca_data = st.session_state.get('marca_a_editar', {})

        with st.form(key="marca_form"):
            nombre = st.text_input("Nombre de la Marca*", value=marca_data.get('nombre', ''))
            descripcion = st.text_area("Descripción", value=marca_data.get('descripcion', ''))
            activa = st.checkbox("Activa", value=marca_data.get('activa', True))
            submitted = st.form_submit_button("Guardar Marca")

            if submitted:
                if is_editing:
                    if can_edit:
                        success, message = marcas_hook.update(marca_data['id'], nombre, descripcion, activa,
                                                              perfil.get('sesion_id'), usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.marca_a_editar;
                            del st.session_state.marcas_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para editar marcas.")
                else:  # Creando
                    if can_create:
                        success, message = marcas_hook.create(nombre, descripcion, perfil.get('sesion_id'), usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.marcas_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para crear marcas.")

        if is_editing:
            if st.button("Cancelar Edición"):
                del st.session_state.marca_a_editar
                st.rerun()
