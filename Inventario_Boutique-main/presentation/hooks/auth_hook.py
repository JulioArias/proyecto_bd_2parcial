from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook  # Importamos el hook de bitácora


class AuthHook:
    """
    Encapsula toda la lógica de negocio para la autenticación, autorización y
    manejo de sesiones de usuarios.
    """

    def _verificar_password(self, contrasena: str, password_hash: str) -> bool:
        """Helper privado para verificar una contraseña contra un hash."""
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT (crypt(%s, %s) = %s);", (contrasena, password_hash, password_hash))
                return cursor.fetchone()[0]
        finally:
            if conn: conn.close()

    def _obtener_perfil_completo(self, usuario_id: int) -> dict or None:
        """Helper privado para obtener el perfil completo de un usuario."""
        sql = """
            WITH user_roles AS (
                SELECT r.nombre AS rol_nombre FROM usuario_rol ur
                JOIN roles r ON ur.rol_id = r.id WHERE ur.usuario_id = %s
            ), user_permissions AS (
                SELECT p.nombre AS permiso_nombre FROM usuario_rol ur
                JOIN rol_permiso rp ON ur.rol_id = rp.rol_id
                JOIN permisos p ON rp.permiso_id = p.id WHERE ur.usuario_id = %s
            )
            SELECT
                u.id, u.nombre_usuario, u.nombre_completo, u.email, u.activo,
                COALESCE((SELECT array_agg(rol_nombre) FROM user_roles), '{}'::TEXT[]) as roles,
                COALESCE((SELECT array_agg(DISTINCT permiso_nombre) FROM user_permissions), '{}'::TEXT[]) as permisos
            FROM usuarios u
            WHERE u.id = %s;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, (usuario_id, usuario_id, usuario_id))
                profile_data = cursor.fetchone()
                if profile_data:
                    return dict(zip([desc[0] for desc in cursor.description], profile_data))
                return None
        finally:
            if conn: conn.close()

    def login(self, nombre_usuario: str, contrasena: str) -> dict or None:
        """
        Proceso completo de login: verifica credenciales, obtiene perfil y registra la sesión.
        Devuelve el perfil completo del usuario y la información de la sesión si es exitoso.
        """
        sql = "SELECT id, password_hash, activo FROM usuarios WHERE nombre_usuario = %s;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, (nombre_usuario,))
                user_data = cursor.fetchone()
                if not user_data:
                    return None  # Usuario no encontrado

                user_dict = dict(zip([desc[0] for desc in cursor.description], user_data))

                if not user_dict['activo']:
                    return None  # Usuario inactivo

                # Verificar contraseña
                if not self._verificar_password(contrasena, user_dict['password_hash']):
                    return None  # Contraseña incorrecta

                # --- SI LAS CREDENCIALES SON CORRECTAS ---

                usuario_id = user_dict['id']

                # 1. Iniciar la sesión en la bitácora para obtener el ID de sesión
                sesion_info = bitacora_hook.iniciar_sesion(usuario_id=usuario_id)
                if not sesion_info:
                    raise Exception("No se pudo iniciar la sesión en la bitácora.")

                # 2. Obtener el perfil completo con roles y permisos
                perfil = self._obtener_perfil_completo(usuario_id)
                if not perfil:
                    raise Exception("No se pudo obtener el perfil del usuario.")

                # 3. Unir la información del perfil con la de la sesión
                perfil.update(sesion_info)  # Añade 'sesion_id' y 'session_token' al perfil

                return perfil
        finally:
            if conn: conn.close()

    def logout(self, sesion_id: int, usuario_id: int):
        """
        Finaliza una sesión activa, registrando el evento de LOGOUT.
        """
        if not sesion_id or not usuario_id:
            return

        # Llamamos al método del hook de bitácora que se encarga de todo.
        bitacora_hook.finalizar_sesion(sesion_id, usuario_id)

    def registrar_usuario(self, nombre_completo: str, nombre_usuario: str, email: str, contrasena: str):
        """
        Registra un nuevo usuario y le asigna el rol de 'Invitado' por defecto.
        """
        conn = get_connection()
        try:
            with conn:  # Inicia una transacción
                with conn.cursor() as cursor:
                    cursor.execute("SELECT id FROM usuarios WHERE nombre_usuario = %s OR email = %s;",
                                   (nombre_usuario, email))
                    if cursor.fetchone():
                        return False, "El nombre de usuario o el email ya están registrados."

                    cursor.execute("SELECT id FROM roles WHERE nombre = 'Invitado';")
                    rol_invitado = cursor.fetchone()
                    if not rol_invitado:
                        return False, "Error crítico: El rol 'Invitado' no existe."
                    rol_invitado_id = rol_invitado[0]

                    sql_insert_user = "INSERT INTO usuarios (nombre_completo, nombre_usuario, email, password_hash) VALUES (%s, %s, %s, crypt(%s, gen_salt('bf'))) RETURNING id;"
                    cursor.execute(sql_insert_user, (nombre_completo, nombre_usuario, email, contrasena))
                    nuevo_usuario_id = cursor.fetchone()[0]

                    sql_assign_role = "INSERT INTO usuario_rol (usuario_id, rol_id) VALUES (%s, %s);"
                    cursor.execute(sql_assign_role, (nuevo_usuario_id, rol_invitado_id))

                    bitacora_hook.registrar_evento(
                        sesion_id=None,
                        usuario_id=nuevo_usuario_id,
                        accion='INSERT',
                        modulo='usuarios',
                        descripcion=f"Nuevo usuario '{nombre_usuario}' registrado como 'Invitado'."
                    )
            return True, "¡Registro exitoso! Por favor, inicia sesión."
        except Exception as e:
            return False, f"Error al registrar: {e}"
        finally:
            if conn: conn.close()


# Instancia única para ser usada en toda la aplicación
auth_hook = AuthHook()
