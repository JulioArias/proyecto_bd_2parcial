# app.py
# Archivo principal y enrutador de la aplicación Boutique Cherry

import streamlit as st
from collections import defaultdict

# Selector de base de datos antes de importar módulos que dependen de la conexión
from infrastructure.config.config import get_connection


# Selector de base de datos sin opción marcada por defecto
if 'db_elegida' not in st.session_state:
    st.title("🍒 Boutique Cherry - Selección de Base de Datos")
    db_option = st.radio("Selecciona la base de datos:", ["Local", "Remota"], index=None)
    if db_option:
        st.session_state['db_elegida'] = db_option.lower()
        st.rerun()
    else:
        st.warning("Por favor selecciona una base de datos para continuar.")
        st.stop()

# Intentar conectar y cerrar inmediatamente para validación
try:
    conn = get_connection()
    conn.close()
except Exception as e:
    st.error(f"No se pudo conectar a la base de datos: {e}")
    st.stop()

# --- Importación de Componentes y Vistas ---
from infrastructure.auth.auth_ui import mostrar_login_registro, cerrar_sesion
from presentation.hooks.access_control_hook import access_control_hook

# --- Importación de las páginas desde la carpeta 'views' ---
from presentation.views.dashboard_page import mostrar_dashboard_page
from presentation.views.admin_access_page import mostrar_admin_access_page
from presentation.views.proveedores_page import mostrar_proveedores_page
from presentation.views.categorias_page import mostrar_categorias_page
from presentation.views.marcas_page import mostrar_marcas_page
from presentation.views.clientes_page import mostrar_clientes_page
from presentation.views.productos_page import mostrar_productos_page
from presentation.views.compras_page import mostrar_compras_page
from presentation.views.ventas_page import mostrar_ventas_page
from presentation.views.usuarios_page import mostrar_usuarios_page
from presentation.views.bitacora_page import mostrar_bitacora_page
from presentation.views.reportes_page import mostrar_reportes_page

# =============================================================================
# MAPA DE ÍCONOS PARA EL MENÚ (Fácil de configurar)
# =============================================================================
ICON_MAP = {
    "dashboard": "📊", "admin_access": "🔐", "productos_lista": "📦",
    "productos_crear": "➕", "marcas_lista": "🏷️", "categorias_lista": "🗂️",
    "compras_lista": "📥", "proveedores_lista": "🚚", "ventas_nueva": "🛒",
    "ventas_lista": "🧾", "clientes_lista": "👥", "usuarios_lista": "👤",
    "reportes_ventas": "📈", "bitacora": "📜",
}

# =============================================================================
# MAPEO DE CLAVES DE VISTA A FUNCIONES DE RENDERIZADO
# =============================================================================
PAGINAS = {
    "dashboard": mostrar_dashboard_page,
    "productos_lista": mostrar_productos_page,
    "productos_crear": mostrar_productos_page,  # Dirige a la misma pág. de productos
    "marcas_lista": mostrar_marcas_page,
    "categorias_lista": mostrar_categorias_page,
    "ventas_nueva": mostrar_ventas_page,  # Dirige a la pág. de ventas
    "ventas_lista": mostrar_ventas_page,  # Dirige a la misma pág. de ventas
    "compras_lista": mostrar_compras_page,
    "proveedores_lista": mostrar_proveedores_page,
    "clientes_lista": mostrar_clientes_page,
    "usuarios_lista": mostrar_usuarios_page,
    "reportes_ventas": mostrar_reportes_page,
    "bitacora": mostrar_bitacora_page,
    "admin_access": mostrar_admin_access_page,
}


# =============================================================================
# LÓGICA DEL MENÚ DINÁMICO (VERSIÓN MEJORADA)
# =============================================================================
def mostrar_menu_dinamico():
    with st.sidebar:
        perfil = st.session_state.perfil_usuario
        db_actual = st.session_state.get('db_elegida', 'Local').capitalize()
        st.markdown(f"""
        <div style="text-align: center; margin-bottom: 15px;">
            <h3 style="color: #e83e8c; margin: 0;">🍒 Boutique Cherry</h3>
            <div style="font-size: 13px; color: #6c757d; margin-top: 5px;">
                {perfil['nombre_usuario']} ({perfil['roles'][0]})<br>
                <span style='font-size:12px;color:#e83e8c;'>Base de datos: <b>{db_actual}</b></span>
            </div>
        </div>
        <hr style="margin: 0 0 10px 0; border-color: #f8f9fa;">
        """, unsafe_allow_html=True)

        accessible_views = access_control_hook.get_user_accessible_views(perfil['id'])
        st.session_state.accessible_view_names = [v['nombre'] for v in accessible_views]

        dashboard_in_list = any(v['nombre'] == 'dashboard' for v in accessible_views)
        if not dashboard_in_list:
            dashboard_view = {'nombre': 'dashboard', 'titulo': 'Panel Principal', 'modulo': 'sistema'}
            accessible_views.insert(0, dashboard_view)
            st.session_state.accessible_view_names.insert(0, 'dashboard')

        menu_por_modulo = defaultdict(list)
        for vista in accessible_views:
            modulo_nombre = vista.get('modulo', 'General').capitalize()
            menu_por_modulo[modulo_nombre].append(vista)

        pagina_actual = st.session_state.get("pagina_actual", "dashboard")

        # Renderizar el menú con íconos y estado activo
        for modulo, vistas in sorted(menu_por_modulo.items()):
            with st.expander(f"**{modulo}**", expanded=True):
                for vista in vistas:
                    is_active = (pagina_actual == vista['nombre'])
                    icon = ICON_MAP.get(vista['nombre'], "📄")
                    label = f"{icon} {vista['titulo']}"

                    # El botón de la página activa se muestra como primario para resaltarlo
                    if st.button(label, key=f"nav_{vista['nombre']}", use_container_width=True,
                                 type="primary" if is_active else "secondary"):
                        st.session_state.pagina_actual = vista['nombre']

                        # Si se hace clic en una pestaña de ventas, se guarda la pestaña deseada
                        if vista['nombre'] == 'ventas_lista':
                            st.session_state.active_sales_tab = "Historial de Ventas"
                        elif vista['nombre'] == 'ventas_nueva':
                            st.session_state.active_sales_tab = "Nueva Venta"

                        st.rerun()
                        

        st.markdown("<hr style='margin: 10px 0 15px 0; border-color: #f8f9fa;'>", unsafe_allow_html=True)
        if st.button("🚪 Cerrar sesión", use_container_width=True):
            cerrar_sesion()


def mostrar_interfaz_principal():
    mostrar_menu_dinamico()

    if 'pagina_actual' not in st.session_state:
        st.session_state.pagina_actual = 'dashboard'

    pagina_actual_key = st.session_state.get("pagina_actual")

    if pagina_actual_key not in st.session_state.get('accessible_view_names', ['dashboard']):
        st.warning("Parece que ya no tienes acceso a la página anterior. Redirigiendo al Panel Principal.")
        st.session_state.pagina_actual = 'dashboard'
        pagina_actual_key = 'dashboard'

    main_content = st.container()
    if pagina_actual_key and pagina_actual_key in PAGINAS:
        with main_content:
            # Llamamos a la función de la página correspondiente
            PAGINAS[pagina_actual_key]()
    else:
        with main_content:
            st.error(f"Error de configuración: La página '{pagina_actual_key}' no está mapeada en la aplicación.")
            st.info("Por favor, contacta al administrador del sistema.")


def main():
    st.set_page_config(page_title="Boutique Cherry", page_icon="🍒", layout="wide", initial_sidebar_state="expanded")
    if 'autenticado' not in st.session_state or not st.session_state.autenticado:
        mostrar_login_registro()
    else:
        mostrar_interfaz_principal()


if __name__ == "__main__":
    main()
