# views/clientes_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.clientes_hook import clientes_hook
from presentation.hooks.access_control_hook import access_control_hook
from datetime import date

def _display_interactive_table(df: pd.DataFrame):
    st.header("Listado de Clientes")

    search_term = st.text_input("Buscar por nombre, cédula o email...", key="search_cliente")
    if search_term:
        df = df[df.apply(
            lambda row: search_term.lower() in str(row.get('nombre_completo', '')).lower() or
                        search_term.lower() in str(row.get('cedula', '')).lower() or
                        search_term.lower() in str(row.get('email', '')).lower(),
            axis=1
        )]

    if df.empty:
        st.info("No se encontraron clientes que coincidan con la búsqueda.")
        return df

    items_per_page = st.selectbox("Items por página", [10, 25, 50], index=0, key="items_cliente")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1, key="page_cliente")
    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy()
    column_map = {'id': 'ID', 'cedula': 'Cédula', 'nombre_completo': 'Nombre Completo', 'telefono': 'Teléfono',
                  'email': 'Email', 'activo': 'Activo'}
    df_display.rename(columns=column_map, inplace=True)

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} clientes.")
    display_columns = ['ID', 'Cédula', 'Nombre Completo', 'Teléfono', 'Email', 'Activo']
    st.dataframe(df_display.iloc[start_index:end_index][display_columns], use_container_width=True, hide_index=True)
    return df

def mostrar_clientes_page():
    st.title("👥 Gestión de Clientes")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    # FIX: Obtener sesion_id para la auditoría
    sesion_id = perfil.get('sesion_id')

    # Permisos
    can_view = access_control_hook.user_has_permission(usuario_id, 'ver_clientes')
    can_create = access_control_hook.user_has_permission(usuario_id, 'crear_cliente')
    can_edit = access_control_hook.user_has_permission(usuario_id, 'editar_cliente')
    can_delete = access_control_hook.user_has_permission(usuario_id, 'eliminar_cliente')

    if not can_view:
        st.error("⛔ No tienes permiso para ver los clientes.")
        return

    if 'clientes_data' not in st.session_state:
        # FIX: Pasar los parámetros requeridos para la auditoría
        st.session_state.clientes_data = clientes_hook.get_all(sesion_id=sesion_id, usuario_id=usuario_id)

    df_clientes_full = pd.DataFrame(st.session_state.clientes_data)

    tab_view, tab_add_edit = st.tabs(["Ver Clientes", "Añadir / Editar Cliente"])

    with tab_view:
        if not df_clientes_full.empty:
            df_filtered = _display_interactive_table(df_clientes_full)

            st.subheader("Acciones")
            col1, col2 = st.columns([2, 1])
            with col1:
                cliente_options = {f"ID: {row['id']} - {row['nombre_completo']}": row['id'] for index, row in
                                   df_filtered.iterrows()}
                selected_option = st.selectbox("Selecciona un cliente para una acción",
                                               options=list(cliente_options.keys()))
                selected_id = cliente_options.get(selected_option)

            with col2:
                st.write("")
                if st.button("✏️ Editar Seleccionado", disabled=not can_edit or not selected_id):
                    cliente_a_editar = next((c for c in st.session_state.clientes_data if c['id'] == selected_id), None)
                    if cliente_a_editar:
                        st.session_state.cliente_a_editar = cliente_a_editar
                        st.info(f"Datos de '{cliente_a_editar['nombre_completo']}' cargados en el formulario.")

                if st.button("🗑️ Eliminar Seleccionado", disabled=not can_delete or not selected_id, type="primary"):
                    success, message = clientes_hook.delete(selected_id, sesion_id, usuario_id)
                    if success:
                        st.success(message)
                        del st.session_state.clientes_data
                        st.rerun()
                    else:
                        st.error(message)
        else:
            st.info("No hay clientes registrados.")

    with tab_add_edit:
        is_editing = 'cliente_a_editar' in st.session_state and st.session_state.cliente_a_editar is not None
        st.header("Editar Cliente Existente" if is_editing else "Añadir Nuevo Cliente")
        cliente_data = st.session_state.get('cliente_a_editar', {})

        with st.form(key="cliente_form"):
            nombre_completo = st.text_input("Nombre Completo*", value=cliente_data.get('nombre_completo', ''))
            cedula = st.text_input("Cédula/Identificación", value=cliente_data.get('cedula', ''))
            telefono = st.text_input("Teléfono", value=cliente_data.get('telefono', ''))
            email = st.text_input("Email", value=cliente_data.get('email', ''))
            direccion = st.text_area("Dirección", value=cliente_data.get('direccion', ''))
            # Asegurarse de que el valor de la fecha sea válido
            default_date = cliente_data.get('fecha_nacimiento')
            if not isinstance(default_date, date):
                default_date = date.today()
            fecha_nacimiento = st.date_input("Fecha de Nacimiento", value=default_date)
            activo = st.checkbox("Activo", value=cliente_data.get('activo', True))

            submitted = st.form_submit_button("Guardar Cliente")

            if submitted:
                datos_form = {'nombre_completo': nombre_completo, 'cedula': cedula, 'telefono': telefono,
                              'email': email, 'direccion': direccion, 'fecha_nacimiento': fecha_nacimiento,
                              'activo': activo}
                if is_editing:
                    if can_edit:
                        success, message = clientes_hook.update(cliente_data['id'], datos_form, sesion_id,
                                                                usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.cliente_a_editar
                            del st.session_state.clientes_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para editar clientes.")
                else:  # Creando
                    if can_create:
                        success, message = clientes_hook.create(datos_form, sesion_id, usuario_id)
                        if success:
                            st.success(message)
                            del st.session_state.clientes_data
                            st.rerun()
                        else:
                            st.error(message)
                    else:
                        st.error("No tienes permiso para crear clientes.")

        if is_editing:
            if st.button("Cancelar Edición"):
                del st.session_state.cliente_a_editar
                st.rerun()

