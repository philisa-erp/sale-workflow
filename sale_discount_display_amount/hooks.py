# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging

from odoo.tools.sql import column_exists, create_column

_logger = logging.getLogger(__name__)

COLUMNS = (
    ("sale_order", "price_subtotal_no_discount"),
    ("sale_order", "price_total_no_discount"),
    ("sale_order", "discount_total"),
    ("sale_order", "discount_subtotal"),
    ("sale_order_line", "price_subtotal_no_discount"),
    ("sale_order_line", "price_total_no_discount"),
    ("sale_order_line", "discount_total"),
    ("sale_order_line", "discount_subtotal"),
)


def pre_init_hook(env):
    cr = env.cr  # Retrieve the database cursor
    for table, column in COLUMNS:
        if not column_exists(cr, table, column):
            _logger.info("Create discount column %s in database", column)
            create_column(cr, table, column, "numeric")


def post_init_hook(env):
    """Fill the amounts of the existing orders, without changing any standard one."""
    cr = env.cr  # Retrieve the database cursor
    _logger.info("Compute discount columns")
    env.flush_all()

    # lines without discount, empty value included: same amounts with and without
    cr.execute(
        """
        UPDATE sale_order_line
           SET price_subtotal_no_discount = price_subtotal,
               price_total_no_discount = price_total,
               discount_subtotal = 0,
               discount_total = 0
         WHERE COALESCE(discount, 0) = 0
        """
    )
    env.invalidate_all()

    # lines with a discount or a surcharge: tax engine
    cr.execute("SELECT id FROM sale_order_line WHERE discount != 0 ORDER BY id")
    lines = env["sale.order.line"].browse([row[0] for row in cr.fetchall()])
    lines._update_discount_display_fields()
    env.flush_all()

    cr.execute(
        """
        UPDATE sale_order o
           SET price_subtotal_no_discount = t.price_subtotal_no_discount,
               price_total_no_discount = t.price_total_no_discount,
               discount_subtotal = t.discount_subtotal,
               discount_total = t.discount_total
          FROM (
                SELECT so.id,
                       COALESCE(SUM(l.price_subtotal_no_discount), 0)
                           AS price_subtotal_no_discount,
                       COALESCE(SUM(l.price_total_no_discount), 0)
                           AS price_total_no_discount,
                       COALESCE(SUM(l.discount_subtotal), 0) AS discount_subtotal,
                       COALESCE(SUM(l.discount_total), 0) AS discount_total
                  FROM sale_order so
             LEFT JOIN sale_order_line l ON l.order_id = so.id
              GROUP BY so.id
               ) t
         WHERE t.id = o.id
        """
    )
    env.invalidate_all()
