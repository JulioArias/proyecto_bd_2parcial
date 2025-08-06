# hooks/clientes_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class ClientesHook:
    """
    Encapsula la lógica de negocio para la gestión de clientes.
    """

    def get_all(self, sesion_id: int, usuario_id: int, solo_activos: bool = False) -> list:
        """
        Obtiene una lista de todos los clientes y registra el evento de consulta.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de clientes.", modulo='ventas'
        )
        sql = "SELECT id, cedula, nombre_completo, telefono, email, direccion, fecha_nacimiento, activo FROM boutique.clientes"
        if solo_activos:
            sql += " WHERE activo = TRUE"
        sql += " ORDER BY nombre_completo;"

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                clientes = cursor.fetchall()
                if clientes:
                    return [dict(zip([desc[0] for desc in cursor.description], cli)) for cli in clientes]
                return []
        finally:
            if conn: conn.close()

    def create(self, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Crea un nuevo cliente, auditado por el trigger de la BD.
        """
        if not datos.get('nombre_completo'):
            return False, "El nombre completo del cliente es obligatorio."

        sql = """
            INSERT INTO boutique.clientes (cedula, nombre_completo, telefono, email, direccion, fecha_nacimiento)
            VALUES (%s, %s, %s, %s, %s, %s);
        """
        params = (
            datos.get('cedula'), datos['nombre_completo'], datos.get('telefono'),
            datos.get('email'), datos.get('direccion'), datos.get('fecha_nacimiento')
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Cliente '{datos['nombre_completo']}' creado exitosamente."
        except Exception as e:
            if 'clientes_cedula_key' in str(e):
                return False, "Error: La cédula del cliente ya existe."
            return False, f"Error al crear el cliente: {e}"

    def update(self, cliente_id: int, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Actualiza un cliente existente, auditado por el trigger de la BD.
        """
        if not datos.get('nombre_completo'):
            return False, "El nombre completo del cliente es obligatorio."

        sql = """
            UPDATE boutique.clientes SET 
                cedula = %s, nombre_completo = %s, telefono = %s, email = %s, 
                direccion = %s, fecha_nacimiento = %s, activo = %s
            WHERE id = %s;
        """
        params = (
            datos.get('cedula'), datos['nombre_completo'], datos.get('telefono'),
            datos.get('email'), datos.get('direccion'), datos.get('fecha_nacimiento'),
            datos.get('activo', True), cliente_id
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Cliente '{datos['nombre_completo']}' actualizado exitosamente."
        except Exception as e:
            if 'clientes_cedula_key' in str(e):
                return False, "Error: La cédula del cliente ya existe."
            return False, f"Error al actualizar el cliente: {e}"

    def delete(self, cliente_id: int, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Elimina un cliente, auditado por el trigger de la BD.
        """
        sql = "DELETE FROM boutique.clientes WHERE id = %s;"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (cliente_id,))
            return True, "Cliente eliminado exitosamente."
        except Exception as e:
            if "violates foreign key constraint" in str(e):
                return False, "No se puede eliminar. El cliente está en uso en una o más ventas."
            return False, f"Error al eliminar el cliente: {e}"


# Instancia única para ser usada en la aplicación
clientes_hook = ClientesHook()
