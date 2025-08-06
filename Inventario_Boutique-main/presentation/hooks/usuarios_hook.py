# hooks/usuarios_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class UsuariosHook:
    """
    Encapsula toda la lógica de negocio para la gestión de usuarios,
    roles y permisos del sistema.
    """

    # --- Métodos de Gestión de Usuarios ---

    def get_all_users_with_roles(self, sesion_id: int, usuario_id: int) -> list:
        """
        Obtiene una lista completa de usuarios con sus roles asignados.
        """
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de usuarios con roles.", modulo='usuarios'
        )

        sql = """
            SELECT 
                u.id, 
                u.nombre_usuario, 
                u.nombre_completo, 
                u.email, 
                u.activo, 
                u.ultimo_acceso,
                COALESCE(array_agg(r.nombre), '{}'::TEXT[]) as roles
            FROM usuarios u
            LEFT JOIN usuario_rol ur ON u.id = ur.usuario_id
            LEFT JOIN roles r ON ur.rol_id = r.id
            GROUP BY u.id, u.nombre_usuario, u.nombre_completo, u.email, u.activo, u.ultimo_acceso
            ORDER BY u.id;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                users = cursor.fetchall()
                if users:
                    return [dict(zip([desc[0] for desc in cursor.description], user)) for user in users]
                return []
        finally:
            if conn: conn.close()

    # La creación de usuarios se maneja en el auth_hook (registro)
    # La actualización y eliminación se manejan en el dashboard, pero las funciones lógicas están aquí.

    # --- Métodos de Gestión de Roles ---

    def get_all_roles(self) -> list:
        """Obtiene una lista de todos los roles disponibles."""
        sql = "SELECT id, nombre, descripcion, activo FROM roles ORDER BY nombre;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                roles = cursor.fetchall()
                if roles:
                    return [dict(zip([desc[0] for desc in cursor.description], rol)) for rol in roles]
                return []
        finally:
            if conn: conn.close()

    def update_user(self, user_id: int, datos: dict, sesion_id: int, admin_user_id: int) -> (bool, str):
        """
        Actualiza los datos de un usuario.
        """
        sql = "UPDATE boutique.usuarios SET nombre_completo = %s, email = %s, activo = %s WHERE id = %s;"
        try:
            # FIX: registrar_accion_automatica devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, admin_user_id) as cursor:
                cursor.execute(sql, (datos['nombre_completo'], datos['email'], datos['activo'], user_id))
            return True, "Usuario actualizado exitosamente."
        except Exception as e:
            return False, f"Error al actualizar el usuario: {e}"

    def assign_role_to_user(self, user_id: int, rol_id: int, sesion_id: int, admin_user_id: int) -> (bool, str):
        """Asigna un rol a un usuario."""
        sql = "INSERT INTO boutique.usuario_rol (usuario_id, rol_id, asignado_por) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;"
        try:
            # FIX: registrar_accion_automatica devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, admin_user_id) as cursor:
                cursor.execute(sql, (user_id, rol_id, admin_user_id))
            return True, "Rol asignado exitosamente."
        except Exception as e:
            return False, f"Error al asignar rol: {e}"

    def remove_role_from_user(self, user_id: int, rol_id: int, sesion_id: int, admin_user_id: int) -> (bool, str):
        """Revoca un rol de un usuario."""
        sql = "DELETE FROM boutique.usuario_rol WHERE usuario_id = %s AND rol_id = %s;"
        try:
            # FIX: registrar_accion_automatica devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, admin_user_id) as cursor:
                cursor.execute(sql, (user_id, rol_id))
            return True, "Rol revocado exitosamente."
        except Exception as e:
            return False, f"Error al revocar rol: {e}"

    def get_role_permissions(self, rol_id: int) -> list:
        """Obtiene los IDs de los permisos asignados a un rol específico."""
        sql = "SELECT permiso_id FROM rol_permiso WHERE rol_id = %s;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, (rol_id,))
                return [row[0] for row in cursor.fetchall()]
        finally:
            if conn: conn.close()

    def update_role_permissions(self, rol_id: int, nuevos_permisos_ids: list, sesion_id: int, usuario_id: int) -> (
            bool, str):
        """
        Actualiza los permisos de un rol. Elimina los antiguos y asigna los nuevos.
        Es una operación transaccional.
        """
        sql_delete = "DELETE FROM rol_permiso WHERE rol_id = %s;"
        sql_insert = "INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (%s, %s);"

        try:
            # FIX: registrar_accion_automatica devuelve un cursor, no una conexión
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                # Registrar la acción manualmente porque el trigger no captura los detalles de esta lógica compleja
                bitacora_hook.registrar_evento(
                    sesion_id, usuario_id, 'UPDATE',
                    f"Actualización de permisos para el rol ID {rol_id}.", 'seguridad'
                )

                # Borrar permisos antiguos
                cursor.execute(sql_delete, (rol_id,))

                # Insertar nuevos permisos si la lista no está vacía
                if nuevos_permisos_ids:
                    # psycopg2 puede insertar múltiples filas de forma eficiente
                    args_list = [(rol_id, perm_id) for perm_id in nuevos_permisos_ids]
                    cursor.executemany(sql_insert, args_list)

            return True, "Permisos del rol actualizados exitosamente."
        except Exception as e:
            return False, f"Error al actualizar los permisos del rol: {e}"

    # --- Métodos de Gestión de Permisos y Vistas ---

    def get_all_permissions_grouped_by_module(self) -> dict:
        """
        Obtiene todos los permisos y los agrupa por módulo para una UI organizada.
        """
        sql = "SELECT id, nombre, descripcion, modulo FROM permisos ORDER BY modulo, nombre;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                permisos = cursor.fetchall()

                permisos_agrupados = {}
                if permisos:
                    df = [dict(zip([desc[0] for desc in cursor.description], p)) for p in permisos]
                    for p in df:
                        modulo = p['modulo']
                        if modulo not in permisos_agrupados:
                            permisos_agrupados[modulo] = []
                        permisos_agrupados[modulo].append(p)
                return permisos_agrupados
        finally:
            if conn: conn.close()

    def get_all_app_views(self) -> list:
        """Obtiene todas las vistas/pantallas de la aplicación."""
        sql = "SELECT id, nombre, titulo, modulo FROM vistas_app WHERE activa = TRUE ORDER BY modulo, titulo;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                vistas = cursor.fetchall()
                if vistas:
                    return [dict(zip([desc[0] for desc in cursor.description], v)) for v in vistas]
                return []
        finally:
            if conn: conn.close()


# Instancia única para ser usada en la aplicación
usuarios_hook = UsuariosHook()