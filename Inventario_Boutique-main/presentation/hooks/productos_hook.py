# hooks/productos_hook.py

from infrastructure.config.config import get_connection
from presentation.hooks.bitacora_hook import bitacora_hook


class ProductosHook:
    """
    Encapsula toda la lógica de negocio para la gestión de productos base y sus variantes.
    """

    # --- Métodos para Productos Base ---

    def get_all_base_products(self, sesion_id: int, usuario_id: int) -> list:
        """Obtiene una lista de todos los productos base y registra el evento."""
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista de productos base.", modulo='productos'
        )
        sql = """
            SELECT 
                pb.id, pb.codigo, pb.nombre, pb.descripcion, 
                m.nombre as marca, c.nombre as categoria, p.nombre as proveedor, pb.activo
            FROM boutique.productos_base pb
            LEFT JOIN boutique.marcas m ON pb.marca_id = m.id
            LEFT JOIN boutique.categorias c ON pb.categoria_id = c.id
            LEFT JOIN boutique.proveedores p ON pb.proveedor_id = p.id
            ORDER BY pb.nombre;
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

    def create_base_product(self, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """Crea un nuevo producto base, auditado por el trigger de la BD."""
        if not datos.get('nombre') or not datos.get('codigo'):
            return False, "El nombre y el código son obligatorios."

        sql = """
            INSERT INTO boutique.productos_base (codigo, nombre, descripcion, marca_id, categoria_id, proveedor_id)
            VALUES (%s, %s, %s, %s, %s, %s);
        """
        params = (
            datos['codigo'], datos['nombre'], datos.get('descripcion'), datos.get('marca_id'),
            datos.get('categoria_id'),
            datos.get('proveedor_id')
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Producto base '{datos['nombre']}' creado exitosamente."
        except Exception as e:
            if "productos_base_codigo_key" in str(e):
                return False, "Error: El código del producto ya existe."
            return False, f"Error al crear el producto base: {e}"

    # --- Métodos para Variantes de Producto ---

    def get_all_variants_full_info(self, sesion_id: int, usuario_id: int) -> list:
        """Obtiene la lista completa de variantes y registra el evento."""
        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='VIEW',
            descripcion="Consultó la lista completa de variantes de productos.", modulo='productos'
        )
        sql = "SELECT * FROM boutique.vista_productos_completa ORDER BY nombre, color, talla;"
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                variantes = cursor.fetchall()
                if variantes:
                    return [dict(zip([desc[0] for desc in cursor.description], v)) for v in variantes]
                return []
        finally:
            if conn: conn.close()

    def create_variant(self, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """Añade una nueva variante a un producto base, auditado por el trigger."""
        required_fields = ['producto_base_id', 'sku', 'precio_venta', 'stock_actual']
        if not all(field in datos for field in required_fields):
            return False, "Faltan campos obligatorios para crear la variante (ID producto, SKU, precio, stock)."

        sql = """
            INSERT INTO boutique.producto_variantes 
            (producto_base_id, sku, talla, color, precio_compra, precio_venta, stock_actual, stock_minimo, stock_maximo)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        params = (
            datos['producto_base_id'], datos['sku'], datos.get('talla'), datos.get('color'),
            datos.get('precio_compra'), datos['precio_venta'], datos['stock_actual'],
            datos.get('stock_minimo', 5), datos.get('stock_maximo', 100)
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, f"Variante con SKU '{datos['sku']}' creada exitosamente."
        except Exception as e:
            if "producto_variantes_sku_key" in str(e):
                return False, "Error: El SKU de la variante ya existe."
            return False, f"Error al crear la variante: {e}"

    def update_variant(self, variante_id: int, datos: dict, sesion_id: int, usuario_id: int) -> (bool, str):
        """Actualiza los detalles de una variante de producto, auditado por el trigger."""
        sql = """
            UPDATE boutique.producto_variantes SET
                sku = %s, talla = %s, color = %s, precio_compra = %s, precio_venta = %s,
                stock_actual = %s, stock_minimo = %s, stock_maximo = %s, activo = %s
            WHERE id = %s;
        """
        params = (
            datos['sku'], datos.get('talla'), datos.get('color'), datos.get('precio_compra'),
            datos['precio_venta'], datos['stock_actual'], datos.get('stock_minimo', 5),
            datos.get('stock_maximo', 100), datos.get('activo', True), variante_id
        )

        try:
            # FIX: Se recibe y usa el 'cursor' directamente.
            with bitacora_hook.registrar_accion_automatica(sesion_id, usuario_id) as cursor:
                cursor.execute(sql, params)
            return True, "Variante actualizada exitosamente."
        except Exception as e:
            return False, f"Error al actualizar la variante: {e}"

    # --- Métodos de Ajuste de Inventario ---

    def ajustar_stock_manual(self, variante_id: int, nuevo_stock: int, observaciones: str, sesion_id: int,
                             usuario_id: int) -> (bool, str):
        """
        Realiza un ajuste manual del stock utilizando el Stored Procedure.
        """
        if nuevo_stock < 0:
            return False, "El stock no puede ser negativo."

        bitacora_hook.registrar_evento(
            sesion_id=sesion_id, usuario_id=usuario_id, accion='UPDATE',
            descripcion=f"Ajuste manual de stock para variante ID {variante_id}. Nuevo stock: {nuevo_stock}. Motivo: {observaciones}",
            modulo='inventario'
        )

        sql = "SELECT * FROM boutique.ajustar_inventario(%s, %s, %s, %s);"
        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(sql, (variante_id, nuevo_stock, usuario_id, observaciones))
            return True, "Stock ajustado exitosamente."
        except Exception as e:
            return False, f"Error al ajustar el stock: {e}"

productos_hook = ProductosHook()
