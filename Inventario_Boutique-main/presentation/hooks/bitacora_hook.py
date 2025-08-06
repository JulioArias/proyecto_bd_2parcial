# hooks/bitacora_hook.py

from contextlib import contextmanager
from infrastructure.config.config import get_connection
from typing import List, Dict

# --- Importación segura de headers ---
try:
    from streamlit.web.server.websocket_headers import _get_websocket_headers

    HEADERS_FUNC = _get_websocket_headers
except ImportError:
    from streamlit.runtime.context import get_instance


    def get_headers_from_context():
        try:
            ctx = get_instance().get_script_run_ctx()
            return ctx.request_headers if ctx else {}
        except Exception:
            return {}


    HEADERS_FUNC = get_headers_from_context


class BitacoraHook:
    """
    Encapsula toda la lógica de negocio para la auditoría y bitácora.
    """

    def _get_client_info(self) -> dict:
        """Helper para obtener información del cliente."""
        try:
            headers = HEADERS_FUNC()
            ip = headers.get("X-Forwarded-For", headers.get("X-Real-IP", "Desconocida"))
            if "localhost" in headers.get("Host", ""): ip = "127.0.0.1"
            return {'ip': ip, 'user_agent': headers.get("User-Agent", "Desconocido")}
        except:
            return {'ip': 'N/A', 'user_agent': 'N/A'}

    # --- MÉTODOS DE LECTURA DE DATOS ---

    def get_log_acciones(self) -> List[Dict]:
        """
        Obtiene todos los registros de la bitácora de acciones.
        """
        sql = """
            SELECT
                ba.id,
                ba.fecha,
                u.nombre_usuario,
                ba.accion,
                ba.modulo,
                ba.descripcion,
                ba.ip_address,
                ba.nivel_severidad
            FROM boutique.bitacora_acciones ba
            LEFT JOIN boutique.usuarios u ON ba.usuario_id = u.id
            ORDER BY ba.fecha DESC;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                acciones = cursor.fetchall()
                if acciones:
                    return [dict(zip([desc[0] for desc in cursor.description], row)) for row in acciones]
                return []
        finally:
            if conn: conn.close()

    def get_log_sesiones(self) -> List[Dict]:
        """
        Obtiene todos los registros de la bitácora de sesiones.
        """
        sql = """
            SELECT 
                bs.id,
                u.nombre_usuario,
                bs.fecha_inicio,
                bs.fecha_fin,
                bs.ip_address,
                bs.user_agent,
                bs.activa
            FROM boutique.bitacora_sesiones bs
            LEFT JOIN boutique.usuarios u ON bs.usuario_id = u.id
            ORDER BY bs.fecha_inicio DESC;
        """
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                sesiones = cursor.fetchall()
                if sesiones:
                    return [dict(zip([desc[0] for desc in cursor.description], row)) for row in sesiones]
                return []
        finally:
            if conn: conn.close()

    # --- MÉTODOS DE ESCRITURA ---

    def iniciar_sesion(self, usuario_id: int) -> dict:
        """
        Registra un nuevo inicio de sesión y devuelve el ID y token de la sesión.
        """
        client_info = self._get_client_info()
        sql = """
            INSERT INTO boutique.bitacora_sesiones (usuario_id, ip_address, user_agent)
            VALUES (%s, %s, %s)
            RETURNING id, session_token;
        """
        params = (usuario_id, client_info['ip'], client_info['user_agent'])

        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
                    resultado = cursor.fetchone()
                    return {'sesion_id': resultado[0], 'session_token': str(resultado[1])} if resultado else None
        finally:
            if conn: conn.close()

    def finalizar_sesion(self, sesion_id: int, usuario_id: int):
        """Finaliza una sesión activa y registra el evento de LOGOUT."""
        if not sesion_id: return

        sql_update = "UPDATE boutique.bitacora_sesiones SET fecha_fin = CURRENT_TIMESTAMP, activa = FALSE WHERE id = %s;"
        sql_log = "INSERT INTO boutique.bitacora_acciones (sesion_id, usuario_id, accion, modulo, descripcion) VALUES (%s, %s, 'LOGOUT', 'sistema', 'Cierre de sesión exitoso');"

        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql_update, (sesion_id,))
                    cursor.execute(sql_log, (sesion_id, usuario_id))
        finally:
            if conn: conn.close()

    def registrar_evento(self, sesion_id: int, usuario_id: int, accion: str, descripcion: str, modulo: str = 'sistema',
                         severidad: str = 'INFO'):
        """Registra un evento que no es un CRUD automático (ej. acceso a una vista)."""
        if not sesion_id: return

        sql = "INSERT INTO boutique.bitacora_acciones (sesion_id, usuario_id, accion, modulo, descripcion, nivel_severidad) VALUES (%s, %s, %s, %s, %s, %s);"
        params = (sesion_id, usuario_id, accion, modulo, descripcion, severidad)

        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, params)
        finally:
            if conn: conn.close()

    @contextmanager
    def registrar_accion_automatica(self, sesion_id: int, usuario_id: int):
        """
        Context Manager final y robusto para la auditoría automática.
        Establece variables de sesión y cede el CURSOR ya configurado
        para asegurar que todas las operaciones ocurran en el mismo contexto.
        """
        conn = get_connection()
        cursor = conn.cursor()
        try:
            # Establecer el contexto de la sesión para el trigger
            if sesion_id and usuario_id:
                cursor.execute("SET boutique.current_session_id = %s;", (str(sesion_id),))
                cursor.execute("SET boutique.current_usuario_id = %s;", (str(usuario_id),))

            # Ceder el control al bloque 'with', proporcionando el cursor
            yield cursor

            # Si el bloque 'with' se completa sin errores, se confirma la transacción
            conn.commit()

        except Exception as e:
            # Si ocurre cualquier error en el bloque 'with', se revierte la transacción
            conn.rollback()
            # Y se propaga la excepción para que el llamador la maneje
            raise e
        finally:
            # Se asegura de que tanto el cursor como la conexión se cierren siempre
            if cursor:
                cursor.close()
            if conn:
                conn.close()


bitacora_hook = BitacoraHook()
