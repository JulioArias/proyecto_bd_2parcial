# views/admin_access_page.py

import streamlit as st
from presentation.hooks.access_control_hook import access_control_hook


def mostrar_admin_access_page():
    """
    Renderiza la interfaz de usuario para la gestión de roles, permisos y vistas.
    Esta página es un componente de alta seguridad.
    """
    st.title("🔐 Gestión de Accesos del Sistema")
    perfil = st.session_state.get('perfil_usuario', {})
    admin_user_id = perfil.get('id')

    # --- BARRERA DE SEGURIDAD ---
    # Solo usuarios con el permiso 'gestionar_accesos' pueden ver esta página.
    if not access_control_hook.user_has_permission(admin_user_id, 'gestionar_accesos'):
        st.error("⛔ No tienes los permisos necesarios para acceder a esta página.")
        st.warning("Contacta a un Super Administrador si crees que esto es un error.")
        return

    # --- Cargar todos los datos necesarios ---
    # Usamos session_state para evitar recargar en cada rerun.
    if 'admin_data' not in st.session_state:
        st.session_state.admin_data = access_control_hook.get_all_data_for_admin_page()

    admin_data = st.session_state.admin_data
    all_users = admin_data['usuarios']
    all_roles = admin_data['roles']
    all_permissions = admin_data['permisos']
    all_views = admin_data['vistas']

    tab1, tab2, tab3 = st.tabs(["👥 Roles por Usuario", "🔑 Permisos por Rol", "👁️ Vistas por Rol"])

    with tab1:
        st.subheader("Asignar o revocar roles a un usuario")
        selected_user_info = st.selectbox(
            "Selecciona un Usuario",
            options=all_users,
            format_func=lambda u: f"{u['nombre_completo']} ({u['nombre_usuario']})",
            key="user_select"
        )

        if selected_user_info:
            user_id = selected_user_info['id']
            current_user_roles = access_control_hook.get_user_roles(user_id)
            current_role_ids = {r['id'] for r in current_user_roles}

            st.write(
                f"**Roles actuales:** {', '.join([r['nombre'] for r in current_user_roles]) if current_user_roles else 'Ninguno'}")

            # Asignar rol
            roles_to_add = [r for r in all_roles if r['id'] not in current_role_ids]
            selected_role_to_add = st.selectbox("Asignar nuevo rol", options=[None] + roles_to_add,
                                                format_func=lambda r: r['nombre'] if r else "Seleccionar...")
            if st.button("Asignar Rol", disabled=not selected_role_to_add):
                access_control_hook.assign_role_to_user(user_id, selected_role_to_add['id'], admin_user_id,
                                                        selected_user_info, selected_role_to_add['nombre'])
                st.success(
                    f"Rol '{selected_role_to_add['nombre']}' asignado a {selected_user_info['nombre_completo']}.")
                del st.session_state.admin_data  # Forzar recarga de datos
                st.rerun()

            # Revocar rol
            roles_to_remove = current_user_roles
            selected_role_to_remove = st.selectbox("Revocar un rol existente", options=[None] + roles_to_remove,
                                                   format_func=lambda r: r['nombre'] if r else "Seleccionar...")
            if st.button("Revocar Rol", disabled=not selected_role_to_remove, type="primary"):
                access_control_hook.remove_role_from_user(user_id, selected_role_to_remove['id'], admin_user_id,
                                                          selected_user_info, selected_role_to_remove['nombre'])
                st.error(
                    f"Rol '{selected_role_to_remove['nombre']}' revocado de {selected_user_info['nombre_completo']}.")
                del st.session_state.admin_data  # Forzar recarga de datos
                st.rerun()

    with tab2:
        st.subheader("Añadir permisos a un rol")
        selected_role_info_perm = st.selectbox("Selecciona un Rol", options=all_roles,
                                               format_func=lambda r: r['nombre'], key="role_select_perm")
        if selected_role_info_perm:
            role_id = selected_role_info_perm['id']
            role_name = selected_role_info_perm['nombre']
            current_role_perms = access_control_hook.get_role_permissions(role_id)
            current_perm_ids = {p['id'] for p in current_role_perms}

            st.write(
                f"**Permisos actuales:** {', '.join([p['nombre'] for p in current_role_perms]) if current_role_perms else 'Ninguno'}")

            perms_to_add = [p for p in all_permissions if p['id'] not in current_perm_ids]
            selected_perm_to_add = st.selectbox("Añadir nuevo permiso", options=[None] + perms_to_add,
                                                format_func=lambda
                                                    p: f"{p['nombre']} ({p['modulo']})" if p else "Seleccionar...")
            if st.button("Añadir Permiso", disabled=not selected_perm_to_add):
                access_control_hook.add_permission_to_role(role_id, selected_perm_to_add['id'], admin_user_id,
                                                           role_name, selected_perm_to_add['nombre'])
                st.success(f"Permiso '{selected_perm_to_add['nombre']}' añadido al rol '{role_name}'.")
                del st.session_state.admin_data
                st.rerun()

    with tab3:
        st.subheader("Dar acceso de vistas a un rol")
        selected_role_info_view = st.selectbox("Selecciona un Rol", options=all_roles,
                                               format_func=lambda r: r['nombre'], key="role_select_view")
        if selected_role_info_view:
            role_id = selected_role_info_view['id']
            role_name = selected_role_info_view['nombre']
            current_role_views = access_control_hook.get_role_views(role_id)
            current_view_ids = {v['id'] for v in current_role_views}

            st.write(
                f"**Vistas actuales:** {', '.join([v['nombre'] for v in current_role_views]) if current_role_views else 'Ninguna'}")

            views_to_add = [v for v in all_views if v['id'] not in current_view_ids]
            selected_view_to_add = st.selectbox("Dar acceso a nueva vista", options=[None] + views_to_add,
                                                format_func=lambda
                                                    v: f"{v['titulo']} ({v['modulo']})" if v else "Seleccionar...")
            if st.button("Dar Acceso a Vista", disabled=not selected_view_to_add):
                access_control_hook.add_view_to_role(role_id, selected_view_to_add['id'], admin_user_id, role_name,
                                                     selected_view_to_add['nombre'])
                st.success(f"Acceso a la vista '{selected_view_to_add['titulo']}' concedido al rol '{role_name}'.")
                del st.session_state.admin_data
                st.rerun()
