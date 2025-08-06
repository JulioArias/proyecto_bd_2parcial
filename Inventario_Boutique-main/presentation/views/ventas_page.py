# views/ventas_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.ventas_hook import ventas_hook
from presentation.hooks.access_control_hook import access_control_hook


def _display_sales_history_table(df: pd.DataFrame):
    """
    Función de ayuda para mostrar el historial de ventas con filtros y paginación.
    """
    st.header("Historial de Ventas Realizadas")
    search_term = st.text_input("Buscar por Nº Venta, Vendedor, Cliente o Producto...", key="search_venta")
    if search_term:
        df = df[df.apply(
            lambda row: search_term.lower() in str(row.get('numero_venta', '')).lower() or
                        search_term.lower() in str(row.get('vendedor', '')).lower() or
                        search_term.lower() in str(row.get('cliente', '')).lower() or
                        search_term.lower() in str(row.get('producto', '')).lower(),
            axis=1
        )]

    if df.empty:
        st.info("No se encontraron ventas que coincidan con la búsqueda.")
        return

    items_per_page = st.selectbox("Ventas por página", [10, 25, 50], index=0, key="items_venta")
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)
    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1, key="page_venta")
    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy()
    column_map = {'numero_venta': 'Nº Venta', 'fecha': 'Fecha', 'vendedor': 'Vendedor', 'cliente': 'Cliente',
                  'producto': 'Producto', 'talla': 'Talla', 'color': 'Color', 'cantidad': 'Cant.',
                  'precio_unitario': 'P. Unit.', 'subtotal': 'Subtotal', 'total_venta': 'Total Venta',
                  'estado': 'Estado'}
    df_display.rename(columns=column_map, inplace=True)
    df_display['Fecha'] = pd.to_datetime(df_display['Fecha']).dt.strftime('%Y-%m-%d %H:%M')

    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} registros de venta.")
    display_columns = ['Nº Venta', 'Fecha', 'Vendedor', 'Cliente', 'Producto', 'Talla', 'Color', 'Cant.', 'P. Unit.',
                       'Subtotal', 'Total Venta', 'Estado']
    st.dataframe(df_display.iloc[start_index:end_index][display_columns], use_container_width=True, hide_index=True)


def mostrar_ventas_page():
    st.title("🛒 Punto de Venta")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    sesion_id = perfil.get('sesion_id')

    # Permisos
    can_create = access_control_hook.user_has_permission(usuario_id, 'crear_venta')
    can_view_history = access_control_hook.user_has_permission(usuario_id, 'ver_ventas')

    if 'venta_items' not in st.session_state:
        st.session_state.venta_items = []

    tab_pos, tab_history = st.tabs(["Nueva Venta", "Historial de Ventas"])

    with tab_pos:
        if not can_create:
            st.error("⛔ No tienes permiso para registrar nuevas ventas.")
        else:
            st.header("Registrar Nueva Venta")
            if 'sale_support_data' not in st.session_state:
                st.session_state.sale_support_data = {
                    "productos": ventas_hook.get_products_for_sale(sesion_id=sesion_id, usuario_id=usuario_id),
                    "clientes": ventas_hook.get_clients_for_sale(sesion_id=sesion_id, usuario_id=usuario_id)
                }
            support_data = st.session_state.sale_support_data

            st.subheader("1. Añadir Productos al Carrito")
            if not support_data["productos"]:
                st.warning("⚠️ No hay productos con stock disponibles para la venta.")
            else:
                productos_options = {
                    f"{p['sku']} - {p['nombre']} ({p['color']}, {p['talla']}) | Stock: {p['stock_actual']}": p for p in
                    support_data['productos']}
                selected_product_key = st.selectbox("Buscar Producto (solo con stock)",
                                                    options=list(productos_options.keys()))
                selected_product = productos_options.get(selected_product_key)

                col1, col2, col3 = st.columns(3)
                with col1:
                    cantidad = st.number_input("Cantidad*", min_value=1,
                                               max_value=selected_product.get('stock_actual', 1), step=1)
                with col2:
                    precio_unitario = float(selected_product.get('precio_venta', 0.0))
                    st.metric("Precio Unitario", f"S/. {precio_unitario:.2f}")
                with col3:
                    st.write("");
                    st.write("")
                    if st.button("➕ Añadir al Carrito"):
                        item = {"variante_id": selected_product['variante_id'], "sku": selected_product['sku'],
                                "nombre": selected_product['nombre'], "cantidad": cantidad,
                                "precio_unitario": precio_unitario, "subtotal": cantidad * precio_unitario}
                        st.session_state.venta_items.append(item)
                        st.rerun()

            st.subheader("2. Carrito de Venta Actual")
            if st.session_state.venta_items:
                df_items = pd.DataFrame(st.session_state.venta_items)
                st.dataframe(df_items[['sku', 'nombre', 'cantidad', 'precio_unitario', 'subtotal']],
                             use_container_width=True, hide_index=True)
                total_pedido = sum(item['subtotal'] for item in st.session_state.venta_items)
                st.metric("Subtotal de la Venta", f"S/. {total_pedido:.2f}")

                item_to_remove_sku = st.selectbox("Quitar un item del carrito", options=[None] + list(df_items['sku']))
                if st.button("➖ Quitar Item", type="primary"):
                    st.session_state.venta_items = [item for item in st.session_state.venta_items if
                                                    item['sku'] != item_to_remove_sku]
                    st.rerun()
            else:
                st.info("El carrito está vacío.")

            st.subheader("3. Finalizar Venta")
            if st.session_state.venta_items:
                with st.form("form_finalizar_venta"):
                    cliente_options = {f"{c['nombre_completo']} ({c['cedula'] or 'N/A'})": c['id'] for c in
                                       support_data['clientes']}
                    selected_cliente_key = st.selectbox("Cliente*", options=list(cliente_options.keys()))
                    descuento = st.number_input("Descuento Total (S/.)", min_value=0.0, format="%.2f")
                    metodo_pago = st.selectbox("Método de Pago", ["EFECTIVO", "TARJETA", "TRANSFERENCIA"])
                    observaciones = st.text_area("Observaciones (Opcional)")
                    submitted = st.form_submit_button("Registrar Venta")
                    if submitted:
                        venta_data = {'cliente_id': cliente_options[selected_cliente_key], 'descuento': descuento,
                                      'metodo_pago': metodo_pago, 'observaciones': observaciones}
                        success, msg = ventas_hook.create_new_sale(venta_data, st.session_state.venta_items, sesion_id,
                                                                   usuario_id)
                        if success:
                            st.success(msg)
                            st.session_state.venta_items = []
                            if 'sales_history_data' in st.session_state: del st.session_state.sales_history_data
                            if 'sale_support_data' in st.session_state: del st.session_state.sale_support_data
                            st.rerun()
                        else:
                            st.error(msg)

    with tab_history:
        if not can_view_history:
            st.error("⛔ No tienes permiso para ver el historial de ventas.")
        else:
            if 'sales_history_data' not in st.session_state:
                st.session_state.sales_history_data = ventas_hook.get_all_sales_info(sesion_id=sesion_id,
                                                                                     usuario_id=usuario_id)

            df_ventas = pd.DataFrame(st.session_state.sales_history_data)
            if not df_ventas.empty:
                _display_sales_history_table(df_ventas)
            else:
                st.info("Aún no se han registrado ventas.")
