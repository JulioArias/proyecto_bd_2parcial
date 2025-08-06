# hooks/ventas_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook
import uuid
from decimal import Decimal

class VentasHook:
    """
    Encapsula toda la lógica de negocio para la gestión de ventas y sus detalles.
    """

    def get_all_sales_info(self, sesion_id: int, usuario_id: int, limit: int = 50) -> list:
        """
        Obtiene una lista de las últimas ventas y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó el historial de ventas.", modulo='ventas'
        )
        sql = "SELECT * FROM boutique.vista_ventas_detalle ORDER BY fecha DESC LIMIT %s;"

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, (limit,))
                ventas = cursor.fetchall()
                if ventas:
                    return [dict(zip([desc[0] for desc in cursor.description], v)) for v in ventas]
                return []
        finally:
            if conn: conn.close()

    def get_products_for_sale(self, sesion_id: int, usuario_id: int) -> list:
        """
        Obtiene productos para la venta y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de productos disponibles para la venta.", modulo='ventas'
        )
        sql = """
            SELECT variante_id, sku, nombre, talla, color, precio_venta, stock_actual
            FROM boutique.vista_productos_completa
            WHERE stock_actual > 0 AND activo = TRUE
            ORDER BY nombre, color, talla;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                productos = cursor.fetchall()
                if productos:
                    return [dict(zip([desc[0] for desc in cursor.description], p)) for p in productos]
                return []
        finally:
            if conn: conn.close()

    def get_clients_for_sale(self, sesion_id: int, usuario_id: int) -> list:
        """
        Obtiene clientes activos y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de clientes para la venta.", modulo='ventas'
        )
        sql = "SELECT id, nombre_completo, cedula FROM boutique.clientes WHERE activo = TRUE ORDER BY nombre_completo;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                clientes = cursor.fetchall()
                if clientes:
                    return [dict(zip([desc[0] for desc in cursor.description], c)) for c in clientes]
                return []
        finally:
            if conn: conn.close()

    def create_new_sale(self, venta_data: dict, items: list, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Crea una nueva venta completa, auditada correctamente por el trigger de la BD.
        """
        if not items:
            return False, "No se puede registrar una venta sin productos."

        subtotal_calculado = Decimal(sum(item['subtotal'] for item in items))
        tasa_impuesto = Decimal('0.12')
        descuento = Decimal(str(venta_data.get('descuento', 0)))
        impuestos_calculado = subtotal_calculado * tasa_impuesto
        total_calculado = subtotal_calculado + impuestos_calculado - descuento
        numero_venta = f"VEN-{uuid.uuid4().hex[:8].upper()}"

        sql_venta = """
            INSERT INTO boutique.ventas 
            (numero_venta, usuario_id, cliente_id, subtotal, descuento, impuestos, total, metodo_pago, observaciones, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        sql_detalle = """
            INSERT INTO boutique.venta_detalle (venta_id, variante_id, cantidad, precio_unitario, descuento, subtotal)
            VALUES (%s, %s, %s, %s, %s, %s);
        """

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql_venta, (
                    numero_venta, usuario_id, venta_data.get('cliente_id'),
                    subtotal_calculado, descuento, impuestos_calculado, total_calculado,
                    venta_data.get('metodo_pago', 'EFECTIVO'),
                    venta_data.get('observaciones'), venta_data.get('estado', 'COMPLETADA')
                ))
                venta_id = cursor.fetchone()[0]

                for item in items:
                    cursor.execute(sql_detalle, (
                        venta_id, item['variante_id'], item['cantidad'],
                        Decimal(str(item['precio_unitario'])), Decimal(str(item.get('descuento_item', 0))),
                        Decimal(str(item['subtotal']))
                    ))

            return True, f"Venta {numero_venta} registrada exitosamente."
        except Exception as e:
            return False, f"Error al registrar la venta: {e}"

ventas_hook = VentasHook()
