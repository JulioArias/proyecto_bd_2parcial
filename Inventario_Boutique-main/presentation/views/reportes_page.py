# views/reportes_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.reportes_hook import reportes_hook
from presentation.hooks.access_control_hook import access_control_hook
from datetime import date, timedelta
from fpdf import FPDF


def _df_to_pdf(df: pd.DataFrame, title: str) -> bytes:
    """Convierte un DataFrame de Pandas a un PDF."""
    pdf = FPDF(orientation='L')  # Orientación horizontal para más columnas
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(0, 10, title, 0, 1, "C")
    pdf.ln(5)

    pdf.set_font("Arial", "B", 7)
    # Encabezados
    col_width = pdf.w / (len(df.columns) + 1)
    for col in df.columns:
        pdf.cell(col_width, 10, str(col), 1, 0, "C")
    pdf.ln()

    # Filas
    pdf.set_font("Arial", "", 7)
    for index, row in df.iterrows():
        for col in df.columns:
            pdf.cell(col_width, 10, str(row[col]), 1, 0)
        pdf.ln()

    return pdf.output(dest='S').encode('latin-1')


def _render_sales_reports(usuario_id, roles, perfil, can_export):
    """Muestra la sección de reportes de ventas."""
    st.header("Análisis de Ventas")
    sesion_id = perfil.get('sesion_id')

    # Filtros de fecha y vendedor
    col1, col2, col3 = st.columns(3)
    with col1:
        fecha_inicio = st.date_input("Fecha de Inicio", date.today() - timedelta(days=30))
    with col2:
        fecha_fin = st.date_input("Fecha de Fin", date.today())

    selected_user_id = None
    if 'Vendedor' not in roles:
        with col3:
            all_users = reportes_hook.get_all_users_for_filter()
            user_options = {u['nombre_completo']: u['id'] for u in all_users}
            user_options["Todos los Vendedores"] = None
            selected_user_name = st.selectbox("Filtrar por Vendedor",
                                              options=["Todos los Vendedores"] + list(user_options.keys()))
            selected_user_id = user_options.get(selected_user_name)
    else:
        selected_user_id = usuario_id
        st.info(f"Mostrando reportes para: **{perfil.get('nombre_completo', 'Usuario')}**")

    if st.button("Generar Reporte de Ventas"):
        sales_data = reportes_hook.get_sales_report_by_period(fecha_inicio, fecha_fin, sesion_id, usuario_id,
                                                              selected_user_id)
        if sales_data:
            df_sales = pd.DataFrame(sales_data).set_index('fecha')
            st.subheader("Resumen de Ventas por Día")
            st.line_chart(df_sales['total_ventas'])
            st.dataframe(df_sales, use_container_width=True)
            if can_export:
                st.download_button("📥 CSV", df_sales.to_csv(), "reporte_ventas.csv", "text/csv")
                st.download_button("📄 PDF", data=_df_to_pdf(df_sales.reset_index(), "Reporte de Ventas"),
                                   file_name="reporte_ventas.pdf")
        else:
            st.warning("No se encontraron ventas en el período seleccionado.")

    st.markdown("---")
    st.header("Top Productos Más Vendidos")
    top_products_data = reportes_hook.get_top_selling_products_report(sesion_id, usuario_id)
    if top_products_data:
        df_top = pd.DataFrame(top_products_data)
        st.bar_chart(df_top.set_index('producto')['cantidad_total_vendida'])
        st.dataframe(df_top, use_container_width=True)
        if can_export:
            st.download_button("📥 CSV (Top Productos)", df_top.to_csv(index=False), "reporte_top_productos.csv")


def _render_inventory_reports(can_export, sesion_id, usuario_id):
    """Muestra la sección de reportes de inventario."""
    st.header("Análisis de Inventario")
    st.subheader("Resumen de Inventario por Categoría y Marca")
    inventory_summary = reportes_hook.get_inventory_summary(sesion_id, usuario_id)
    if inventory_summary:
        df_summary = pd.DataFrame(inventory_summary)
        st.dataframe(df_summary, use_container_width=True)
        if can_export:
            st.download_button("📥 CSV (Resumen)", df_summary.to_csv(index=False), "reporte_resumen_inventario.csv")

    st.markdown("---")
    st.subheader("Productos con Bajo Stock")
    low_stock_products = reportes_hook.get_low_stock_products(sesion_id, usuario_id)
    if low_stock_products:
        df_low_stock = pd.DataFrame(low_stock_products)
        st.dataframe(df_low_stock, use_container_width=True)
        if can_export:
            st.download_button("📥 CSV (Bajo Stock)", df_low_stock.to_csv(index=False), "reporte_bajo_stock.csv")
    else:
        st.info("¡Felicidades! No hay productos con bajo stock.")


def mostrar_reportes_page():
    st.title("📈 Centro de Reportes")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    sesion_id = perfil.get('sesion_id')
    roles = perfil.get('roles', [])

    can_view_sales = access_control_hook.user_has_permission(usuario_id, 'ver_reportes_ventas')
    can_view_inventory = access_control_hook.user_has_permission(usuario_id, 'ver_reportes_inventario')
    can_export = access_control_hook.user_has_permission(usuario_id, 'exportar_reportes')

    if not can_view_sales and not can_view_inventory:
        st.error("⛔ No tienes permiso para ver ningún reporte.")
        return

    tab_names = []
    if can_view_sales: tab_names.append("📊 Reportes de Ventas")
    if can_view_inventory: tab_names.append("📦 Reportes de Inventario")

    if not tab_names: return

    tabs = st.tabs(tab_names)

    tab_index = 0
    if can_view_sales:
        with tabs[tab_index]:
            _render_sales_reports(usuario_id, roles, perfil, can_export)
        tab_index += 1

    if can_view_inventory:
        with tabs[tab_index]:
            _render_inventory_reports(can_export, sesion_id, usuario_id)
