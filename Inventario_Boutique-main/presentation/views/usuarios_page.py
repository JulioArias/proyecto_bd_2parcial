# views/usuarios_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.usuarios_hook import usuarios_hook
from presentation.hooks.access_control_hook import access_control_hook


def _display_interactive_table(df: pd.DataFrame):
    st.header("Listado de Usuarios del Sistema")

    search_term = st.text_input("Buscar por nombre, usuario o email...", key="search_user")
    if search_term:
        df = df[df.apply(
            lambda row: search_term.lower() in str(row.get('nombre_completo', '')).lower() or
                        search_term.lower() in str(row.get('nombre_usuario', '')).lower() or
                        search_term.lower() in str(row.get('email', '')).lower(),
            axis=1
        )]

    if df.empty:
        st.info("No se encontraron usuarios que coincidan con la búsqueda.")
        return df

    items_per_page = st.selectbox("Items por página", [10, 25, 50], key="items_user")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, key="page_user")
    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy()
    column_map = {'id': 'ID', 'nombre_usuario': 'Usuario', 'nombre_completo': 'Nombre Completo', 'email': 'Email',
                  'activo': 'Activo', 'ultimo_acceso': 'Último Acceso', 'roles': 'Roles'}
    df_display.rename(columns=column_map, inplace=True)
    df_display['Último Acceso'] = pd.to_datetime(df_display['Último Acceso']).dt.strftime('%Y-%m-%d %H:%M')

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} usuarios.")
    display_columns = ['ID', 'Usuario', 'Nombre Completo', 'Email', 'Activo', 'Roles', 'Último Acceso']
    st.dataframe(df_display.iloc[start_index:end_index][display_columns], use_container_width=True, hide_index=True)
    return df


def mostrar_usuarios_page():
    st.title("👤 Gestión de Usuarios y Roles")
    perfil = st.session_state.get('perfil_usuario', {})
    admin_user_id = perfil.get('id')
    sesion_id = perfil.get('sesion_id')  # FIX: Agregar sesion_id

    # Permisos
    perms = {
        "view": access_control_hook.user_has_permission(admin_user_id, 'ver_usuarios'),
        "edit": access_control_hook.user_has_permission(admin_user_id, 'editar_usuario'),
        "assign_roles": access_control_hook.user_has_permission(admin_user_id, 'asignar_roles'),
    }

    if not perms["view"]:
        st.error("⛔ No tienes permiso para ver esta sección.")
        return

    # Carga de datos
    if 'users_data' not in st.session_state:
        # FIX: Pasar sesion_id y admin_user_id
        st.session_state.users_data = usuarios_hook.get_all_users_with_roles(sesion_id, admin_user_id)

    df_users_full = pd.DataFrame(st.session_state.users_data)

    tab_view, tab_edit, tab_roles = st.tabs(["Ver Usuarios", "Editar Usuario", "Asignar Roles"])

    with tab_view:
        if not df_users_full.empty:
            _display_interactive_table(df_users_full)
        else:
            st.info("No hay usuarios registrados en el sistema.")

    with tab_edit:
        st.header("Editar Información del Usuario")
        if not perms["edit"]:
            st.error("⛔ No tienes permiso para editar usuarios.")
        else:
            user_options = {f"ID: {row['id']} - {row['nombre_completo']}": row for i, row in df_users_full.iterrows()}
            selected_option = st.selectbox("Selecciona un usuario para editar", options=list(user_options.keys()))
            selected_user_data = user_options.get(selected_option)

            # CORRECCIÓN: Verificar si selected_user_data no es None y no está vacío
            if selected_user_data is not None and len(selected_user_data) > 0:
                with st.form("form_edit_user"):
                    st.write(f"**Usuario:** {selected_user_data['nombre_usuario']}")
                    nombre_completo = st.text_input("Nombre Completo*", value=selected_user_data.get('nombre_completo'))
                    email = st.text_input("Email*", value=selected_user_data.get('email'))
                    activo = st.checkbox("Activo", value=selected_user_data.get('activo', True))

                    submitted = st.form_submit_button("Guardar Cambios")
                    if submitted:
                        datos = {'nombre_completo': nombre_completo, 'email': email, 'activo': activo}
                        # FIX: Pasar sesion_id como tercer parámetro
                        success, msg = usuarios_hook.update_user(selected_user_data['id'], datos,
                                                                 sesion_id, admin_user_id)
                        if success:
                            st.success(msg)
                            del st.session_state.users_data
                            st.rerun()
                        else:
                            st.error(msg)

    with tab_roles:
        st.header("Asignar Roles a Usuarios")
        if not perms["assign_roles"]:
            st.error("⛔ No tienes permiso para asignar roles.")
        else:
            if 'roles_data' not in st.session_state:
                st.session_state.roles_data = usuarios_hook.get_all_roles()
            all_roles = st.session_state.roles_data

            user_role_options = {f"ID: {row['id']} - {row['nombre_completo']}": row for i, row in
                                 df_users_full.iterrows()}
            selected_role_option = st.selectbox("Selecciona un usuario para gestionar sus roles",
                                                options=list(user_role_options.keys()))
            selected_user_for_roles = user_role_options.get(selected_role_option)

            # CORRECCIÓN: Verificar si selected_user_for_roles no es None y no está vacío
            if selected_user_for_roles is not None and len(selected_user_for_roles) > 0:
                current_roles_names = selected_user_for_roles['roles']
                current_roles_ids = [r['id'] for r in all_roles if r['nombre'] in current_roles_names]

                st.write(
                    f"**Roles actuales de {selected_user_for_roles['nombre_completo']}:** {', '.join(current_roles_names) or 'Ninguno'}")

                col1, col2 = st.columns(2)
                with col1:
                    # Asignar Rol
                    roles_to_add = [r for r in all_roles if r['id'] not in current_roles_ids]
                    if roles_to_add:
                        role_to_add = st.selectbox("Asignar nuevo rol", options=roles_to_add,
                                                   format_func=lambda r: r['nombre'])
                        if st.button("Asignar Rol"):
                            # FIX: Pasar sesion_id como tercer parámetro
                            success, msg = usuarios_hook.assign_role_to_user(selected_user_for_roles['id'],
                                                                             role_to_add['id'], sesion_id,
                                                                             admin_user_id)
                            if success:
                                st.success(msg)
                                del st.session_state.users_data
                                st.rerun()
                            else:
                                st.error(msg)
                with col2:
                    # Revocar Rol
                    roles_to_remove = [r for r in all_roles if r['id'] in current_roles_ids]
                    if roles_to_remove:
                        role_to_remove = st.selectbox("Revocar un rol existente", options=roles_to_remove,
                                                      format_func=lambda r: r['nombre'])
                        if st.button("Revocar Rol", type="primary"):
                            # FIX: Pasar sesion_id como tercer parámetro
                            success, msg = usuarios_hook.remove_role_from_user(selected_user_for_roles['id'],
                                                                               role_to_remove['id'],
                                                                               sesion_id, admin_user_id)
                            if success:
                                st.success(msg)
                                del st.session_state.users_data
                                st.rerun()
                            else:
                                st.error(msg)