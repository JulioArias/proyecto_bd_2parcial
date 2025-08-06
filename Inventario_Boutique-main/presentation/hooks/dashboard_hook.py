# hooks/dashboard_hook.py

import psycopg2
from infrastructure.config.config import get_connection  # Asumo que tu config.py tiene get_connection
from presentation.hooks.bitacora_hook import bitacora_hook  # Importamos el hook de bitácora


class DashboardHook:
    """
    Hook para centralizar toda la lógica y auditoría de la obtención de datos
    para el Dashboard. Se adapta dinámicamente al perfil del usuario.
    """

    def _execute_query(self, query, params=None, fetch="all"):
        """Método auxiliar para ejecutar consultas con manejo de errores"""
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute(query, params)
                if fetch == "one":
                    return cur.fetchone()
                elif fetch == "all":
                    return cur.fetchall()
                # No se necesita commit para sentencias SELECT
        except psycopg2.Error as e:
            print(f"Error de base de datos en DashboardHook: {e}")
            return None if fetch != "all" else []
        finally:
            if conn:
                conn.close()

    # --- NUEVO MÉTODO PÚBLICO ORQUESTADOR ---
    def get_dashboard_data(self, perfil_usuario: dict) -> dict:
        """
        Método principal que registra la acción en la bitácora y luego
        recopila todos los datos necesarios para el dashboard.
        """
        # 1. Auditoría: Registramos la consulta de datos del dashboard.
        vista_generada = "Vendedor" if 'Vendedor' in perfil_usuario.get('roles',
                                                                        []) and 'Super Administrador' not in perfil_usuario.get(
            'roles', []) and 'Administrador' not in perfil_usuario.get('roles', []) else "Admin/Global"

        bitacora_hook.registrar_evento(
            sesion_id=perfil_usuario.get('sesion_id'),
            usuario_id=perfil_usuario.get('id'),
            accion='VIEW',  # Usamos 'VIEW' para consultas de datos
            modulo='dashboard',
            descripcion=f"Consultó los datos del dashboard. Vista generada: {vista_generada}."
        )

        # 2. Recopilación de datos llamando a los métodos internos
        kpis = self._get_main_kpis(perfil_usuario)
        sales_data = self._get_sales_last_30_days(perfil_usuario)
        top_products = self._get_top_selling_products()
        latest_activities = self._get_latest_activities() if 'ver_bitacora' in perfil_usuario.get('permisos',
                                                                                                  []) or 'Super Administrador' in perfil_usuario.get(
            'roles', []) else []

        # 3. Devolvemos todo en un solo diccionario
        return {
            "kpis": kpis,
            "sales_data": sales_data,
            "top_products": top_products,
            "latest_activities": latest_activities
        }

    # --- Los métodos de obtención de datos ahora son "privados" ---
    def _get_main_kpis(self, perfil_usuario: dict) -> dict:
        """Obtiene los KPIs principales según el perfil del usuario"""
        usuario_id = perfil_usuario.get('id')
        roles = perfil_usuario.get('roles', [])

        # Vista específica para vendedores
        if 'Vendedor' in roles and 'Super Administrador' not in roles and 'Administrador' not in roles:
            query_kpis_vendedor = """
                SELECT 
                    COALESCE(SUM(CASE WHEN DATE(v.fecha) = CURRENT_DATE THEN v.total ELSE 0 END), 0) as ventas_hoy,
                    COALESCE(SUM(CASE WHEN v.fecha >= CURRENT_DATE - INTERVAL '30 days' THEN v.total ELSE 0 END), 0) as ventas_30_dias,
                    COALESCE(COUNT(DISTINCT pv.id) FILTER (WHERE pv.stock_actual <= pv.stock_minimo), 0) as productos_bajo_stock,
                    COALESCE(COUNT(DISTINCT pv.id) FILTER (WHERE pv.activo = true), 0) as total_variantes_activas
                FROM ventas v
                LEFT JOIN producto_variantes pv ON true
                WHERE v.usuario_id = %s
            """
            result = self._execute_query(query_kpis_vendedor, (usuario_id,), fetch="one")
            if result:
                return {
                    "rol_vista": "Vendedor",
                    "ventas_hoy": float(result[0]) if result[0] else 0,
                    "ventas_30_dias": float(result[1]) if result[1] else 0,
                    "productos_bajo_stock": result[2] if result[2] else 0,
                    "total_variantes_activas": result[3] if result[3] else 0
                }

        # Vista global para administradores
        query_kpis_global = """
            SELECT 
                COALESCE(SUM(CASE WHEN DATE(v.fecha) = CURRENT_DATE THEN v.total ELSE 0 END), 0) as ventas_hoy,
                COALESCE(COUNT(DISTINCT c.id), 0) as total_clientes,
                COALESCE(COUNT(DISTINCT pv.id) FILTER (WHERE pv.stock_actual <= pv.stock_minimo), 0) as productos_bajo_stock,
                COALESCE(COUNT(DISTINCT pv.id) FILTER (WHERE pv.activo = true), 0) as total_variantes_activas
            FROM ventas v
            FULL OUTER JOIN clientes c ON true
            FULL OUTER JOIN producto_variantes pv ON true
        """
        result = self._execute_query(query_kpis_global, fetch="one")
        if result:
            return {
                "rol_vista": "Admin",
                "ventas_hoy": float(result[0]) if result[0] else 0,
                "total_clientes": result[1] if result[1] else 0,
                "productos_bajo_stock": result[2] if result[2] else 0,
                "total_variantes_activas": result[3] if result[3] else 0
            }

        return {"rol_vista": "Admin"}

    def _get_sales_last_30_days(self, perfil_usuario: dict) -> list:
        """Obtiene las ventas de los últimos 30 días"""
        usuario_id = perfil_usuario.get('id')
        roles = perfil_usuario.get('roles', [])

        # Query base para ventas por día
        query = """
            SELECT 
                DATE(fecha) as dia,
                COALESCE(SUM(total), 0) as total_ventas
            FROM ventas
            WHERE fecha >= CURRENT_DATE - INTERVAL '30 days'
        """

        params = None
        # Si es vendedor (no admin), filtrar por usuario
        if 'Vendedor' in roles and 'Super Administrador' not in roles and 'Administrador' not in roles:
            query += " AND usuario_id = %s"
            params = (usuario_id,)

        query += " GROUP BY DATE(fecha) ORDER BY DATE(fecha) ASC"

        result = self._execute_query(query, params)
        return [{"dia": str(row[0]), "total_ventas": float(row[1])} for row in result] if result else []

    def _get_top_selling_products(self, limit=5) -> list:
        """Obtiene los productos más vendidos"""
        query = """
            SELECT 
                pb.nombre as producto,
                pv.talla,
                pv.color,
                COALESCE(SUM(vd.cantidad), 0) as cantidad_total_vendida
            FROM venta_detalle vd
            JOIN producto_variantes pv ON vd.variante_id = pv.id
            JOIN productos_base pb ON pv.producto_base_id = pb.id
            JOIN ventas v ON vd.venta_id = v.id
            WHERE v.fecha >= CURRENT_DATE - INTERVAL '30 days'
            GROUP BY pb.nombre, pv.talla, pv.color
            ORDER BY cantidad_total_vendida DESC
            LIMIT %s
        """
        result = self._execute_query(query, (limit,))
        return [
            {
                "producto": row[0],
                "talla": row[1],
                "color": row[2],
                "cantidad_total_vendida": row[3]
            } for row in result
        ] if result else []

    def _get_latest_activities(self, limit=5) -> list:
        """Obtiene las últimas actividades de la bitácora"""
        query = """
            SELECT 
                ba.fecha,
                ba.accion,
                u.nombre_completo as usuario,
                ba.descripcion
            FROM bitacora_acciones ba
            LEFT JOIN usuarios u ON ba.usuario_id = u.id
            ORDER BY ba.fecha DESC
            LIMIT %s
        """
        result = self._execute_query(query, (limit,))
        return [
            {
                "fecha": row[0].isoformat() if row[0] else None,
                "accion": row[1],
                "usuario": row[2] if row[2] else "Usuario desconocido",
                "descripcion": row[3]
            } for row in result
        ] if result else []


# Instanciamos la clase para que pueda ser importada y usada directamente.
dashboard_hook = DashboardHook()