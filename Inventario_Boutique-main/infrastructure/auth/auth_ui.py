# auth_ui.py

import streamlit as st
import time
from presentation.hooks.auth_hook import auth_hook  # Importamos el hook de autenticación


def set_login_style():
    """Aplica el estilo CSS para la página de login."""
    st.markdown("""
    <style>
        .main { background-color: #f8f9fa; }
        .stButton>button {
            background-color: #e83e8c; color: white; border: none; padding: 10px 24px;
            border-radius: 8px; font-size: 16px; font-weight: 500; transition: all 0.3s; width: 100%;
        }
        .stButton>button:hover {
            background-color: #d33682; transform: translateY(-2px); box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        .login-container {
            max-width: 480px; margin: 0 auto; padding: 2rem; border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1); background-color: white;
        }
        .title { color: #e83e8c; text-align: center; margin-bottom: 1.5rem; }
        .footer { text-align: center; margin-top: 2rem; color: #6c757d; font-size: 14px; }
    </style>
    """, unsafe_allow_html=True)


def mostrar_login_registro():
    """
    Renderiza la interfaz de usuario para el login y el registro, utilizando el AuthHook.
    """
    set_login_style()

    with st.container():
        # Centramos el contenedor de login en la página
        _, col_login, _ = st.columns([1, 1.5, 1])

        with col_login:
            st.markdown('<div class="login-container">', unsafe_allow_html=True)
            st.markdown('<h1 class="title">Boutique Cherry 🍒</h1>', unsafe_allow_html=True)

            tab_login, tab_registro = st.tabs(["**Iniciar Sesión**", "**Registrarse**"])

            # --- Pestaña de Inicio de Sesión ---
            with tab_login:
                with st.form("form_login"):
                    username = st.text_input("Nombre de usuario", placeholder="Ingresa tu usuario")
                    password = st.text_input("Contraseña", type="password", placeholder="Ingresa tu contraseña")

                    if st.form_submit_button("Ingresar al sistema"):
                        if not username or not password:
                            st.error("⚠️ Todos los campos son requeridos.")
                        else:
                            with st.spinner("Verificando..."):
                                # Llamamos al método login del hook
                                perfil_completo = auth_hook.login(username, password)

                            if perfil_completo:
                                st.success(f"¡Bienvenido, {perfil_completo['nombre_completo']}!")
                                # Guardamos toda la información crítica en la sesión
                                st.session_state['autenticado'] = True
                                st.session_state['perfil_usuario'] = perfil_completo
                                time.sleep(1)
                                st.rerun()
                            else:
                                st.error("❌ Credenciales incorrectas o usuario inactivo.")

            # --- Pestaña de Registro ---
            with tab_registro:
                with st.form("form_registro"):
                    st.markdown("Crea una cuenta. Serás asignado como 'Invitado' por defecto.")
                    nombre_completo = st.text_input("Nombre Completo*", key="reg_name")
                    nombre_usuario = st.text_input("Nombre de Usuario*", key="reg_user")
                    email = st.text_input("Email*", key="reg_email")
                    contrasena = st.text_input("Contraseña*", type="password", key="reg_pass")

                    if st.form_submit_button("Crear Cuenta"):
                        if not all([nombre_completo, nombre_usuario, email, contrasena]):
                            st.warning("Todos los campos marcados con * son obligatorios.")
                        else:
                            with st.spinner("Creando cuenta..."):
                                exito, mensaje = auth_hook.registrar_usuario(nombre_completo, nombre_usuario, email,
                                                                             contrasena)
                            if exito:
                                st.success(mensaje)
                            else:
                                st.error(mensaje)

            st.markdown('<div class="footer">Boutique Cherry &copy; 2025</div>', unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)


def cerrar_sesion():
    """
    Función de UI que llama al hook para finalizar la sesión y limpia el estado de Streamlit.
    """
    if st.session_state.get('autenticado'):
        with st.spinner("Cerrando sesión..."):
            # Obtenemos los IDs necesarios de la sesión ANTES de borrarla
            sesion_id = st.session_state.perfil_usuario.get('sesion_id')
            usuario_id = st.session_state.perfil_usuario.get('id')

            # Llamamos al hook para que registre el logout en la base de datos
            auth_hook.logout(sesion_id, usuario_id)

            # Limpiamos el estado de la sesión de Streamlit
            for key in list(st.session_state.keys()):
                del st.session_state[key]

            time.sleep(1)
            st.rerun()

