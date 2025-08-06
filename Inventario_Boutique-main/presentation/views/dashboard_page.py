# views/dashboard_page.py

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from presentation.hooks.dashboard_hook import dashboard_hook


def mostrar_dashboard_page():
    """
    Renderiza la página del Dashboard. La información y la auditoría
    son gestionadas completamente por el DashboardHook.
    """
    st.title("📊 Dashboard Principal")

    # --- Obtenemos el perfil del usuario ---
    perfil = st.session_state.get('perfil_usuario', {})

    st.markdown(f"Bienvenido de vuelta, **{perfil.get('nombre_completo', 'Usuario')}**.")
    st.markdown("---")

    # --- Carga de datos centralizada y auditada ---
    # Una sola llamada al hook que devuelve todos los datos necesarios.
    # Usamos st.session_state para cachear los datos y no volver a pedirlos
    # si el usuario navega y regresa en la misma sesión.
    if 'dashboard_data' not in st.session_state:
        st.session_state.dashboard_data = dashboard_hook.get_dashboard_data(perfil)

    dashboard_data = st.session_state.dashboard_data

    # Extraemos los datos del diccionario para mayor claridad
    kpis = dashboard_data.get("kpis", {})
    sales_data = dashboard_data.get("sales_data", [])
    top_products_data = dashboard_data.get("top_products", [])
    latest_activities = dashboard_data.get("latest_activities", [])

    # --- Renderizado de KPIs adaptativo ---
    st.subheader("Resumen General")
    cols = st.columns(4)

    if kpis.get("rol_vista") == "Vendedor":
        # KPIs específicos para el Vendedor
        cols[0].metric("Mis Ventas de Hoy", f"S/. {kpis.get('ventas_hoy', 0):.2f}")
        cols[1].metric("Mis Ventas (Últimos 30 días)", f"S/. {kpis.get('ventas_30_dias', 0):.2f}")
        cols[2].metric("Productos con Bajo Stock", kpis.get('productos_bajo_stock', 0),
                       help="Nivel de stock bajo en todo el inventario. ¡Informa a tu supervisor!",
                       delta_color="inverse" if kpis.get('productos_bajo_stock', 0) > 0 else "off")
        cols[3].metric("Total de Productos Activos", kpis.get('total_variantes_activas', 0),
                       help="Total de variantes de productos disponibles para la venta en la tienda.")
    else:
        # KPIs globales para Administradores y otros roles
        cols[0].metric("Ventas Totales de Hoy", f"S/. {kpis.get('ventas_hoy', 0):.2f}")
        cols[1].metric("Clientes Activos", kpis.get('total_clientes', 0))
        cols[2].metric("Productos con Bajo Stock", kpis.get('productos_bajo_stock', 0),
                       delta_color="inverse" if kpis.get('productos_bajo_stock', 0) > 0 else "off")
        cols[3].metric("Total de Productos Activos", kpis.get('total_variantes_activas', 0))

    st.markdown("---")

    # --- Gráficos Principales ---
    col1, col2 = st.columns([2, 1], gap="large")

    with col1:
        # El título del gráfico de ventas se adapta según el rol del usuario
        titulo_grafico_ventas = "Mis Ventas" if kpis.get("rol_vista") == "Vendedor" else "Ventas Globales"
        st.subheader(f"📈 {titulo_grafico_ventas} (Últimos 30 Días)")

        if sales_data:
            df_sales = pd.DataFrame(sales_data).set_index('dia')
            st.line_chart(df_sales['total_ventas'])
        else:
            st.info("No hay suficientes datos de ventas para mostrar el gráfico.")

    with col2:
        st.subheader("🏆 Top 5 Productos Vendidos (Global)")
        if top_products_data:
            df_top = pd.DataFrame(top_products_data)
            # Creamos una etiqueta más descriptiva para el gráfico para mejor legibilidad
            df_top['etiqueta'] = df_top.apply(lambda row: f"{row['producto']} ({row['talla']}, {row['color']})", axis=1)
            df_top = df_top.set_index('etiqueta')
            st.bar_chart(df_top['cantidad_total_vendida'])
        else:
            st.info("No se han registrado ventas para mostrar el top de productos.")

    # --- Sección de Actividad Reciente con Paginación y Filtros ---
    if latest_activities:
        st.markdown("---")
        st.subheader("📜 Actividad Reciente en el Sistema")

        # Crear DataFrame con los datos de actividad
        df_activity = pd.DataFrame(latest_activities)
        df_activity['fecha'] = pd.to_datetime(df_activity['fecha'])

        # --- Controles de Filtros ---
        st.markdown("**Filtros y Controles:**")
        filter_col1, filter_col2, filter_col3, filter_col4 = st.columns([2, 2, 2, 1])

        with filter_col1:
            # Filtro por usuario
            usuarios_unicos = ['Todos'] + sorted(df_activity['usuario'].dropna().unique().tolist())
            filtro_usuario = st.selectbox(
                "👤 Filtrar por Usuario:",
                usuarios_unicos,
                key="dashboard_filter_usuario"
            )

        with filter_col2:
            # Filtro por acción
            acciones_unicas = ['Todas'] + sorted(df_activity['accion'].dropna().unique().tolist())
            filtro_accion = st.selectbox(
                "🔧 Filtrar por Acción:",
                acciones_unicas,
                key="dashboard_filter_accion"
            )

        with filter_col3:
            # Filtro por fecha
            fecha_desde = st.date_input(
                "📅 Desde:",
                value=datetime.now().date() - timedelta(days=7),
                key="dashboard_filter_fecha_desde"
            )

        with filter_col4:
            # Botón para limpiar filtros
            if st.button("🔄 Limpiar", key="dashboard_clear_filters"):
                st.session_state.dashboard_filter_usuario = 'Todos'
                st.session_state.dashboard_filter_accion = 'Todas'
                st.session_state.dashboard_filter_fecha_desde = datetime.now().date() - timedelta(days=7)
                st.rerun()

        # --- Aplicar Filtros ---
        df_filtrado = df_activity.copy()

        # Filtro por usuario
        if filtro_usuario != 'Todos':
            df_filtrado = df_filtrado[df_filtrado['usuario'] == filtro_usuario]

        # Filtro por acción
        if filtro_accion != 'Todas':
            df_filtrado = df_filtrado[df_filtrado['accion'] == filtro_accion]

        # Filtro por fecha
        df_filtrado = df_filtrado[df_filtrado['fecha'].dt.date >= fecha_desde]

        # --- Información de resultados ---
        total_registros = len(df_filtrado)
        st.markdown(f"**Registros encontrados:** {total_registros}")

        if total_registros > 0:
            # --- Configuración de Paginación ---
            registros_por_pagina = 10
            total_paginas = (total_registros - 1) // registros_por_pagina + 1

            # Control de paginación
            pagination_col1, pagination_col2, pagination_col3 = st.columns([1, 2, 1])

            with pagination_col1:
                if st.button("⬅️ Anterior", disabled=st.session_state.get('dashboard_current_page', 1) <= 1):
                    st.session_state.dashboard_current_page = max(1,
                                                                  st.session_state.get('dashboard_current_page', 1) - 1)
                    st.rerun()

            with pagination_col2:
                # Selector de página
                pagina_actual = st.selectbox(
                    f"Página (de {total_paginas}):",
                    range(1, total_paginas + 1),
                    index=st.session_state.get('dashboard_current_page', 1) - 1,
                    key="dashboard_page_selector"
                )
                st.session_state.dashboard_current_page = pagina_actual

            with pagination_col3:
                if st.button("Siguiente ➡️",
                             disabled=st.session_state.get('dashboard_current_page', 1) >= total_paginas):
                    st.session_state.dashboard_current_page = min(total_paginas,
                                                                  st.session_state.get('dashboard_current_page', 1) + 1)
                    st.rerun()

            # --- Mostrar registros de la página actual ---
            inicio = (pagina_actual - 1) * registros_por_pagina
            fin = inicio + registros_por_pagina
            df_pagina = df_filtrado.iloc[inicio:fin].copy()

            # Formatear la fecha para mostrar
            df_pagina['fecha_formato'] = df_pagina['fecha'].dt.strftime('%Y-%m-%d %H:%M:%S')

            # Preparar DataFrame para mostrar
            df_mostrar = df_pagina[['fecha_formato', 'accion', 'usuario', 'descripcion']].copy()
            df_mostrar.columns = ['📅 Fecha', '🔧 Acción', '👤 Usuario', '📝 Descripción']

            # Mostrar la tabla con estilos
            st.dataframe(
                df_mostrar,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "📅 Fecha": st.column_config.TextColumn(width="medium"),
                    "🔧 Acción": st.column_config.TextColumn(width="small"),
                    "👤 Usuario": st.column_config.TextColumn(width="medium"),
                    "📝 Descripción": st.column_config.TextColumn(width="large")
                }
            )

            # --- Información adicional de paginación ---
            st.markdown(f"*Mostrando registros {inicio + 1} a {min(fin, total_registros)} de {total_registros}*")

            # --- Opciones adicionales ---
            export_col1, export_col2 = st.columns([1, 3])

            with export_col1:
                # Botón para exportar los datos filtrados
                csv = df_filtrado.to_csv(index=False)
                st.download_button(
                    label="📥 Exportar CSV",
                    data=csv,
                    file_name=f"actividad_reciente_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )

            with export_col2:
                # Botón para refrescar datos
                if st.button("🔄 Actualizar Datos", key="dashboard_refresh_data"):
                    # Limpiar cache de datos del dashboard
                    if 'dashboard_data' in st.session_state:
                        del st.session_state.dashboard_data
                    st.rerun()

        else:
            st.info("No se encontraron registros con los filtros aplicados.")

            # Botón para limpiar filtros cuando no hay resultados
            if st.button("🔄 Limpiar Filtros", key="dashboard_clear_all_filters"):
                st.session_state.dashboard_filter_usuario = 'Todos'
                st.session_state.dashboard_filter_accion = 'Todas'
                st.session_state.dashboard_filter_fecha_desde = datetime.now().date() - timedelta(days=7)
                st.rerun()