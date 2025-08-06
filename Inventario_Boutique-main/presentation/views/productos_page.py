# views/productos_page.py

import streamlit as st
import pandas as pd
from presentation.hooks.productos_hook import productos_hook
from presentation.hooks.access_control_hook import access_control_hook
from presentation.hooks.marcas_hook import marcas_hook
from presentation.hooks.categorias_hook import categorias_hook
from presentation.hooks.proveedores_hook import proveedores_hook


def _display_interactive_table(df: pd.DataFrame, key_prefix: str, column_map: dict, display_columns: list):
    """Función reutilizable para mostrar tablas interactivas."""
    search_term = st.text_input("Buscar...", key=f"search_{key_prefix}")
    if search_term:
        text_cols = df.select_dtypes(include=['object']).columns
        df = df[df[text_cols].apply(lambda row: row.astype(str).str.contains(search_term, case=False).any(), axis=1)]

    if df.empty:
        st.info("No se encontraron registros que coincidan con la búsqueda.")
        return df

    items_per_page = st.selectbox("Items por página", [5, 10, 25], key=f"items_{key_prefix}", index=1)
    total_items = len(df)
    total_pages = max(1, (total_items - 1) // items_per_page + 1)

    current_page = st.number_input("Página", min_value=1, max_value=total_pages, value=1, step=1,
                                   key=f"page_{key_prefix}")
    start_index = (current_page - 1) * items_per_page
    end_index = start_index + items_per_page

    df_display = df.copy().rename(columns=column_map)
    st.write(f"Mostrando {start_index + 1}-{min(end_index, total_items)} de {total_items} registros.")

    existing_cols = [col for col in display_columns if col in df_display.columns]
    st.dataframe(df_display.iloc[start_index:end_index][existing_cols], use_container_width=True, hide_index=True)
    return df


def mostrar_productos_page():
    st.title("📦 Gestión de Productos y Variantes")
    perfil = st.session_state.get('perfil_usuario', {})
    usuario_id = perfil.get('id')
    sesion_id = perfil.get('sesion_id')

    # --- Permisos ---
    perms = {
        "view": access_control_hook.user_has_permission(usuario_id, 'ver_productos'),
        "create_base": access_control_hook.user_has_permission(usuario_id, 'crear_producto'),
        "edit_base": access_control_hook.user_has_permission(usuario_id, 'editar_producto'),
        "create_variant": access_control_hook.user_has_permission(usuario_id, 'crear_variante'),
        "edit_variant": access_control_hook.user_has_permission(usuario_id, 'editar_variante'),
        "adjust_stock": access_control_hook.user_has_permission(usuario_id, 'ajustar_stock'),
    }

    if not perms["view"]:
        st.error("⛔ No tienes permiso para ver esta sección.")
        return

    # --- Carga de datos de soporte (marcas, categorías, etc.) ---
    if 'support_data' not in st.session_state:
        # FIX: Pasar los parámetros de sesión a TODAS las llamadas de carga de datos.
        st.session_state.support_data = {
            "marcas": marcas_hook.get_all(sesion_id=sesion_id, usuario_id=usuario_id, solo_activas=True),
            "categorias": categorias_hook.get_all(sesion_id=sesion_id, usuario_id=usuario_id, solo_activas=True),
            "proveedores": proveedores_hook.get_all(sesion_id=sesion_id, usuario_id=usuario_id, solo_activos=True)
        }
    support_data = st.session_state.support_data

    # --- Pestañas principales ---
    tab_variantes, tab_productos_base, tab_ajuste_stock = st.tabs(
        ["Listado de Variantes", "Gestión de Productos Base", "Ajuste de Inventario"])

    # --- Pestaña 1: Listado de Todas las Variantes ---
    with tab_variantes:
        st.header("Catálogo Completo de Variantes")
        if 'variantes_data' not in st.session_state:
            st.session_state.variantes_data = productos_hook.get_all_variants_full_info(sesion_id, usuario_id)

        df_variantes = pd.DataFrame(st.session_state.variantes_data)
        if not df_variantes.empty:
            column_map = {'variante_id': 'ID', 'sku': 'SKU', 'nombre': 'Producto', 'marca': 'Marca',
                          'categoria': 'Categoría', 'talla': 'Talla', 'color': 'Color', 'precio_venta': 'Precio Venta',
                          'stock_actual': 'Stock', 'estado_stock': 'Estado Stock'}
            display_cols = ['ID', 'SKU', 'Producto', 'Marca', 'Talla', 'Color', 'Precio Venta', 'Stock', 'Estado Stock']
            _display_interactive_table(df_variantes, "variantes", column_map, display_cols)
        else:
            st.info("No hay variantes de productos registradas.")

    # --- Pestaña 2: Gestión de Productos Base ---
    with tab_productos_base:
        st.header("Productos Base (Agrupadores de Variantes)")
        if 'productos_base_data' not in st.session_state:
            st.session_state.productos_base_data = productos_hook.get_all_base_products(sesion_id, usuario_id)
        df_base = pd.DataFrame(st.session_state.productos_base_data)

        st.subheader("Formulario de Producto Base")
        with st.form("form_producto_base"):
            nombre = st.text_input("Nombre del Producto*")
            codigo = st.text_input("Código del Producto*")
            descripcion = st.text_area("Descripción")

            col1, col2, col3 = st.columns(3)
            with col1:
                marca_id = st.selectbox("Marca", options=[None] + support_data['marcas'],
                                        format_func=lambda m: m['nombre'] if m else "Seleccionar...")
            with col2:
                categoria_id = st.selectbox("Categoría", options=[None] + support_data['categorias'],
                                            format_func=lambda c: c['nombre'] if c else "Seleccionar...")
            with col3:
                proveedor_id = st.selectbox("Proveedor", options=[None] + support_data['proveedores'],
                                            format_func=lambda p: p['nombre'] if p else "Seleccionar...")

            submitted = st.form_submit_button("Crear Nuevo Producto Base", disabled=not perms['create_base'])
            if submitted:
                datos = {'nombre': nombre, 'codigo': codigo, 'descripcion': descripcion,
                         'marca_id': marca_id['id'] if marca_id else None,
                         'categoria_id': categoria_id['id'] if categoria_id else None,
                         'proveedor_id': proveedor_id['id'] if proveedor_id else None}
                success, msg = productos_hook.create_base_product(datos, sesion_id, usuario_id)
                if success:
                    st.success(msg)
                    if 'productos_base_data' in st.session_state: del st.session_state.productos_base_data
                    st.rerun()
                else:
                    st.error(msg)

        st.subheader("Añadir Variante a Producto Base Existente")
        if not df_base.empty and perms['create_variant']:
            base_options = {f"ID: {r['id']} - {r['nombre']}": r['id'] for i, r in df_base.iterrows()}
            selected_base_option = st.selectbox("Selecciona un Producto Base", options=base_options.keys())
            selected_base_id = base_options.get(selected_base_option)

            with st.form("form_variante"):
                sku = st.text_input("SKU de la Variante*")
                talla = st.text_input("Talla")
                color = st.text_input("Color")
                col_p1, col_p2 = st.columns(2)
                with col_p1:
                    precio_compra = st.number_input("Precio de Compra", min_value=0.0, format="%.2f")
                with col_p2:
                    precio_venta = st.number_input("Precio de Venta*", min_value=0.01, format="%.2f")
                stock_actual = st.number_input("Stock Inicial*", min_value=0, step=1)

                submitted_variant = st.form_submit_button("Crear Nueva Variante")
                if submitted_variant:
                    datos = {'producto_base_id': selected_base_id, 'sku': sku, 'talla': talla, 'color': color,
                             'precio_compra': precio_compra, 'precio_venta': precio_venta, 'stock_actual': stock_actual}
                    success, msg = productos_hook.create_variant(datos, sesion_id, usuario_id)
                    if success:
                        st.success(msg)
                        if 'variantes_data' in st.session_state: del st.session_state.variantes_data
                        st.rerun()
                    else:
                        st.error(msg)
        elif not perms['create_variant']:
            st.warning("No tienes permiso para crear variantes.")

    # --- Pestaña 3: Ajuste de Stock Manual ---
    with tab_ajuste_stock:
        st.header("Ajuste Manual de Inventario")
        if perms['adjust_stock']:
            if 'variantes_data' not in st.session_state:
                st.session_state.variantes_data = productos_hook.get_all_variants_full_info(sesion_id, usuario_id)
            df_variantes_ajuste = pd.DataFrame(st.session_state.variantes_data)

            if not df_variantes_ajuste.empty:
                variant_options = {
                    f"SKU: {r['sku']} - {r['nombre']} ({r['color']}, {r['talla']}) | Stock: {r['stock_actual']}": r[
                        'variante_id'] for i, r in df_variantes_ajuste.iterrows()}
                selected_variant_option = st.selectbox("Selecciona una Variante para ajustar stock",
                                                       options=variant_options.keys())
                selected_variant_id = variant_options.get(selected_variant_option)

                with st.form("form_ajuste_stock"):
                    nuevo_stock = st.number_input("Nuevo Stock Total*", min_value=0, step=1)
                    observaciones = st.text_area("Motivo del ajuste* (Ej: Conteo físico, merma, etc.)")

                    submitted_ajuste = st.form_submit_button("Realizar Ajuste de Stock")
                    if submitted_ajuste and observaciones:
                        success, msg = productos_hook.ajustar_stock_manual(selected_variant_id, nuevo_stock,
                                                                           observaciones, sesion_id,
                                                                           usuario_id)
                        if success:
                            st.success(msg)
                            if 'variantes_data' in st.session_state: del st.session_state.variantes_data
                            st.rerun()
                        else:
                            st.error(msg)
                    elif submitted_ajuste and not observaciones:
                        st.warning("El motivo del ajuste es obligatorio.")
            else:
                st.info("No hay variantes para ajustar.")
        else:
            st.error("⛔ No tienes permiso para realizar ajustes de stock.")
