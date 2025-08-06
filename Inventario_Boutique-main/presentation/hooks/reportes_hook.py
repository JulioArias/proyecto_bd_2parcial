# hooks/reportes_hook.py

import psycopg2
from infrastructure.config.config import get_connection
from typing import List, Dict, Optional
from presentation.hooks.bitacora_hook import bitacora_hook

class ReportesHook:
    """
    Encapsula toda la lógica de negocio para la generación de reportes,
    con auditoría integrada para cada consulta.
    """

    def _execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict]:
        """Método auxiliar para ejecutar consultas de forma segura."""
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute(query, params)
                if cur.description:
                    columns = [desc[0] for desc in cur.description]
                    return [dict(zip(columns, row)) for row in cur.fetchall()]
                return []
        except psycopg2.Error as e:
            print(f"Error de base de datos en ReportesHook: {e}")
            return []
        finally:
            if conn:
                conn.close()

    def get_sales_report_by_period(self, fecha_inicio, fecha_fin, sesion_id: int, usuario_id: int, filter_usuario_id: Optional[int] = None) -> List[Dict]:
        """
        Obtiene un reporte de ventas y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion=f"Generó reporte de ventas del {fecha_inicio} al {fecha_fin}.", modulo='reportes'
        )
        query = "SELECT * FROM boutique.reporte_ventas_periodo(%s, %s, %s);"
        return self._execute_query(query, (fecha_inicio, fecha_fin, filter_usuario_id))

    def get_inventory_summary(self, sesion_id: int, usuario_id: int) -> List[Dict]:
        """
        Obtiene un resumen del inventario y registra el evento.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Generó reporte de resumen de inventario.", modulo='reportes'
        )
        query = "SELECT * FROM boutique.vista_resumen_inventario;"
        return self._execute_query(query)

    def get_low_stock_products(self, sesion_id: int, usuario_id: int) -> List[Dict]:
        """
        Obtiene los productos con bajo stock y registra el evento.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Generó reporte de productos con bajo stock.", modulo='reportes'
        )
        query = "SELECT * FROM boutique.obtener_productos_stock_bajo();"
        return self._execute_query(query)

    def get_top_selling_products_report(self, sesion_id: int, usuario_id: int, limit: int = 20) -> List[Dict]:
        """
        Obtiene un reporte de los productos más vendidos y registra el evento.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion=f"Generó reporte de los {limit} productos más vendidos.", modulo='reportes'
        )
        query = "SELECT * FROM boutique.vista_top_productos WHERE cantidad_total_vendida > 0 LIMIT %s;"
        return self._execute_query(query, (limit,))

    def get_all_users_for_filter(self) -> List[Dict]:
        """
        Obtiene una lista simple de usuarios para usar en filtros de reportes.
        No se audita ya que es una función de soporte para la UI.
        """
        query = "SELECT id, nombre_completo FROM boutique.usuarios WHERE activo = TRUE ORDER BY nombre_completo;"
        return self._execute_query(query)

# Instancia única para ser importada en la aplicación
reportes_hook = ReportesHook()
