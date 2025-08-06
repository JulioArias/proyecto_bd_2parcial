# views/proveedores_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.proveedores_hook import proveedores_hook
from presentation.hooks.access_control_hook import access_control_hook


def _display_interactive_table(df: pd.DataFrame):
    """
    Función de ayuda para mostrar una tabla con filtros, paginación y cabeceras normalizadas.
    """
    st.header("Listado de Proveedores")

    # --- Filtros ---
    search_term = st.text_input("Buscar por nombre, código o contacto...", key="search_prov")
    if search_term:
        df = df[df.apply(
            lambda row: search_term.lower() in str(row.get('nombre', '')).lower() or
                        search_term.lower() in str(row.get('codigo', '')).lower() or
                        search_term.lower() in str(row.get('contacto', '')).lower(),
            axis=1
        )]

    if df.empty:
        st.info("No se encontraron proveedores que coincidan con la búsqueda.")
        return df

    # --- Paginación ---
    items_per_page = st.selectbox("Items por página", [10, 25, 50], index=0, key="items_prov")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1, key="page_prov")

    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    # --- Normalización de Nombres de Columnas ---
    df_display = df.copy()
    column_map = {
        'id': 'ID', 'codigo': 'Código', 'nombre': 'Nombre', 'contacto': 'Contacto',
        'telefono': 'Teléfono', 'email': 'Email', 'activo': 'Activo'
    }
    df_display.rename(columns=column_map, inplace=True)

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} proveedores.")

    display_columns = ['ID', 'Código', 'Nombre', 'Contacto', 'Teléfono', 'Email', 'Activo']
    existing_display_columns = [col for col in display_columns if col in df_display.columns]

    st.dataframe(df_display.iloc[start_index:end_index][existing_display_columns], use_container_width=True,
                 hide_index=True)
    return df


def mostrar_proveedores_page():
    st.title("🚚 Gestión de Proveedores")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    # FIX: Obtener sesion_id para la auditoría
    sesion_id = perfil.get('sesion_id')

    # --- Permisos Requeridos ---
    can_view = access_control_hook.user_has_permission(usuario_id, 'ver_proveedores')
    can_create = access_control_hook.user_has_permission(usuario_id, 'crear_proveedor')
    can_edit = access_control_hook.user_has_permission(usuario_id, 'editar_proveedor')
    can_delete = access_control_hook.user_has_permission(usuario_id, 'eliminar_proveedor')

    if not can_view:
        st.error("⛔ No tienes permiso para ver los proveedores.")
        return

    # --- Cargar datos si no están en cache ---
    if 'proveedores_data' not in st.session_state:
        # FIX: Pasar los parámetros requeridos para la auditoría
        st.session_state.proveedores_data = proveedores_hook.get_all(sesion_id=sesion_id, usuario_id=usuario_id)

    df_proveedores_full = pd.DataFrame(st.session_state.proveedores_data)

    # --- Pestañas para la interfaz ---
    tab_view, tab_add_edit = st.tabs(["Ver Proveedores", "Añadir / Editar Proveedor"])

    with tab_view:
        if not df_proveedores_full.empty:
            df_filtered = _display_interactive_table(df_proveedores_full)

            st.subheader("Acciones")
            col1, col2 = st.columns([2, 1])
            with col1:
                proveedor_options = {
                    f"ID: {row['id']} - {row['nombre']}": row['id']
                    for index, row in df_filtered.iterrows()
                }
                selected_option = st.selectbox(
                    "Selecciona un proveedor de la lista para una acción",
                    options=list(proveedor_options.keys())
                )
                selected_id = proveedor_options.get(selected_option)

            with col2:
                st.write("")
                if st.button("✏️ Editar Seleccionado", disabled=not can_edit or not selected_id):
                    proveedor_to_edit = next((p for p in st.session_state.proveedores_data if p['id'] == selected_id),
                                             None)
                    if proveedor_to_edit:
                        st.session_state.proveedor_a_editar = proveedor_to_edit
                        st.info(
                            f"Datos de '{proveedor_to_edit['nombre']}' cargados. Ve a la pestaña 'Añadir / Editar'.")

                if st.button("🗑️ Eliminar Seleccionado", disabled=not can_delete or not selected_id, type="primary"):
                    success, message = proveedores_hook.delete(selected_id, sesion_id, usuario_id)
                    if success:
                        st.success(message)
                        del st.session_state.proveedores_data
                        st.rerun()
                    else:
                        st.error(message)
        else:
            st.info("No hay proveedores registrados.")

    with tab_add_edit:
        is_editing = 'proveedor_a_editar' in st.session_state and st.session_state.proveedor_a_editar is not None
        header_text = "Editar Proveedor Existente" if is_editing else "Añadir Nuevo Proveedor"
        st.header(header_text)

        proveedor_data = st.session_state.get('proveedor_a_editar', {})

        with st.form(key="proveedor_form", clear_on_submit=False):
            nombre = st.text_input("Nombre del Proveedor*", value=proveedor_data.get('nombre', ''))
            codigo = st.text_input("Código del Proveedor*", value=proveedor_data.get('codigo', ''))
            contacto = st.text_input("Nombre de Contacto", value=proveedor_data.get('contacto', ''))
            telefono = st.text_input("Teléfono", value=proveedor_data.get('telefono', ''))
            email = st.text_input("Email", value=proveedor_data.get('email', ''))
            direccion = st.text_area("Dirección", value=proveedor_data.get('direccion', ''))
            ciudad = st.text_input("Ciudad", value=proveedor_data.get('ciudad', ''))
            pais = st.text_input("País", value=proveedor_data.get('pais', 'Ecuador'))
            activo = st.checkbox("Activo", value=proveedor_data.get('activo', True))

            submitted = st.form_submit_button("Guardar Proveedor")

            if submitted:
                datos_form = {'nombre': nombre, 'codigo': codigo, 'contacto': contacto, 'telefono': telefono,
                              'email': email, 'direccion': direccion, 'ciudad': ciudad, 'pais': pais, 'activo': activo}

                if is_editing:
                    if can_edit:
                        success, message = proveedores_hook.update(proveedor_data['id'], datos_form,
                                                                   sesion_id, usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.proveedor_a_editar
                            del st.session_state.proveedores_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para editar proveedores.")
                else:
                    if can_create:
                        success, message = proveedores_hook.create(datos_form, sesion_id, usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.proveedores_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para crear proveedores.")

        if is_editing:
            if st.button("Cancelar Edición"):
                del st.session_state.proveedor_a_editar
                st.rerun()
