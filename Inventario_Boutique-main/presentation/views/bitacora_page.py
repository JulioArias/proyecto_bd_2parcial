# views/bitacora_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.bitacora_hook import bitacora_hook
from presentation.hooks.access_control_hook import access_control_hook
from fpdf import FPDF


# --- Helper para la descarga de PDF ---
def dataframe_to_pdf(df, title, filename):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", 'B', 16)
    pdf.cell(0, 10, title, 0, 1, 'C')
    pdf.ln(10)

    pdf.set_font("Arial", 'B', 8)
    # Encabezados
    column_widths = [25, 35, 20, 20, 90]
    headers = list(df.columns)
    for i, header in enumerate(headers):
        pdf.cell(column_widths[i], 10, header, 1, 0, 'C')
    pdf.ln()

    # Datos
    pdf.set_font("Arial", '', 8)
    for index, row in df.iterrows():
        for i, item in enumerate(row):
            pdf.cell(column_widths[i], 10, str(item), 1, 0)
        pdf.ln()

    return pdf.output(dest='S').encode('latin-1')


def mostrar_bitacora_page():
    st.title("📝 Bitácora del Sistema")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')

    if not access_control_hook.user_has_permission(usuario_id, 'ver_bitacora'):
        st.error("⛔ No tienes permiso para acceder a esta sección.")
        return

    # Cargar datos una sola vez
    if 'bitacora_data' not in st.session_state:
        st.session_state.bitacora_data = {
            "acciones": bitacora_hook.get_log_acciones(),
            "sesiones": bitacora_hook.get_log_sesiones()
        }

    df_acciones = pd.DataFrame(st.session_state.bitacora_data["acciones"])
    df_sesiones = pd.DataFrame(st.session_state.bitacora_data["sesiones"])

    tab_acciones, tab_sesiones = st.tabs(["Registro de Acciones", "Registro de Sesiones"])

    # --- Pestaña 1: Bitácora de Acciones ---
    with tab_acciones:
        st.header("Actividad del Sistema")
        df_filtered_acciones = df_acciones.copy()

        # Filtros
        col1, col2, col3 = st.columns(3)
        with col1:
            usuarios = ["Todos"] + list(df_filtered_acciones['nombre_usuario'].dropna().unique())
            user_filter = st.selectbox("Filtrar por Usuario", usuarios, key="user_filter")
            if user_filter != "Todos":
                df_filtered_acciones = df_filtered_acciones[df_filtered_acciones['nombre_usuario'] == user_filter]
        with col2:
            acciones = ["Todas"] + list(df_filtered_acciones['accion'].dropna().unique())
            action_filter = st.selectbox("Filtrar por Acción", acciones, key="action_filter")
            if action_filter != "Todas":
                df_filtered_acciones = df_filtered_acciones[df_filtered_acciones['accion'] == action_filter]
        with col3:
            modulos = ["Todos"] + list(df_filtered_acciones['modulo'].dropna().unique())
            module_filter = st.selectbox("Filtrar por Módulo", modulos, key="module_filter")
            if module_filter != "Todos":
                df_filtered_acciones = df_filtered_acciones[df_filtered_acciones['modulo'] == module_filter]

        # Paginación
        items_per_page_a = st.selectbox("Items por página", [15, 30, 50], key="items_acc")
        total_items_a = len(df_filtered_acciones)
        total_pages_a = max(1, (total_items_a - 1) // items_per_page_a + 1)
        current_page_a = st.number_input("Página", min_value=1, max_value=total_pages_a, value=1, key="page_acc")
        start_index_a = (current_page_a - 1) * items_per_page_a
        end_index_a = start_index_a + items_per_page_a

        # Display
        df_display_a = df_filtered_acciones.iloc[start_index_a:end_index_a]
        st.dataframe(df_display_a, use_container_width=True, hide_index=True)

        # Descargas
        col_dl1, col_dl2 = st.columns(2)
        with col_dl1:
            st.download_button("📥 Descargar CSV", df_filtered_acciones.to_csv(index=False), "bitacora_acciones.csv",
                               "text/csv")
        with col_dl2:
            pdf_data = dataframe_to_pdf(
                df_filtered_acciones[['fecha', 'nombre_usuario', 'accion', 'modulo', 'descripcion']],
                "Bitacora de Acciones", "bitacora_acciones.pdf")
            st.download_button("📄 Descargar PDF", data=pdf_data, file_name="bitacora_acciones.pdf",
                               mime="application/pdf")

    # --- Pestaña 2: Bitácora de Sesiones ---
    with tab_sesiones:
        st.header("Historial de Inicios de Sesión")
        df_filtered_sesiones = df_sesiones.copy()

        # Filtros
        user_filter_s = st.selectbox("Filtrar por Usuario",
                                     ["Todos"] + list(df_filtered_sesiones['nombre_usuario'].dropna().unique()),
                                     key="user_filter_s")
        if user_filter_s != "Todos":
            df_filtered_sesiones = df_filtered_sesiones[df_filtered_sesiones['nombre_usuario'] == user_filter_s]

        # Paginación
        items_per_page_s = st.selectbox("Items por página", [15, 30, 50], key="items_ses")
        total_items_s = len(df_filtered_sesiones)
        total_pages_s = max(1, (total_items_s - 1) // items_per_page_s + 1)
        current_page_s = st.number_input("Página", min_value=1, max_value=total_pages_s, value=1, key="page_ses")
        start_index_s = (current_page_s - 1) * items_per_page_s
        end_index_s = start_index_s + items_per_page_s

        # Display
        df_display_s = df_filtered_sesiones.iloc[start_index_s:end_index_s]
        st.dataframe(df_display_s, use_container_width=True, hide_index=True)

        # Descargas
        col_dls1, col_dls2 = st.columns(2)
        with col_dls1:
            st.download_button("📥 Descargar CSV", df_filtered_sesiones.to_csv(index=False), "bitacora_sesiones.csv",
                               "text/csv")
        with col_dls2:
            pdf_data_s = dataframe_to_pdf(
                df_filtered_sesiones[['fecha_inicio', 'nombre_usuario', 'ip_address', 'user_agent', 'activa']],
                "Bitacora de Sesiones", "bitacora_sesiones.pdf")
            st.download_button("📄 Descargar PDF", data=pdf_data_s, file_name="bitacora_sesiones.pdf",
                               mime="application/pdf")
