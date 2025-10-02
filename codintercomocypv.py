# Available variables:
#  - env: Odoo Environment on which the action is triggered
#  - model: Odoo Model of the record on which the action is triggered; is a void recordset
#  - record: record on which the action is triggered; may be void
#  - records: recordset of all records on which the action is triggered in multi-mode; may be void
#  - time, datetime, dateutil, timezone: useful Python libraries
#  - float_compare: Odoo function to compare floats based on specific precisions
#  - log: log(message, level='info'): logging function to record debug information in ir.logging table
#  - UserError: Warning Exception to use with raise
#  - Command: x2Many commands namespace
# To return an action, assign: action = {...}

# Solo ejecutar si el pedido de compra está dirigido al contacto con id 7
if record.partner_id.id == 7:

    # Ajusta estos IDs según tu DB
    # Diccionario que mapea picking_type_id de Empresa 1 a partner_id en Empresa 2
    # Mapeo de picking_type_id → partner_id en Empresa 2
    picking_partner_map = {
        28: 39818, 37: 30873, 46: 30874, 55: 30875, 64: 30877,
        73: 30876, 93: 37131, 138: 30874, 148: 42680, 157: 44115,
        187: 47642, 228: 53443, 177: 47410,
    }

    # Obtener partner según picking_type_id del pedido de compra
    partner_id_empresa2 = picking_partner_map.get(record.picking_type_id.id)

    if not partner_id_empresa2:
        log(f"⚠️ No se encontró partner para el picking_type {record.picking_type_id.name}")
    else:
        order_lines_vals = []
        
        for line in record.order_line:
            uom_name = line.product_uom.name
            producto_equivalente = False
            cantidad = 0

            # Barriles
            if uom_name == "20L":
                producto_equivalente = line.product_id.x_studio_equivalente_20l
                cantidad = line.product_qty  # misma cantidad
            elif uom_name == "29L":
                producto_equivalente = line.product_id.x_studio_equivalente_30l
                cantidad = line.product_qty
            elif uom_name == "60L":
                # 👇 Nuevo caso: 60L → 2 de 30L
                producto_equivalente = line.product_id.x_studio_equivalente_30l
                cantidad = line.product_qty * 2
            # Productos en unidades iguales (como latas)
            elif uom_name == "Unidades":
                producto_equivalente = line.product_id.x_studio_equivalente_unidad
                cantidad = line.product_qty

            if producto_equivalente and producto_equivalente.exists():
                order_lines_vals.append((0, 0, {
                    'product_id': producto_equivalente.id,
                    'product_uom_qty': cantidad,
                    'product_uom': producto_equivalente.uom_id.id,
                }))
         
            else:
                log(f"⚠️ No se configuró equivalencia para {line.product_id.display_name} con UoM {uom_name}")

        # Crear un único pedido de venta en Empresa 2 si hay líneas válidas
        if order_lines_vals:
            sale_order_vals = {
                'partner_id': partner_id_empresa2,
                'company_id': 2,
                'order_line': order_lines_vals,
            }
            env['sale.order'].sudo().with_company(2).create(sale_order_vals)

        # ======================================================
        # 🔹 Agregar/Actualizar línea IDB en el pedido de compra
        # ======================================================
        idb_product = env['product.product'].browse(3979)
        
        if idb_product:
            total_idb = 0.0
            for line in record.order_line:
                # Saltar productos excluidos dinámicamente
                if line.product_id.x_studio_excluir_calculo_de_idb:
                    continue
        
                if line.product_uom.name == "Unidades":
                    total_idb += line.product_qty * 0.36
                elif line.product_uom.name == "20L":
                    total_idb += line.product_qty * 30.0
                elif line.product_uom.name == "29L":
                    total_idb += line.product_qty * 48.0
                elif line.product_uom.name == "60L":
                    total_idb += line.product_qty * 96.0
        
            if total_idb > 0:
                idb_line = record.order_line.filtered(lambda l: l.product_id.id == idb_product.id)
                if idb_line:
                    idb_line.write({
                        'product_qty': 1,
                        'price_unit': total_idb,
                    })
                else:
                    record.write({
                        'order_line': [(0, 0, {
                            'product_id': idb_product.id,
                            'product_qty': 1,
                            'price_unit': total_idb,
                            'product_uom': idb_product.uom_id.id,
                        })]
                    })

