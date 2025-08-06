# hooks/categorias_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class CategoriasHook:
    """
    Encapsula la lógica de negocio para la gestión de categorías y subcategorías.
    """

    def get_all(self, sesion_id: int = None, usuario_id: int = None, solo_activas: bool = False) -> list:
        """
        Obtiene una lista de todas las categorías, incluyendo el nombre de la categoría padre.

        Args:
            sesion_id (int, optional): ID de la sesión (para consistencia con otros hooks)
            usuario_id (int, optional): ID del usuario (para consistencia con otros hooks)
            solo_activas (bool): Si True, solo retorna categorías activas
        """
        sql = """
            SELECT 
                c1.id, 
                c1.nombre, 
                c1.descripcion, 
                c1.activa, 
                c2.nombre AS categoria_padre_nombre
            FROM boutique.categorias c1
            LEFT JOIN boutique.categorias c2 ON c1.categoria_padre_id = c2.id
        """
        if solo_activas:
            sql += " WHERE c1.activa = TRUE"
        sql += " ORDER BY c1.nombre;"

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                categorias = cursor.fetchall()
                if categorias:
                    return [dict(zip([desc[0] for desc in cursor.description], cat)) for cat in categorias]
                return []
        finally:
            if conn: conn.close()

    def create(self, nombre: str, descripcion: str, categoria_padre_id: int or None, sesion_id: int,
               usuario_id: int) -> (bool, str):
        """
        Crea una nueva categoría y registra la acción en la bitácora.
        """
        if not nombre.strip():
            return False, "El nombre de la categoría es obligatorio."

        sql = "INSERT INTO boutique.categorias (nombre, descripcion, categoria_padre_id) VALUES (%s, %s, %s);"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (nombre, descripcion, categoria_padre_id))
            return True, f"Categoría '{nombre}' creada exitosamente."
        except Exception as e:
            return False, f"Error al crear la categoría: {e}"

    def update(self, categoria_id: int, nombre: str, descripcion: str, activa: bool, categoria_padre_id: int or None,
               sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Actualiza una categoría existente y registra la acción.
        """
        if not nombre.strip():
            return False, "El nombre de la categoría es obligatorio."
        if categoria_id == categoria_padre_id:
            return False, "Una categoría no puede ser su propia categoría padre."

        sql = "UPDATE boutique.categorias SET nombre = %s, descripcion = %s, activa = %s, categoria_padre_id = %s WHERE id = %s;"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (nombre, descripcion, activa, categoria_padre_id, categoria_id))
            return True, f"Categoría '{nombre}' actualizada exitosamente."
        except Exception as e:
            return False, f"Error al actualizar la categoría: {e}"

    def delete(self, categoria_id: int, sesion_id: int, usuario_id: int) -> (bool, str):
        """
        Elimina una categoría. La BD está configurada con ON DELETE RESTRICT,
        lo que significa que fallará si algún producto está usando esta categoría.
        """
        sql = "DELETE FROM boutique.categorias WHERE id = %s;"

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, (categoria_id,))
            return True, "Categoría eliminada exitosamente."
        except Exception as e:
            # Captura el error común de restricción de clave foránea
            if "violates foreign key constraint" in str(e):
                return False, "No se puede eliminar. La categoría está en uso por uno o más productos."
            return False, f"Error al eliminar la categoría: {e}"


# Instancia única para ser usada en la aplicación
categorias_hook = CategoriasHook()