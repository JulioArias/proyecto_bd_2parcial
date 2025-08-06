# hooks/access_control_hook.py

import streamlit as st
from typing import List, Dict
import psycopg2
from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class AccessControlHook:
    """
    Hook para gestionar de forma centralizada todo el control de acceso:
    - Verificación de permisos y acceso a vistas.
    - Obtención de datos de seguridad (roles, usuarios, etc.).
    - Modificación de asignaciones de roles, permisos y vistas con auditoría.
    """

    def _execute_query(self, query, params=None, fetch="all", commit=False):
        """Método de ayuda para ejecutar consultas de forma segura."""
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute(query, params)
                if commit:
                    conn.commit()
                if fetch == "one":
                    return cur.fetchone()
                elif fetch == "all":
                    return cur.fetchall()
        except psycopg2.Error as e:
            st.error(f"Error de base de datos en AccessControlHook: {e}")
            return None if fetch != "all" else []
        finally:
            if conn:
                conn.close()

    # --- Métodos de Consulta y Verificación ---

    def get_user_accessible_views(self, usuario_id: int) -> List[Dict]:
        """Obtiene todas las vistas accesibles para un usuario, directamente desde la BD."""
        query = """
            SELECT DISTINCT va.id, va.nombre, va.ruta, va.titulo, va.modulo
            FROM boutique.usuarios u
            JOIN boutique.usuario_rol ur ON u.id = ur.usuario_id
            JOIN boutique.rol_vista rv ON ur.rol_id = rv.rol_id
            JOIN boutique.vistas_app va ON rv.vista_id = va.id
            WHERE u.id = %s AND u.activo = TRUE AND va.activa = TRUE
            ORDER BY va.modulo, va.titulo;
        """
        rows = self._execute_query(query, (usuario_id,))
        return [{'id': r[0], 'nombre': r[1], 'ruta': r[2], 'titulo': r[3], 'modulo': r[4]} for r in rows]

    def user_has_permission(self, usuario_id: int, permiso_nombre: str) -> bool:
        """Verifica si un usuario tiene un permiso específico usando la función de la BD."""
        query = "SELECT boutique.usuario_tiene_permiso(%s, %s);"
        result = self._execute_query(query, (usuario_id, permiso_nombre), fetch="one")
        return result[0] if result else False

    def get_all_data_for_admin_page(self):
        """Obtiene todos los datos necesarios para la página de administración en una sola llamada."""
        data = {
            "usuarios": self.get_all_users(),
            "roles": self.get_all_roles(),
            "permisos": self.get_all_permissions(),
            "vistas": self.get_all_views()
        }
        return data

    # --- Funciones de obtención de datos para la página de admin ---
    def get_all_users(self):
        query = "SELECT id, nombre_usuario, nombre_completo FROM boutique.usuarios WHERE activo = TRUE ORDER BY nombre_completo;"
        rows = self._execute_query(query)
        return [{'id': r[0], 'nombre_usuario': r[1], 'nombre_completo': r[2]} for r in rows]

    def get_all_roles(self):
        query = "SELECT id, nombre FROM boutique.roles WHERE activo = TRUE ORDER BY nombre;"
        rows = self._execute_query(query)
        return [{'id': r[0], 'nombre': r[1]} for r in rows]

    def get_all_permissions(self):
        query = "SELECT id, nombre, modulo FROM boutique.permisos ORDER BY modulo, nombre;"
        rows = self._execute_query(query)
        return [{'id': r[0], 'nombre': r[1], 'modulo': r[2]} for r in rows]

    def get_all_views(self):
        query = "SELECT id, nombre, titulo, modulo FROM boutique.vistas_app WHERE activa = TRUE ORDER BY modulo, titulo;"
        rows = self._execute_query(query)
        return [{'id': r[0], 'nombre': r[1], 'titulo': r[2], 'modulo': r[3]} for r in rows]

    def get_user_roles(self, usuario_id: int):
        query = "SELECT r.id, r.nombre FROM boutique.roles r JOIN boutique.usuario_rol ur ON r.id = ur.rol_id WHERE ur.usuario_id = %s;"
        rows = self._execute_query(query, (usuario_id,))
        return [{'id': r[0], 'nombre': r[1]} for r in rows]

    def get_role_permissions(self, rol_id: int):
        query = "SELECT p.id, p.nombre FROM boutique.permisos p JOIN boutique.rol_permiso rp ON p.id = rp.permiso_id WHERE rp.rol_id = %s;"
        rows = self._execute_query(query, (rol_id,))
        return [{'id': r[0], 'nombre': r[1]} for r in rows]

    def get_role_views(self, rol_id: int):
        query = "SELECT va.id, va.nombre FROM boutique.vistas_app va JOIN boutique.rol_vista rv ON va.id = rv.vista_id WHERE rv.rol_id = %s;"
        rows = self._execute_query(query, (rol_id,))
        return [{'id': r[0], 'nombre': r[1]} for r in rows]

    # --- Métodos de Modificación con Auditoría Integrada ---

    def assign_role_to_user(self, usuario_id: int, rol_id: int, admin_user_id: int, user_info: dict, role_name: str):
        query = "INSERT INTO boutique.usuario_rol (usuario_id, rol_id, asignado_por) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING;"
        self._execute_query(query, (usuario_id, rol_id, admin_user_id), fetch=None, commit=True)
        bitacora_hook.registrar_evento(
            usuario_id=admin_user_id,
            accion='UPDATE',
            modulo='seguridad',
            descripcion=f"Asignó el rol '{role_name}' al usuario '{user_info.get('nombre_usuario')}' (ID: {usuario_id})."
        )

    def remove_role_from_user(self, usuario_id: int, rol_id: int, admin_user_id: int, user_info: dict, role_name: str):
        query = "DELETE FROM boutique.usuario_rol WHERE usuario_id = %s AND rol_id = %s;"
        self._execute_query(query, (usuario_id, rol_id), fetch=None, commit=True)
        bitacora_hook.registrar_evento(
            usuario_id=admin_user_id,
            accion='UPDATE',
            modulo='seguridad',
            descripcion=f"Revocó el rol '{role_name}' del usuario '{user_info.get('nombre_usuario')}' (ID: {usuario_id})."
        )

    def add_permission_to_role(self, rol_id: int, permiso_id: int, admin_user_id: int, role_name: str, perm_name: str):
        query = "INSERT INTO boutique.rol_permiso (rol_id, permiso_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;"
        self._execute_query(query, (rol_id, permiso_id), fetch=None, commit=True)
        bitacora_hook.registrar_evento(
            usuario_id=admin_user_id,
            accion='UPDATE',
            modulo='seguridad',
            descripcion=f"Añadió el permiso '{perm_name}' al rol '{role_name}'."
        )

    def add_view_to_role(self, rol_id: int, vista_id: int, admin_user_id: int, role_name: str, view_name: str):
        query = "INSERT INTO boutique.rol_vista (rol_id, vista_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;"
        self._execute_query(query, (rol_id, vista_id), fetch=None, commit=True)
        bitacora_hook.registrar_evento(
            usuario_id=admin_user_id,
            accion='UPDATE',
            modulo='seguridad',
            descripcion=f"Añadió acceso a la vista '{view_name}' al rol '{role_name}'."
        )


# Instancia única para ser importada en toda la aplicación
access_control_hook = AccessControlHook()

