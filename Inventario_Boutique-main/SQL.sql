-- =============================================================================
-- SECCIÓN 5: STORED PROCEDURES Y FUNCIONES
-- =============================================================================
-- Función para actualizar timestamp
CREATE OR REPLACE FUNCTION actualizar_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Función para validar stock antes de venta
CREATE OR REPLACE FUNCTION validar_stock_venta()
RETURNS TRIGGER AS $$
DECLARE
    stock_disponible INTEGER;
    nombre_producto VARCHAR(150);
BEGIN
    -- Obtener stock actual
    SELECT pv.stock_actual, pb.nombre
    INTO stock_disponible, nombre_producto
    FROM producto_variantes pv
    JOIN productos_base pb ON pv.producto_base_id = pb.id
    WHERE pv.id = NEW.variante_id;
    
    -- Validar stock suficiente
    IF stock_disponible < NEW.cantidad THEN
        RAISE EXCEPTION 'Stock insuficiente para el producto %. Stock disponible: %, Cantidad solicitada: %', 
                        nombre_producto, stock_disponible, NEW.cantidad;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Función para actualizar stock después de venta
CREATE OR REPLACE FUNCTION actualizar_stock_venta()
RETURNS TRIGGER AS $$
DECLARE
    stock_anterior INTEGER;
BEGIN
    -- Obtener stock anterior
    SELECT stock_actual INTO stock_anterior
    FROM producto_variantes
    WHERE id = NEW.variante_id;
    
    -- Actualizar stock
    UPDATE producto_variantes
    SET stock_actual = stock_actual - NEW.cantidad,
        updated_at = CURRENT_TIMESTAMP
    WHERE id = NEW.variante_id;
    
    -- Registrar movimiento de inventario
    INSERT INTO movimientos_inventario (
        variante_id, tipo_movimiento, cantidad, stock_anterior, stock_nuevo,
        referencia_tipo, referencia_id, observaciones
    ) VALUES (
        NEW.variante_id, 'SALIDA', NEW.cantidad, stock_anterior, 
        stock_anterior - NEW.cantidad, 'VENTA', NEW.venta_id, 
        'Venta automática'
    );
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Función para actualizar stock después de compra
CREATE OR REPLACE FUNCTION actualizar_stock_compra()
RETURNS TRIGGER AS $$
DECLARE
    stock_anterior INTEGER;
BEGIN
    -- Solo actualizar si la compra está recibida
    IF (SELECT estado FROM compras WHERE id = NEW.compra_id) = 'RECIBIDA' THEN
        -- Obtener stock anterior
        SELECT stock_actual INTO stock_anterior
        FROM producto_variantes
        WHERE id = NEW.variante_id;
        
        -- Actualizar stock
        UPDATE producto_variantes
        SET stock_actual = stock_actual + NEW.cantidad,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = NEW.variante_id;
        
        -- Registrar movimiento de inventario
        INSERT INTO movimientos_inventario (
            variante_id, tipo_movimiento, cantidad, stock_anterior, stock_nuevo,
            referencia_tipo, referencia_id, observaciones
        ) VALUES (
            NEW.variante_id, 'ENTRADA', NEW.cantidad, stock_anterior, 
            stock_anterior + NEW.cantidad, 'COMPRA', NEW.compra_id, 
            'Compra recibida'
        );
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Función para logging automático
CREATE OR REPLACE FUNCTION boutique.log_cambios()
RETURNS TRIGGER AS $$
DECLARE
    v_sesion_id_text TEXT;
    v_usuario_id_text TEXT;
    v_sesion_id BIGINT;
    v_usuario_id INTEGER;
    v_ip_address INET;
    v_registro_id_text TEXT; -- Variable para el ID del registro
BEGIN
    -- Obtiene las variables de sesión de forma segura
    v_sesion_id_text := current_setting('boutique.current_session_id', true);
    v_usuario_id_text := current_setting('boutique.current_usuario_id', true);

    IF v_sesion_id_text IS NOT NULL AND v_sesion_id_text != '' THEN
        v_sesion_id := v_sesion_id_text::BIGINT;
    END IF;
    
    IF v_usuario_id_text IS NOT NULL AND v_usuario_id_text != '' THEN
        v_usuario_id := v_usuario_id_text::INTEGER;
    END IF;

    IF v_sesion_id IS NOT NULL THEN
        SELECT ip_address INTO v_ip_address FROM boutique.bitacora_sesiones WHERE id = v_sesion_id;
    END IF;

    -- FIX: Determina dinámicamente el identificador del registro basado en la tabla.
    IF TG_TABLE_NAME = 'venta_detalle' THEN
        -- Para venta_detalle, construye un JSON con la clave compuesta.
        v_registro_id_text := jsonb_build_object(
            'venta_id', COALESCE(NEW.venta_id, OLD.venta_id),
            'variante_id', COALESCE(NEW.variante_id, OLD.variante_id)
        )::TEXT;
    ELSIF TG_TABLE_NAME = 'compra_detalle' THEN
        -- Para compra_detalle, también usa la clave compuesta.
        v_registro_id_text := jsonb_build_object(
            'compra_id', COALESCE(NEW.compra_id, OLD.compra_id),
            'variante_id', COALESCE(NEW.variante_id, OLD.variante_id)
        )::TEXT;
    ELSIF TG_TABLE_NAME = 'usuario_rol' THEN
        -- Para tablas de relación, también usa la clave compuesta.
        v_registro_id_text := jsonb_build_object(
            'usuario_id', COALESCE(NEW.usuario_id, OLD.usuario_id),
            'rol_id', COALESCE(NEW.rol_id, OLD.rol_id)
        )::TEXT;
    ELSE
        -- Para todas las demás tablas, asume una clave primaria 'id'.
        v_registro_id_text := COALESCE(NEW.id::TEXT, OLD.id::TEXT);
    END IF;

    -- Inserta el registro en la bitácora usando el ID correcto.
    INSERT INTO boutique.bitacora_acciones (
        sesion_id, usuario_id, accion, tabla_afectada, registro_id,
        datos_anteriores, datos_nuevos, ip_address
    ) VALUES (
        v_sesion_id, v_usuario_id, TG_OP::tipo_accion_enum, TG_TABLE_NAME,
        v_registro_id_text, -- Usando el ID dinámico
        CASE WHEN TG_OP = 'DELETE' OR TG_OP = 'UPDATE' THEN to_jsonb(OLD) ELSE NULL END,
        CASE WHEN TG_OP = 'INSERT' OR TG_OP = 'UPDATE' THEN to_jsonb(NEW) ELSE NULL END,
        v_ip_address
    );

    RETURN COALESCE(NEW, OLD);
EXCEPTION
    WHEN OTHERS THEN
        -- El bloque de excepción también necesita usar la misma lógica para el ID.
        IF TG_TABLE_NAME = 'venta_detalle' THEN
            v_registro_id_text := jsonb_build_object('venta_id', COALESCE(NEW.venta_id, OLD.venta_id), 'variante_id', COALESCE(NEW.variante_id, OLD.variante_id))::TEXT;
        ELSIF TG_TABLE_NAME = 'compra_detalle' THEN
            v_registro_id_text := jsonb_build_object('compra_id', COALESCE(NEW.compra_id, OLD.compra_id), 'variante_id', COALESCE(NEW.variante_id, OLD.variante_id))::TEXT;
        ELSIF TG_TABLE_NAME = 'usuario_rol' THEN
             v_registro_id_text := jsonb_build_object('usuario_id', COALESCE(NEW.usuario_id, OLD.usuario_id), 'rol_id', COALESCE(NEW.rol_id, OLD.rol_id))::TEXT;
        ELSE
            v_registro_id_text := COALESCE(NEW.id::TEXT, OLD.id::TEXT);
        END IF;
        
        INSERT INTO boutique.bitacora_acciones (
            accion, tabla_afectada, registro_id, descripcion, nivel_severidad
        ) VALUES (
            TG_OP::tipo_accion_enum, TG_TABLE_NAME, v_registro_id_text,
            'Error inesperado en trigger log_cambios: ' || SQLERRM, 'ERROR'
        );
        RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;


-- =============================================================================
-- SECCIÓN 6: TRIGGERS
-- =============================================================================

-- Triggers para updated_at
CREATE TRIGGER trg_usuarios_updated_at BEFORE UPDATE ON usuarios
    FOR EACH ROW EXECUTE FUNCTION actualizar_updated_at();

CREATE TRIGGER trg_proveedores_updated_at BEFORE UPDATE ON proveedores
    FOR EACH ROW EXECUTE FUNCTION actualizar_updated_at();

CREATE TRIGGER trg_productos_base_updated_at BEFORE UPDATE ON productos_base
    FOR EACH ROW EXECUTE FUNCTION actualizar_updated_at();

CREATE TRIGGER trg_producto_variantes_updated_at BEFORE UPDATE ON producto_variantes
    FOR EACH ROW EXECUTE FUNCTION actualizar_updated_at();

CREATE TRIGGER trg_clientes_updated_at BEFORE UPDATE ON clientes
    FOR EACH ROW EXECUTE FUNCTION actualizar_updated_at();

-- Triggers para control de stock
CREATE TRIGGER trg_validar_stock_venta BEFORE INSERT ON venta_detalle
    FOR EACH ROW EXECUTE FUNCTION validar_stock_venta();

CREATE TRIGGER trg_actualizar_stock_venta AFTER INSERT ON venta_detalle
    FOR EACH ROW EXECUTE FUNCTION actualizar_stock_venta();

-- Triggers para logging (en tablas importantes)
CREATE TRIGGER trg_log_usuarios AFTER INSERT OR UPDATE OR DELETE ON usuarios
    FOR EACH ROW EXECUTE FUNCTION log_cambios();

CREATE TRIGGER trg_log_ventas AFTER INSERT OR UPDATE OR DELETE ON ventas
    FOR EACH ROW EXECUTE FUNCTION log_cambios();

CREATE TRIGGER trg_log_productos AFTER INSERT OR UPDATE OR DELETE ON productos_base
    FOR EACH ROW EXECUTE FUNCTION log_cambios();


CREATE OR REPLACE PROCEDURE aplicar_trigger_de_auditoria()
LANGUAGE plpgsql
AS $$
DECLARE
    -- Variable para almacenar cada nombre de tabla encontrado en el bucle
    v_table_name TEXT;
BEGIN
    -- El bucle FOR-IN itera sobre los resultados de una consulta.
    -- Buscamos en 'information_schema.tables' todas las tablas del esquema 'boutique'.
    -- Excluimos las propias tablas de la bitácora para evitar bucles infinitos o logs innecesarios.
    FOR v_table_name IN
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'boutique'
          AND table_type = 'BASE TABLE'
          AND table_name NOT IN ('bitacora_acciones', 'bitacora_sesiones')
    LOOP
        -- Usando RAISE NOTICE para ver en los logs qué tablas se están procesando.
        RAISE NOTICE 'Aplicando trigger de auditoría a la tabla: %', v_table_name;
        
        -- EXECUTE permite construir y ejecutar comandos SQL dinámicamente.
        -- Usamos format() para insertar de forma segura el nombre de la tabla en el string del comando.
        -- %I se asegura de que el nombre de la tabla se trate como un identificador válido.
        EXECUTE format(
            'CREATE TRIGGER trg_log_cambios_%s ' ||
            'AFTER INSERT OR UPDATE OR DELETE ON %I ' ||
            'FOR EACH ROW EXECUTE FUNCTION log_cambios();',
            v_table_name, v_table_name
        );
    END LOOP;
END;
$$;
-- =============================================================================
-- SECCIÓN 7: VISTAS ÚTILES
-- =============================================================================

CREATE OR REPLACE VIEW vista_productos_completa AS
SELECT 
    pv.id AS variante_id,
    pv.sku,
    pb.codigo AS producto_codigo,
    pb.nombre,
    pb.descripcion,
    m.nombre AS marca,
    c.nombre AS categoria,
    pv.talla,
    pv.color,
    pv.precio_compra,
    pv.precio_venta,
    pv.stock_actual,
    pv.stock_minimo,
    CASE 
        WHEN pv.stock_actual <= pv.stock_minimo THEN 'BAJO'
        WHEN pv.stock_actual = 0 THEN 'AGOTADO'
        ELSE 'NORMAL'
    END AS estado_stock,
    pv.activo,
    p.nombre AS proveedor
FROM producto_variantes pv
JOIN productos_base pb ON pv.producto_base_id = pb.id
LEFT JOIN marcas m ON pb.marca_id = m.id
LEFT JOIN categorias c ON pb.categoria_id = c.id
LEFT JOIN proveedores p ON pb.proveedor_id = p.id;

CREATE OR REPLACE VIEW vista_ventas_detalle AS
SELECT 
    v.id AS venta_id,
    v.numero_venta,
    v.fecha,
    u.nombre_completo AS vendedor,
    COALESCE(cl.nombre_completo, 'Cliente General') AS cliente,
    vpc.nombre AS producto,
    vpc.talla,
    vpc.color,
    vd.cantidad,
    vd.precio_unitario,
    vd.descuento,
    vd.subtotal,
    v.total AS total_venta,
    v.estado
FROM ventas v
JOIN venta_detalle vd ON v.id = vd.venta_id
JOIN vista_productos_completa vpc ON vd.variante_id = vpc.variante_id
JOIN usuarios u ON v.usuario_id = u.id
LEFT JOIN clientes cl ON v.cliente_id = cl.id;



-- 2. Vistas de aplicación
INSERT INTO vistas_app (nombre, ruta, titulo, modulo, requiere_permisos) VALUES
('dashboard', '/dashboard', 'Panel Principal', 'sistema', '{}'),
('productos_lista', '/productos', 'Lista de Productos', 'productos', '{"ver_productos"}'),
('productos_crear', '/productos/nuevo', 'Crear Producto', 'productos', '{"crear_producto"}'),
('ventas_lista', '/ventas', 'Historial de Ventas', 'ventas', '{"ver_ventas"}'),
('ventas_nueva', '/ventas/nueva', 'Nueva Venta', 'ventas', '{"crear_venta"}'),
('proveedores_lista', '/proveedores', 'Lista de Proveedores', 'proveedores', '{"ver_proveedores"}'),
('reportes_ventas', '/reportes/ventas', 'Reportes de Ventas', 'reportes', '{"ver_reportes_ventas"}'),
('usuarios_lista', '/usuarios', 'Gestión de Usuarios', 'usuarios', '{"ver_usuarios"}'),
('compras_lista', '/compras', 'Gestión de Compras', 'compras', '{"ver_compras"}'),
('bitacora', '/bitacora', 'Bitácora del Sistema', 'sistema', '{"ver_bitacora"}'),
('admin_access', '/admin/access', 'Gestión de Accesos', 'seguridad', '{"gestionar_accesos"}');

UPDATE boutique.vistas_app 
SET requiere_permisos = '{"ver_productos"}' 
WHERE nombre = 'productos_lista';

UPDATE boutique.vistas_app 
SET requiere_permisos = '{"ver_compras"}' 
WHERE nombre = 'compras_lista';


-- 3. Roles
INSERT INTO roles (nombre, descripcion) VALUES
('Super Administrador', 'Acceso total al sistema'),
('Administrador', 'Administrador de boutique'),
('Vendedor', 'Personal de ventas'),
('Inventario', 'Encargado de inventario'),
('Solo Lectura', 'Acceso de solo consulta');






-- Asigna todos los nuevos permisos a los roles de Admin y Super Admin (IDs 1 y 2)
INSERT INTO boutique.rol_permiso (rol_id, permiso_id)
SELECT r.id, p.id
FROM boutique.roles r, boutique.permisos p
WHERE r.id IN (2, 3) AND p.nombre IN (
    'ver_marcas', 'crear_marca', 'editar_marca', 'eliminar_marca',
    'ver_clientes', 'crear_cliente', 'editar_cliente', 'eliminar_cliente'
);

-- Inventario: Permisos de productos y compras
INSERT INTO rol_permiso (rol_id, permiso_id)
SELECT 4, id FROM permisos 
WHERE modulo IN ('productos', 'compras', 'proveedores');





-- SP para procesar una venta completa
CREATE OR REPLACE FUNCTION procesar_venta(
    p_usuario_id INTEGER,
    p_items JSONB, -- obligatorio, va antes de los que tienen default
    p_cliente_id INTEGER DEFAULT NULL,
    p_descuento DECIMAL(12,2) DEFAULT 0,
    p_metodo_pago VARCHAR(50) DEFAULT 'EFECTIVO',
    p_observaciones TEXT DEFAULT NULL
) RETURNS TABLE (
    venta_id INTEGER,
    numero_venta VARCHAR(50),
    total DECIMAL(12,2),
    mensaje TEXT
)
AS $$
DECLARE
    v_venta_id INTEGER;
    v_numero_venta VARCHAR(50);
    v_subtotal DECIMAL(12,2) := 0;
    v_impuestos DECIMAL(12,2) := 0;
    v_total DECIMAL(12,2) := 0;
    v_item JSONB;
    v_contador INTEGER := 1;
BEGIN
    -- Generar número de venta
    v_numero_venta := 'VEN-' || TO_CHAR(CURRENT_DATE, 'YYYYMMDD') || '-' || 
                     LPAD(nextval('ventas_id_seq')::TEXT, 4, '0');
    
    -- Crear la venta
    INSERT INTO ventas (numero_venta, usuario_id, cliente_id, metodo_pago, observaciones)
    VALUES (v_numero_venta, p_usuario_id, p_cliente_id, p_metodo_pago, p_observaciones)
    RETURNING id INTO v_venta_id;
    
    -- Procesar cada item
    FOR v_item IN SELECT * FROM jsonb_array_elements(p_items)
    LOOP
        -- Verificar stock antes de insertar
        IF NOT EXISTS (
            SELECT 1 FROM producto_variantes 
            WHERE id = (v_item->>'variante_id')::INTEGER 
            AND stock_actual >= (v_item->>'cantidad')::INTEGER
        ) THEN
            -- Rollback y error
            RAISE EXCEPTION 'Stock insuficiente para el producto con ID: %', v_item->>'variante_id';
        END IF;
        
        -- Insertar detalle de venta
        INSERT INTO venta_detalle (venta_id, variante_id, cantidad, precio_unitario, subtotal)
        VALUES (
            v_venta_id,
            (v_item->>'variante_id')::INTEGER,
            (v_item->>'cantidad')::INTEGER,
            (v_item->>'precio')::DECIMAL(10,2),
            (v_item->>'cantidad')::INTEGER * (v_item->>'precio')::DECIMAL(10,2)
        );
        
        -- Acumular subtotal
        v_subtotal := v_subtotal + ((v_item->>'cantidad')::INTEGER * (v_item->>'precio')::DECIMAL(10,2));
    END LOOP;
    
    -- Calcular totales
    v_impuestos := v_subtotal * 0.12; -- IVA 12%
    v_total := v_subtotal + v_impuestos - p_descuento;
    
    -- Actualizar la venta con totales
    UPDATE ventas 
    SET subtotal = v_subtotal,
        descuento = p_descuento,
        impuestos = v_impuestos,
        total = v_total
    WHERE id = v_venta_id;
    
    -- Registrar en bitácora
    INSERT INTO bitacora_acciones (usuario_id, accion, modulo, descripcion, datos_nuevos)
    VALUES (p_usuario_id, 'INSERT', 'ventas', 'Venta procesada exitosamente', 
            jsonb_build_object('venta_id', v_venta_id, 'total', v_total));
    
    -- Retornar resultado
    RETURN QUERY SELECT v_venta_id, v_numero_venta, v_total, 'Venta procesada exitosamente'::TEXT;
    
EXCEPTION
    WHEN OTHERS THEN
        -- Log del error
        INSERT INTO bitacora_acciones (usuario_id, accion, modulo, descripcion, nivel_severidad)
        VALUES (p_usuario_id, 'INSERT', 'ventas', 'Error al procesar venta: ' || SQLERRM, 'ERROR');
        
        RAISE;
END;
$$ LANGUAGE plpgsql;

-- SP para ajuste de inventario
CREATE OR REPLACE FUNCTION ajustar_inventario(
    p_variante_id INTEGER,
    p_nuevo_stock INTEGER,
    p_usuario_id INTEGER,
    p_observaciones TEXT DEFAULT 'Ajuste manual'
) RETURNS TABLE (
    variante_id INTEGER,
    stock_anterior INTEGER,
    stock_nuevo INTEGER,
    mensaje TEXT
) AS $$
DECLARE
    v_stock_anterior INTEGER;
    v_diferencia INTEGER;
    v_tipo_movimiento tipo_movimiento_enum;
BEGIN
    -- Obtener stock actual
    SELECT stock_actual INTO v_stock_anterior
    FROM producto_variantes
    WHERE id = p_variante_id;
    
    IF v_stock_anterior IS NULL THEN
        RAISE EXCEPTION 'Producto variante no encontrado: %', p_variante_id;
    END IF;
    
    -- Calcular diferencia
    v_diferencia := p_nuevo_stock - v_stock_anterior;
    
    -- Determinar tipo de movimiento
    IF v_diferencia > 0 THEN
        v_tipo_movimiento := 'ENTRADA';
    ELSIF v_diferencia < 0 THEN
        v_tipo_movimiento := 'SALIDA';
    ELSE
        v_tipo_movimiento := 'AJUSTE';
    END IF;
    
    -- Actualizar stock
    UPDATE producto_variantes
    SET stock_actual = p_nuevo_stock,
        updated_at = CURRENT_TIMESTAMP
    WHERE id = p_variante_id;
    
    -- Registrar movimiento
    INSERT INTO movimientos_inventario (
        variante_id, tipo_movimiento, cantidad, stock_anterior, stock_nuevo,
        referencia_tipo, usuario_id, observaciones
    ) VALUES (
        p_variante_id, v_tipo_movimiento, ABS(v_diferencia), 
        v_stock_anterior, p_nuevo_stock, 'AJUSTE', p_usuario_id, p_observaciones
    );
    
    -- Log en bitácora
    INSERT INTO bitacora_acciones (usuario_id, accion, modulo, tabla_afectada, registro_id, descripcion)
    VALUES (p_usuario_id, 'UPDATE', 'inventario', 'producto_variantes', p_variante_id::TEXT,
            'Ajuste de inventario: ' || v_stock_anterior || ' -> ' || p_nuevo_stock);
    
    RETURN QUERY SELECT p_variante_id, v_stock_anterior, p_nuevo_stock, 
                       'Inventario ajustado exitosamente'::TEXT;
END;
$$ LANGUAGE plpgsql;

-- SP para obtener productos con stock bajo
CREATE OR REPLACE FUNCTION obtener_productos_stock_bajo()
RETURNS TABLE (
    variante_id INTEGER,
    sku VARCHAR(50),
    producto VARCHAR(150),
    stock_actual INTEGER,
    stock_minimo INTEGER,
    diferencia INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        pv.id,
        pv.sku,
        pb.nombre,
        pv.stock_actual,
        pv.stock_minimo,
        (pv.stock_minimo - pv.stock_actual) AS diferencia
    FROM producto_variantes pv
    JOIN productos_base pb ON pv.producto_base_id = pb.id
    WHERE pv.stock_actual <= pv.stock_minimo
    AND pv.activo = TRUE
    ORDER BY diferencia DESC;
END;
$$ LANGUAGE plpgsql;

-- SP para reporte de ventas por período
CREATE OR REPLACE FUNCTION reporte_ventas_periodo(
    p_fecha_inicio DATE,
    p_fecha_fin DATE,
    p_usuario_id INTEGER DEFAULT NULL
) RETURNS TABLE (
    fecha DATE,
    numero_ventas BIGINT,
    total_ventas DECIMAL(12,2),
    total_descuentos DECIMAL(12,2),
    promedio_venta DECIMAL(12,2)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        v.fecha::DATE,
        COUNT(v.id) as numero_ventas,
        SUM(v.total) as total_ventas,
        SUM(v.descuento) as total_descuentos,
        AVG(v.total) as promedio_venta
    FROM ventas v
    WHERE v.fecha::DATE BETWEEN p_fecha_inicio AND p_fecha_fin
    AND v.estado = 'COMPLETADA'
    AND (p_usuario_id IS NULL OR v.usuario_id = p_usuario_id)
    GROUP BY v.fecha::DATE
    ORDER BY v.fecha::DATE;
END;
$$ LANGUAGE plpgsql;

-- Función para validar permisos de usuario
CREATE OR REPLACE FUNCTION usuario_tiene_permiso(
    p_usuario_id INTEGER,
    p_permiso_nombre VARCHAR(100)
) RETURNS BOOLEAN AS $$
DECLARE
    tiene_permiso BOOLEAN := FALSE;
BEGIN
    SELECT EXISTS(
        SELECT 1 
        FROM usuarios u
        JOIN usuario_rol ur ON u.id = ur.usuario_id
        JOIN rol_permiso rp ON ur.rol_id = rp.rol_id
        JOIN permisos p ON rp.permiso_id = p.id
        WHERE u.id = p_usuario_id 
        AND p.nombre = p_permiso_nombre
        AND u.activo = TRUE
    ) INTO tiene_permiso;
    
    RETURN tiene_permiso;
END;
$$ LANGUAGE plpgsql;

-- Función para verificar acceso a vista
CREATE OR REPLACE FUNCTION usuario_puede_acceder_vista(
    p_usuario_id INTEGER,
    p_vista_nombre VARCHAR(100)
) RETURNS BOOLEAN AS $$
DECLARE
    puede_acceder BOOLEAN := FALSE;
BEGIN
    SELECT EXISTS(
        SELECT 1 
        FROM usuarios u
        JOIN usuario_rol ur ON u.id = ur.usuario_id
        JOIN rol_vista rv ON ur.rol_id = rv.rol_id
        JOIN vistas_app va ON rv.vista_id = va.id
        WHERE u.id = p_usuario_id 
        AND va.nombre = p_vista_nombre
        AND u.activo = TRUE
        AND va.activa = TRUE
    ) INTO puede_acceder;
    
    RETURN puede_acceder;
END;
$$ LANGUAGE plpgsql;


-- =============================================================================
-- SECCIÓN 11: VISTAS ADICIONALES PARA REPORTES
-- =============================================================================

-- Vista de resumen de inventario
CREATE OR REPLACE VIEW vista_resumen_inventario AS
SELECT 
    c.nombre AS categoria,
    m.nombre AS marca,
    COUNT(pv.id) AS total_variantes,
    SUM(pv.stock_actual) AS stock_total,
    SUM(pv.stock_actual * pv.precio_venta) AS valor_inventario,
    COUNT(CASE WHEN pv.stock_actual <= pv.stock_minimo THEN 1 END) AS productos_stock_bajo,
    COUNT(CASE WHEN pv.stock_actual = 0 THEN 1 END) AS productos_agotados
FROM producto_variantes pv
JOIN productos_base pb ON pv.producto_base_id = pb.id
LEFT JOIN categorias c ON pb.categoria_id = c.id
LEFT JOIN marcas m ON pb.marca_id = m.id
WHERE pv.activo = TRUE
GROUP BY c.nombre, m.nombre;

-- Vista de top productos vendidos
CREATE VIEW vista_top_productos AS
SELECT 
    pv.id AS variante_id,
    pv.sku,
    pb.nombre AS producto,
    pv.color,
    pv.talla,
    COUNT(vd.venta_id) AS veces_vendido,
    SUM(vd.cantidad) AS cantidad_total_vendida,
    SUM(vd.subtotal) AS ingresos_generados,
    AVG(vd.precio_unitario) AS precio_promedio
FROM producto_variantes pv
JOIN productos_base pb ON pv.producto_base_id = pb.id
LEFT JOIN venta_detalle vd ON pv.id = vd.variante_id
LEFT JOIN ventas v ON vd.venta_id = v.id AND v.estado = 'COMPLETADA'
GROUP BY pv.id, pv.sku, pb.nombre, pv.color, pv.talla
ORDER BY cantidad_total_vendida DESC NULLS LAST;

-- Vista de actividad de usuarios
CREATE VIEW vista_actividad_usuarios AS
SELECT 
    u.id,
    u.nombre_usuario,
    u.nombre_completo,
    u.ultimo_acceso,
    COUNT(DISTINCT bs.id) AS total_sesiones,
    COUNT(DISTINCT v.id) AS total_ventas,
    COALESCE(SUM(v.total), 0) AS total_vendido,
    COUNT(ba.id) AS total_acciones
FROM usuarios u
LEFT JOIN bitacora_sesiones bs ON u.id = bs.usuario_id
LEFT JOIN ventas v ON u.id = v.usuario_id AND v.estado = 'COMPLETADA'
LEFT JOIN bitacora_acciones ba ON u.id = ba.usuario_id
WHERE u.activo = TRUE
GROUP BY u.id, u.nombre_usuario, u.nombre_completo, u.ultimo_acceso;

-- =============================================================================
-- SECCIÓN 12: COMENTARIOS EN TABLAS IMPORTANTES
-- =============================================================================

COMMENT ON TABLE usuarios IS 'Tabla de usuarios del sistema con control de acceso';
COMMENT ON TABLE roles IS 'Roles disponibles en el sistema';
COMMENT ON TABLE permisos IS 'Permisos granulares por módulo';
COMMENT ON TABLE vistas_app IS 'Control de acceso a vistas/pantallas de la aplicación';
COMMENT ON TABLE productos_base IS 'Información base de productos';
COMMENT ON TABLE producto_variantes IS 'Variantes de productos con stock y precios';
COMMENT ON TABLE ventas IS 'Registro de ventas realizadas';
COMMENT ON TABLE movimientos_inventario IS 'Historial de movimientos de stock';
COMMENT ON TABLE bitacora_acciones IS 'Log detallado de todas las acciones del sistema';

COMMENT ON FUNCTION procesar_venta IS 'Procesa una venta completa con validación de stock';
COMMENT ON FUNCTION ajustar_inventario IS 'Realiza ajustes de inventario con registro de movimientos';
COMMENT ON FUNCTION usuario_tiene_permiso IS 'Verifica si un usuario tiene un permiso específico';

-- =============================================================================
-- MENSAJE FINAL
-- =============================================================================

DO $$
BEGIN
    RAISE NOTICE '=================================================================';
    RAISE NOTICE 'BASE DE DATOS BOUTIQUE CREADA EXITOSAMENTE';
    RAISE NOTICE '=================================================================';
    RAISE NOTICE 'Usuarios creados:';
    RAISE NOTICE '- superadmin / super123 (Super Administrador)';
    RAISE NOTICE '- admin / admin123 (Administrador)';
    RAISE NOTICE '- vendedor1 / venta123 (Vendedor)';
    RAISE NOTICE '- inventario1 / inv123 (Inventario)';
    RAISE NOTICE '';
    RAISE NOTICE 'Funciones disponibles:';
    RAISE NOTICE '- procesar_venta(): Procesa ventas completas';
    RAISE NOTICE '- ajustar_inventario(): Ajusta stock';
    RAISE NOTICE '- obtener_productos_stock_bajo(): Productos con stock bajo';
    RAISE NOTICE '- reporte_ventas_periodo(): Reportes de ventas';
    RAISE NOTICE '- usuario_tiene_permiso(): Validación de permisos';
    RAISE NOTICE '=================================================================';
END $$;




