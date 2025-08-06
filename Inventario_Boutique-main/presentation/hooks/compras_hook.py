# hooks/compras_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook
import uuid


class ComprasHook:
    """
    Encapsula toda la lógica de negocio para la gestión de compras a proveedores.
    """

    def get_all_purchase_info(self, sesion_id: int, usuario_id: int, limit: int = 50) -> list:
        """
        Obtiene una lista de las últimas compras y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó el historial de compras.", modulo='compras'
        )

        sql = """
            SELECT c.id AS compra_id, c.numero_compra, c.fecha_compra, p.nombre AS proveedor,
                   u.nombre_usuario AS usuario_registra, c.total AS total_compra, c.estado
            FROM boutique.compras c
            JOIN boutique.proveedores p ON c.proveedor_id = p.id
            JOIN boutique.usuarios u ON c.usuario_id = u.id
            ORDER BY c.fecha_compra DESC LIMIT %s;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, (limit,))
                compras = cursor.fetchall()
                return [dict(zip([desc[0] for desc in cursor.description], comp)) for comp in
                        compras] if compras else []
        finally:
            if conn: conn.close()

    def get_products_for_purchase(self, sesion_id: int, usuario_id: int) -> list:
        """
        Obtiene la lista de productos para una compra y registra el evento.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de productos para una nueva compra.", modulo='compras'
        )

        sql = """
            SELECT variante_id, sku, nombre, talla, color, precio_compra 
            FROM boutique.vista_productos_completa 
            WHERE activo = TRUE 
            ORDER BY nombre, color, talla;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                productos = cursor.fetchall()
                return [dict(zip([desc[0] for desc in cursor.description], p)) for p in productos] if productos else []
        finally:
            if conn: conn.close()

    def create_new_purchase(self, compra_data: dict, items: list, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Crea una nueva orden de compra, garantizando un registro de auditoría explícito.
        """
        if not items:
            return False, "No se puede registrar una compra sin productos."
        if not compra_data.get('proveedor_id'):
            return False, "Debe seleccionar un proveedor."

        # --- AUDITORÍA EXPLÍCITA ---
        # Registramos el INTENTO de la acción antes de ejecutarla.
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='INSERT',
            descripcion=f"Intento de registrar nueva compra para proveedor ID: {compra_data.get('proveedor_id')} con {len(items)} items.",
            modulo='compras'
        )

        subtotal = sum(item['subtotal'] for item in items)
        impuestos = subtotal * 0.12
        total = subtotal + impuestos
        numero_compra = f"COM-{uuid.uuid4().hex[:8].upper()}"

        sql_compra = """
            INSERT INTO boutique.compras 
            (numero_compra, proveedor_id, usuario_id, subtotal, impuestos, total, numero_factura_proveedor, observaciones, estado) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'PENDIENTE') 
            RETURNING id;
        """
        sql_detalle = """
            INSERT INTO boutique.compra_detalle 
            (compra_id, variante_id, cantidad, precio_unitario, subtotal) 
            VALUES (%s, %s, %s, %s, %s);
        """

        try:
            # FIX: El context manager de bitacora_hook devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                # Insertar la compra principal
                cursor.execute(sql_compra, (
                    numero_compra,
                    compra_data['proveedor_id'],
                    usuario_id,
                    subtotal,
                    impuestos,
                    total,
                    compra_data.get('numero_factura'),
                    compra_data.get('observaciones')
                ))
                compra_id = cursor.fetchone()[0]

                # Insertar los detalles de la compra
                for item in items:
                    cursor.execute(sql_detalle, (
                        compra_id,
                        item['variante_id'],
                        item['cantidad'],
                        item['precio_unitario'],
                        item['subtotal']
                    ))

            # Registrar éxito en auditoría
            bitacora_hook.registrar_evento(
                sesion_id=sesion_id, usuario_id=usuario_id, accion='INSERT',
                descripcion=f"Compra {numero_compra} registrada exitosamente con ID: {compra_id}",
                modulo='compras'
            )

            return True, f"Orden de Compra {numero_compra} registrada exitosamente."

        except Exception as e:
            # Registrar error en auditoría
            bitacora_hook.registrar_evento(
                sesion_id=sesion_id, usuario_id=usuario_id, accion='ERROR',
                descripcion=f"Error al registrar compra: {str(e)}",
                modulo='compras'
            )
            return False, f"Error al registrar la compra: {e}"

    def mark_purchase_as_received(self, compra_id: int, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Cambia el estado de una compra a 'RECIBIDA', con auditoría explícita.
        """
        # --- AUDITORÍA EXPLÍCITA ---
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='UPDATE',
            descripcion=f"Intento de marcar compra ID {compra_id} como RECIBIDA.",
            modulo='compras'
        )

        sql = """
            UPDATE boutique.compras 
            SET estado = 'RECIBIDA' 
            WHERE id = %s AND estado = 'PENDIENTE';
        """

        try:
            # FIX: El context manager devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (compra_id,))
                if cursor.rowcount == 0:
                    bitacora_hook.registrar_evento(
                        sesion_id=sesion_id, usuario_id=usuario_id, accion='ERROR',
                        descripcion=f"No se pudo marcar compra ID {compra_id} como recibida (no existe o ya fue procesada)",
                        modulo='compras'
                    )
                    return False, "La compra no se pudo marcar como recibida (posiblemente ya fue procesada o no existe)."

            # Registrar éxito en auditoría
            bitacora_hook.registrar_evento(
                sesion_id=sesion_id, usuario_id=usuario_id, accion='UPDATE',
                descripcion=f"Compra ID {compra_id} marcada como RECIBIDA exitosamente",
                modulo='compras'
            )

            return True, f"Compra #{compra_id} marcada como recibida. El stock ha sido actualizado."

        except Exception as e:
            # Registrar error en auditoría
            bitacora_hook.registrar_evento(
                sesion_id=sesion_id, usuario_id=usuario_id, accion='ERROR',
                descripcion=f"Error al marcar compra ID {compra_id} como recibida: {str(e)}",
                modulo='compras'
            )
            return False, f"Error al actualizar estado de la compra: {e}"


compras_hook = ComprasHook()