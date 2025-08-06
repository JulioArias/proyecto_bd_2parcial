# hooks/proveedores_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class ProveedoresHook:
    """
    Encapsula la lógica de negocio para la gestión de proveedores.
    """

    def get_all(self, sesion_id: int = None, usuario_id: int = None, solo_activos: bool = False) -> list:
        """
        Obtiene una lista de todos los proveedores y registra el evento.

        Args:
            sesion_id (int, optional): ID de la sesión (para registro en bitácora)
            usuario_id (int, optional): ID del usuario (para registro en bitácora)
            solo_activos (bool): Si True, solo retorna proveedores activos
        """
        # Solo registrar en bitácora si se proporcionan los parámetros de sesión
        if sesion_id is not None and usuario_id is not None:
            bitacora_hook.registrar_evento(
                sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
                descripcion="Consultó la lista de proveedores.", modulo='proveedores'
            )

        sql = "SELECT id, codigo, nombre, contacto, telefono, email, direccion, ciudad, pais, activo FROM boutique.proveedores"
        if solo_activos:
            sql += " WHERE activo = TRUE"
        sql += " ORDER BY nombre;"

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                proveedores = cursor.fetchall()
                if proveedores:
                    return [dict(zip([desc[0] for desc in cursor.description], prov)) for prov in proveedores]
                return []
        finally:
            if conn: conn.close()

    def create(self, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Crea un nuevo proveedor, auditado por el trigger de la BD.
        """
        if not datos.get('nombre') or not datos.get('codigo'):
            return False, "El nombre y el código del proveedor son obligatorios."

        sql = """
            INSERT INTO boutique.proveedores (codigo, nombre, contacto, telefono, email, direccion, ciudad, pais)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
        """
        params = (
            datos['codigo'], datos['nombre'], datos.get('contacto'), datos.get('telefono'),
            datos.get('email'), datos.get('direccion'), datos.get('ciudad'), datos.get('pais', 'Ecuador')
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Proveedor '{datos['nombre']}' creado exitosamente."
        except Exception as e:
            if 'proveedores_codigo_key' in str(e):
                return False, "Error: El código del proveedor ya existe."
            if 'proveedores_nombre_key' in str(e):
                return False, "Error: El nombre del proveedor ya existe."
            return False, f"Error al crear el proveedor: {e}"

    def update(self, proveedor_id: int, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Actualiza un proveedor existente, auditado por el trigger de la BD.
        """
        if not datos.get('nombre') or not datos.get('codigo'):
            return False, "El nombre y el código del proveedor son obligatorios."

        sql = """
            UPDATE boutique.proveedores SET 
                codigo = %s, nombre = %s, contacto = %s, telefono = %s, email = %s, 
                direccion = %s, ciudad = %s, pais = %s, activo = %s
            WHERE id = %s;
        """
        params = (
            datos['codigo'], datos['nombre'], datos.get('contacto'), datos.get('telefono'),
            datos.get('email'), datos.get('direccion'), datos.get('ciudad'),
            datos.get('pais', 'Ecuador'), datos.get('activo', True), proveedor_id
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Proveedor '{datos['nombre']}' actualizado exitosamente."
        except Exception as e:
            return False, f"Error al actualizar el proveedor: {e}"

    def delete(self, proveedor_id: int, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Elimina un proveedor, auditado por el trigger de la BD.
        """
        sql = "DELETE FROM boutique.proveedores WHERE id = %s;"

        try:
            # FIX: Se recibe y usar el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (proveedor_id,))
            return True, "Proveedor eliminado exitosamente."
        except Exception as e:
            if "violates foreign key constraint" in str(e):
                return False, "No se puede eliminar. El proveedor está en uso en una o más compras."
            return False, f"Error al eliminar el proveedor: {e}"


proveedores_hook = ProveedoresHook()