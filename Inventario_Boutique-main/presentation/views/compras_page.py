# views/compras_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.compras_hook import compras_hook
from presentation.hooks.proveedores_hook import proveedores_hook
from presentation.hooks.access_control_hook import access_control_hook


def mostrar_compras_page():
    st.title("📥 Gestión de Compras (Reabastecimiento)")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    # FIX 1: Obtener el sesion_id del perfil del usuario
    sesion_id = perfil.get('sesion_id')

    # Validar que tenemos los IDs necesarios
    if not usuario_id or not sesion_id:
        st.error("⛔ Error: No se pudo obtener la información de sesión del usuario.")
        return

    # --- Permisos ---
    perms = {
        "view": access_control_hook.user_has_permission(usuario_id, 'ver_compras'),
        "create": access_control_hook.user_has_permission(usuario_id, 'crear_compra'),
        "receive": access_control_hook.user_has_permission(usuario_id, 'recibir_compra'),
    }

    if not perms["view"]:
        st.error("⛔ No tienes permiso para ver esta sección.")
        return

    # --- Inicialización del carrito de compra en session_state ---
    if 'compra_items' not in st.session_state:
        st.session_state.compra_items = []

    # --- Pestañas ---
    tab_nueva_compra, tab_historial = st.tabs(["Nueva Orden de Compra", "Historial de Compras"])

    # --- Pestaña 1: Nueva Orden de Compra ---
    with tab_nueva_compra:
        if not perms["create"]:
            st.error("⛔ No tienes permiso para crear nuevas órdenes de compra.")
        else:
            st.header("Crear Orden de Compra")

            # --- Carga de datos de soporte ---
            if 'purchase_support_data' not in st.session_state:
                st.session_state.purchase_support_data = {
                    "proveedores": proveedores_hook.get_all(solo_activos=True),
                    # FIX 2: Pasar los argumentos requeridos para la auditoría
                    "productos": compras_hook.get_products_for_purchase(sesion_id=sesion_id, usuario_id=usuario_id)
                }
            support_data = st.session_state.purchase_support_data

            # --- Formulario para añadir productos ---
            st.subheader("1. Añadir Productos al Pedido")
            productos_options = {f"{p['sku']} - {p['nombre']} ({p['color']}, {p['talla']})": p for p in
                                 support_data['productos']}
            selected_product_key = st.selectbox("Buscar Producto", options=list(productos_options.keys()))
            selected_product = productos_options.get(selected_product_key)

            col1, col2, col3 = st.columns(3)
            with col1:
                cantidad = st.number_input("Cantidad*", min_value=1, step=1)
            with col2:
                precio_unitario = st.number_input("Precio de Compra Unitario*", min_value=0.0,
                                                  value=float(selected_product.get('precio_compra', 0.0) or 0.0),
                                                  format="%.2f")
            with col3:
                st.write("")
                st.write("")
                if st.button("➕ Añadir al Pedido"):
                    item = {
                        "variante_id": selected_product['variante_id'],
                        "sku": selected_product['sku'],
                        "nombre": selected_product['nombre'],
                        "cantidad": cantidad,
                        "precio_unitario": precio_unitario,
                        "subtotal": cantidad * precio_unitario
                    }
                    st.session_state.compra_items.append(item)
                    st.rerun()

            # --- Carrito de Compra Actual ---
            st.subheader("2. Pedido Actual")
            if st.session_state.compra_items:
                df_items = pd.DataFrame(st.session_state.compra_items)
                st.dataframe(df_items[['sku', 'nombre', 'cantidad', 'precio_unitario', 'subtotal']],
                             use_container_width=True, hide_index=True)

                total_pedido = df_items['subtotal'].sum()
                st.metric("Subtotal del Pedido", f"S/. {total_pedido:.2f}")

                item_to_remove_sku = st.selectbox("Quitar un item del pedido", options=[None] + list(df_items['sku']))
                if st.button("➖ Quitar Item", type="primary"):
                    st.session_state.compra_items = [item for item in st.session_state.compra_items if
                                                     item['sku'] != item_to_remove_sku]
                    st.rerun()
            else:
                st.info("El pedido está vacío. Añade productos para continuar.")

            # --- Formulario final para registrar la compra ---
            st.subheader("3. Registrar Orden de Compra")
            if st.session_state.compra_items:
                with st.form("form_registrar_compra"):
                    proveedor_id = st.selectbox("Proveedor*", options=support_data['proveedores'],
                                                format_func=lambda p: p['nombre'])
                    numero_factura = st.text_input("Número de Factura de Proveedor (Opcional)")
                    observaciones = st.text_area("Observaciones (Opcional)")

                    submitted = st.form_submit_button("Registrar Compra")
                    if submitted:
                        compra_data = {
                            'proveedor_id': proveedor_id['id'],
                            'numero_factura': numero_factura,
                            'observaciones': observaciones
                        }
                        # FIX: Pasar sesion_id y usuario_id correctamente
                        success, msg = compras_hook.create_new_purchase(
                            compra_data,
                            st.session_state.compra_items,
                            sesion_id,
                            usuario_id
                        )
                        if success:
                            st.success(msg)
                            st.session_state.compra_items = []  # Limpiar carrito
                            if 'compras_data' in st.session_state:
                                del st.session_state.compras_data
                            if 'purchase_support_data' in st.session_state:
                                del st.session_state.purchase_support_data  # Forzar recarga de datos
                            st.rerun()
                        else:
                            st.error(msg)

    # --- Pestaña 2: Historial de Compras ---
    with tab_historial:
        st.header("Historial de Órdenes de Compra")
        if 'compras_data' not in st.session_state:
            # FIX 3: Pasar los argumentos requeridos para la auditoría
            st.session_state.compras_data = compras_hook.get_all_purchase_info(sesion_id=sesion_id, usuario_id=usuario_id)

        df_compras = pd.DataFrame(st.session_state.compras_data)

        if not df_compras.empty:
            df_display = df_compras.copy()
            df_display['fecha_compra'] = pd.to_datetime(df_display['fecha_compra']).dt.strftime('%Y-%m-%d %H:%M')
            column_map = {
                'compra_id': 'ID',
                'numero_compra': 'Nº Compra',
                'fecha_compra': 'Fecha',
                'proveedor': 'Proveedor',
                'usuario_registra': 'Usuario',
                'total_compra': 'Total',
                'estado': 'Estado'
            }
            df_display.rename(columns=column_map, inplace=True)
            st.dataframe(df_display, use_container_width=True, hide_index=True)

            st.subheader("Acciones sobre Compras Pendientes")
            compras_pendientes = df_compras[df_compras['estado'] == 'PENDIENTE']
            if not compras_pendientes.empty:
                compra_options = {f"#{row['compra_id']} - {row['numero_compra']} ({row['proveedor']})": row['compra_id']
                                  for i, row in compras_pendientes.iterrows()}
                selected_option = st.selectbox("Selecciona una compra pendiente para marcar como recibida",
                                               options=compra_options.keys())
                selected_id = compra_options.get(selected_option)

                if st.button("✅ Marcar como Recibida", disabled=not perms['receive'] or not selected_id):
                    # FIX: Pasar sesion_id y usuario_id correctamente
                    success, msg = compras_hook.mark_purchase_as_received(selected_id, sesion_id, usuario_id)
                    if success:
                        st.success(msg)
                        del st.session_state.compras_data  # Forzar recarga
                        st.rerun()
                    else:
                        st.error(msg)
            else:
                st.info("No hay compras pendientes de recibir.")
        else:
            st.info("No se han registrado compras.")