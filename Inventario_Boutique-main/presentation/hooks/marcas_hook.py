# hooks/marcas_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class MarcasHook:
    """
    Encapsula la lógica de negocio para la gestión de marcas.
    """

    def get_all(self, sesion_id: int = None, usuario_id: int = None, solo_activas: bool = False) -> list:
        """
        Obtiene una lista de todas las marcas.

        Args:
            sesion_id (int, optional): ID de la sesión (para consistencia con otros hooks)
            usuario_id (int, optional): ID del usuario (para consistencia con otros hooks)
            solo_activas (bool): Si True, solo retorna marcas activas
        """
        sql = "SELECT id, nombre, descripcion, activa FROM boutique.marcas"
        if solo_activas:
            sql += " WHERE activa = TRUE"
        sql += " ORDER BY nombre;"

        # Para operaciones de solo lectura, no es necesario el hook de bitácora.
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                marcas = cursor.fetchall()
                if marcas:
                    return [dict(zip([desc[0] for desc in cursor.description], marca)) for marca in marcas]
                return []
        finally:
            if conn: conn.close()

    def create(self, nombre: str, descripcion: str, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Crea una nueva marca y registra la acción en la bitácora.
        """
        if not nombre.strip():
            return False, "El nombre de la marca es obligatorio."

        sql = "INSERT INTO boutique.marcas (nombre, descripcion) VALUES (%s, %s);"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente del context manager.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (nombre, descripcion))
            return True, f"Marca '{nombre}' creada exitosamente."
        except Exception as e:
            # Manejo de errores específicos para una mejor retroalimentación.
            if 'marcas_nombre_key' in str(e):
                return False, "Error: El nombre de la marca ya existe."
            return False, f"Error al crear la marca: {e}"

    def update(self, marca_id: int, nombre: str, descripcion: str, activa: bool, sesion_id: int, usuario_id: int) -> (
    bool, str):
        """
        Actualiza una marca existente y registra la acción en la bitácora.
        """
        if not nombre.strip():
            return False, "El nombre de la marca es obligatorio."

        sql = "UPDATE boutique.marcas SET nombre = %s, descripcion = %s, activa = %s WHERE id = %s;"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (nombre, descripcion, activa, marca_id))
            return True, f"Marca '{nombre}' actualizada exitosamente."
        except Exception as e:
            if 'marcas_nombre_key' in str(e):
                return False, "Error: El nombre de la marca ya existe."
            return False, f"Error al actualizar la marca: {e}"

    def delete(self, marca_id: int, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Elimina una marca. La auditoría es manejada por el trigger de la BD.
        """
        sql = "DELETE FROM boutique.marcas WHERE id = %s;"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (marca_id,))
            return True, f"Marca eliminada exitosamente."
        except Exception as e:
            return False, f"Error al eliminar la marca: {e}"


# Instancia única para ser usada en la aplicación
marcas_hook = MarcasHook()